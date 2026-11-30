"""Интеграционные тесты для OcrProcessor (Шаг 2.3)."""
import time
from pathlib import Path
from typing import Optional

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core.dto import SessionMapping
from app.errors import (
    CloakDocError,
    ERR_CORRUPTED_FILE,
    ERR_EMPTY_PDF_TEXT,
    ERR_FILE_TOO_LARGE,
    ERR_UNSUPPORTED_FORMAT,
)
from app.processors.ocr_processor import OcrProcessor


# Системные TTF-шрифты с поддержкой кириллицы
_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/calibri.ttf",
]


def _find_cyrillic_font() -> Optional[Path]:
    for candidate in _FONT_CANDIDATES:
        path = Path(candidate)
        if path.exists():
            return path
    return None


def _create_test_image(path: Path, text: str, size=(800, 400)) -> None:
    """Создаёт тестовое изображение с текстом."""
    img = Image.new("RGB", size, color="white")
    draw = ImageDraw.Draw(img)

    font_path = _find_cyrillic_font()
    if font_path:
        font = ImageFont.truetype(str(font_path), 24)
    else:
        font = ImageFont.load_default()

    # Рисуем текст построчно
    y = 30
    for line in text.split("\n"):
        draw.text((30, y), line, fill="black", font=font)
        y += 40

    img.save(path)


@pytest.fixture(scope="module")
def ocr_processor():
    """
    Создаём ОДИН экземпляр OcrProcessor на весь модуль.
    EasyOCR Reader — тяжёлый объект (~2 сек cold start).
    """
    return OcrProcessor()


@pytest.fixture
def session():
    return SessionMapping()


@pytest.fixture
def sample_image_path(tmp_path):
    """Создаёт тестовое изображение с ПДн."""
    font_path = _find_cyrillic_font()
    if font_path is None:
        pytest.skip("Не найден системный TTF-шрифт с кириллицей")

    path = tmp_path / "screenshot.png"
    text = (
        "Договор подписан: Иванов Иван Иванович\n"
        "Контактный email: test@example.com\n"
        "ИНН: 7707083893"
    )
    _create_test_image(path, text)
    yield path

    # Очистка
    if path.exists():
        path.unlink()
    cloaked_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
    if cloaked_path.exists():
        cloaked_path.unlink()


@pytest.fixture
def large_image_path(tmp_path):
    """Создаёт FullHD изображение для теста производительности."""
    font_path = _find_cyrillic_font()
    if font_path is None:
        pytest.skip("Не найден системный TTF-шрифт с кириллицей")

    path = tmp_path / "fullhd.png"
    text = (
        "Договор подписан: Иванов Иван Иванович\n"
        "Контактный email: test@example.com\n"
        "ИНН: 7707083893\n"
        "Телефон: +7 (999) 123-45-67"
    )
    _create_test_image(path, text, size=(1920, 1080))
    yield path

    if path.exists():
        path.unlink()
    cloaked_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
    if cloaked_path.exists():
        cloaked_path.unlink()


# =========================================================================
# Тесты
# =========================================================================

def test_ocr_analyze_finds_entities(ocr_processor, sample_image_path):
    """Проверяет, что OCR находит сущности на изображении."""
    entities = ocr_processor.analyze_file(sample_image_path)

    categories = {e.category.value for e in entities}

    # Должны найтись хотя бы FIO и EMAIL (ИНН может не распознаться из-за OCR)
    assert "FIO" in categories, f"Ожидалось FIO, найдено: {categories}"
    assert "EMAIL" in categories, f"Ожидалось EMAIL, найдено: {categories}"

    # Проверяем, что у сущностей есть bbox
    for entity in entities:
        assert entity.bbox is not None, f"Сущность {entity.category} не имеет bbox"
        x1, y1, x2, y2 = entity.bbox
        assert x2 > x1, f"Некорректный bbox: x2={x2} <= x1={x1}"
        assert y2 > y1, f"Некорректный bbox: y2={y2} <= y1={y1}"


def test_ocr_process_pseudonymize_removes_pii(ocr_processor, sample_image_path, session):
    """Проверяет, что псевдонимизация удаляет ПДн с изображения."""
    output_path = ocr_processor.process_file(
        sample_image_path, session, mode="pseudonym"
    )

    assert output_path.exists()
    assert output_path.name.endswith("_cloaked.png")

    # Проверяем, что выходное изображение не содержит оригинальных ПДн
    # (через повторный OCR — текст не должен содержать оригиналы)
    entities_after = ocr_processor.analyze_file(output_path)
    texts_after = [e.original_text for e in entities_after]

    # Оригиналы не должны остаться
    assert "Иванов Иван Иванович" not in texts_after
    assert "test@example.com" not in texts_after


def test_ocr_process_redact_mode(ocr_processor, sample_image_path, session):
    """Проверяет режим маскирования (redact)."""
    output_path = ocr_processor.process_file(
        sample_image_path, session, mode="redact"
    )

    assert output_path.exists()
    assert output_path.name.endswith("_cloaked.png")

    # Проверяем, что выходные данные не содержат оригиналов
    entities_after = ocr_processor.analyze_file(output_path)
    texts_after = [e.original_text for e in entities_after]

    assert "Иванов Иван Иванович" not in texts_after
    assert "test@example.com" not in texts_after


def test_ocr_unsupported_format(ocr_processor, tmp_path):
    """Проверяет выброс ошибки для неподдерживаемого формата."""
    wrong_path = tmp_path / "file.txt"
    wrong_path.write_text("text", encoding="utf-8")

    with pytest.raises(CloakDocError) as exc_info:
        ocr_processor.analyze_file(wrong_path)

    assert exc_info.value.code == ERR_UNSUPPORTED_FORMAT


def test_ocr_file_too_large(ocr_processor, sample_image_path, monkeypatch):
    """Проверяет выброс ошибки при превышении лимита размера."""
    import app.settings

    monkeypatch.setattr(app.settings, "MAX_FILE_SIZE_MB", 0.0001)

    with pytest.raises(CloakDocError) as exc_info:
        ocr_processor.analyze_file(sample_image_path)

    assert exc_info.value.code == ERR_FILE_TOO_LARGE


def test_ocr_corrupted_file(ocr_processor, tmp_path):
    """Проверяет обработку повреждённого файла."""
    fake_img = tmp_path / "fake.png"
    fake_img.write_bytes(b"Not a real image file")

    with pytest.raises(CloakDocError) as exc_info:
        ocr_processor.analyze_file(fake_img)

    assert exc_info.value.code == ERR_CORRUPTED_FILE


def test_ocr_empty_image(ocr_processor, tmp_path):
    """Проверяет обработку изображения без текста."""
    path = tmp_path / "empty.png"
    # Создаём полностью белое изображение
    img = Image.new("RGB", (800, 400), color="white")
    img.save(path)

    with pytest.raises(CloakDocError) as exc_info:
        ocr_processor.analyze_file(path)

    assert exc_info.value.code == ERR_EMPTY_PDF_TEXT


def test_ocr_performance_fullhd(ocr_processor, large_image_path):
    """
    NFR-2: FullHD изображение должно обрабатываться < 5 секунд.
    """
    start = time.perf_counter()
    entities = ocr_processor.analyze_file(large_image_path)
    elapsed = time.perf_counter() - start

    assert elapsed < 5.0, f"Превышен лимит NFR-2: {elapsed:.2f} сек (нужно < 5 сек)"
    assert len(entities) >= 2, f"Слишком мало сущностей: {len(entities)}"

    print(f"\n[PERF] OCR FullHD (1920x1080): {elapsed:.2f} сек, найдено {len(entities)} сущностей")


def test_ocr_output_file_naming(ocr_processor, sample_image_path, session):
    """Проверяет, что выходной файл имеет суффикс _cloaked (NFR-3)."""
    output_path = ocr_processor.process_file(
        sample_image_path, session, mode="pseudonym"
    )

    assert output_path.stem.endswith("_cloaked")
    assert output_path.suffix == ".png"
    assert output_path.parent == sample_image_path.parent


def test_ocr_bbox_coordinates_in_original_space(ocr_processor, sample_image_path):
    """
    Проверяет, что bbox'ы возвращаются в координатах ОРИГИНАЛА,
    а не уменьшенного изображения.
    """
    # Загружаем оригинал, чтобы узнать его размер
    img = Image.open(sample_image_path)
    orig_width, orig_height = img.size
    img.close()

    entities = ocr_processor.analyze_file(sample_image_path)

    for entity in entities:
        if entity.bbox is not None:
            x1, y1, x2, y2 = entity.bbox
            # Координаты не должны выходить за пределы оригинала
            assert 0 <= x1 < orig_width, f"x1={x1} вне диапазона [0, {orig_width})"
            assert 0 <= y1 < orig_height, f"y1={y1} вне диапазона [0, {orig_height})"
            assert x2 <= orig_width, f"x2={x2} > {orig_width}"
            assert y2 <= orig_height, f"y2={y2} > {orig_height}"
