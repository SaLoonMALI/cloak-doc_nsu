"""Интеграционные тесты для PdfProcessor (Шаг 2.2)."""
from pathlib import Path
from typing import Optional

import fitz
import pytest

from app.core.dto import SessionMapping
from app.errors import (
    CloakDocError,
    ERR_CORRUPTED_FILE,
    ERR_EMPTY_PDF_TEXT,
    ERR_FILE_TOO_LARGE,
    ERR_UNSUPPORTED_FORMAT,
)
from app.processors.pdf_processor import PdfProcessor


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


def find_cyrillic_font() -> Optional[Path]:
    """Ищет первый доступный системный TTF-шрифт с кириллицей."""
    for candidate in _FONT_CANDIDATES:
        path = Path(candidate)
        if path.exists():
            return path
    return None


@pytest.fixture
def temp_pdf_path(tmp_path):
    """
    Создаёт PDF с настоящей кириллицей через системный TTF-шрифт.

    ВАЖНО: встроенные helv/tiro PyMuPDF не поддерживают кириллицу и дают точки.
    Поэтому используем fontfile с реальным TTF-шрифтом.
    """
    font_path = find_cyrillic_font()
    if font_path is None:
        pytest.skip(
            "Не найден системный TTF-шрифт с кириллицей. "
            "Установите DejaVuSans, LiberationSans или NotoSans."
        )

    path = tmp_path / "sample.pdf"

    doc = fitz.open()
    page = doc.new_page()

    fontname = "TestCyrillicFont"
    page.insert_font(fontname=fontname, fontfile=str(font_path))

    page.insert_text(
        (72, 72),
        "Договор подписан: Иванов Иван Иванович.",
        fontname=fontname,
        fontsize=12,
    )
    page.insert_text(
        (72, 100),
        "Контактный email: test@example.com",
        fontname=fontname,
        fontsize=12,
    )
    page.insert_text(
        (72, 128),
        "ИНН: 7707083893",
        fontname=fontname,
        fontsize=12,
    )

    doc.save(path)
    doc.close()

    # === SANITY CHECK ===
    # Убеждаемся, что PyMuPDF действительно читает кириллицу из созданного PDF
    check_doc = fitz.open(path)
    raw_text = check_doc[0].get_text("text")
    check_doc.close()

    assert "Иванов" in raw_text, (
        "КРИТИЧЕСКАЯ ОШИБКА ФИКСТУРЫ: PDF создан некорректно. "
        f"PyMuPDF извлёк: {repr(raw_text[:100])}"
    )

    yield path

    # Очистка
    if path.exists():
        path.unlink()
    cloaked_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
    if cloaked_path.exists():
        cloaked_path.unlink()


@pytest.fixture
def processor():
    return PdfProcessor()


@pytest.fixture
def session():
    return SessionMapping()


# =========================================================================
# Тесты
# =========================================================================

def test_pdf_analyze_finds_entities(processor, temp_pdf_path):
    """Проверяет, что анализатор находит сущности в PDF."""
    entities = processor.analyze_file(temp_pdf_path)
    categories = {e.category.value for e in entities}

    assert "FIO" in categories, f"Ожидалось FIO, найдено: {categories}"
    assert "EMAIL" in categories
    assert "INN_SNILS" in categories


def test_pdf_process_pseudonymize_removes_pii(processor, temp_pdf_path, session):
    """Проверяет, что псевдонимизация удаляет исходные ПДн из PDF."""
    output_path = processor.process_file(temp_pdf_path, session, mode="pseudonym")

    assert output_path.exists()
    assert output_path.name.endswith("_cloaked.pdf")

    doc = fitz.open(output_path)
    full_text = "".join(page.get_text("text") for page in doc)
    doc.close()

    assert "Иванов Иван Иванович" not in full_text
    assert "test@example.com" not in full_text
    assert "7707083893" not in full_text


def test_pdf_process_redact_mode(processor, temp_pdf_path, session):
    """Проверяет режим физического удаления (redact)."""
    output_path = processor.process_file(temp_pdf_path, session, mode="redact")

    doc = fitz.open(output_path)
    full_text = "".join(page.get_text("text") for page in doc)
    doc.close()

    assert "Иванов Иван Иванович" not in full_text
    assert "test@example.com" not in full_text
    assert "7707083893" not in full_text


def test_pdf_unsupported_format(processor, tmp_path):
    """Проверяет выброс ошибки для неподдерживаемого формата."""
    wrong_path = tmp_path / "file.txt"
    wrong_path.write_text("text", encoding="utf-8")

    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(wrong_path)

    assert exc_info.value.code == ERR_UNSUPPORTED_FORMAT


def test_pdf_file_too_large(processor, temp_pdf_path, monkeypatch):
    """Проверяет выброс ошибки при превышении лимита размера."""
    import app.settings

    monkeypatch.setattr(app.settings, "MAX_FILE_SIZE_MB", 0.0001)

    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(temp_pdf_path)

    assert exc_info.value.code == ERR_FILE_TOO_LARGE


def test_pdf_corrupted_file(processor, tmp_path):
    """Проверяет обработку повреждённого файла."""
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_bytes(b"Not a real PDF file")

    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(fake_pdf)

    assert exc_info.value.code == ERR_CORRUPTED_FILE


def test_pdf_empty_text_layer(processor, tmp_path):
    """Проверяет обработку PDF без читаемого текстового слоя (скан)."""
    doc = fitz.open()
    doc.new_page()

    empty_pdf = tmp_path / "empty.pdf"
    doc.save(empty_pdf)
    doc.close()

    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(empty_pdf)

    assert exc_info.value.code == ERR_EMPTY_PDF_TEXT


def test_pdf_page_limit(processor, tmp_path):
    """Проверяет ограничение на количество страниц."""
    import app.settings

    font_path = find_cyrillic_font()
    if font_path is None:
        pytest.skip("Не найден системный TTF-шрифт с кириллицей")

    # Создаём PDF с 35 страницами (больше лимита 30)
    doc = fitz.open()
    fontname = "TestFont"
    for i in range(35):
        page = doc.new_page()
        page.insert_font(fontname=fontname, fontfile=str(font_path))
        page.insert_text(
            (72, 72),
            f"Страница {i + 1}: Иванов Иван Иванович",
            fontname=fontname,
            fontsize=12,
        )

    big_pdf = tmp_path / "big.pdf"
    doc.save(big_pdf)
    doc.close()

    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(big_pdf)

    assert exc_info.value.code == ERR_FILE_TOO_LARGE


def test_pdf_output_file_naming(processor, temp_pdf_path, session):
    """Проверяет, что выходной файл имеет суффикс _cloaked (NFR-3)."""
    output_path = processor.process_file(temp_pdf_path, session, mode="pseudonym")

    assert output_path.stem.endswith("_cloaked")
    assert output_path.suffix == ".pdf"
    assert output_path.parent == temp_pdf_path.parent


def test_pdf_original_not_overwritten(processor, temp_pdf_path, session):
    """Проверяет, что исходный файл не перезаписывается (NFR-3)."""
    original_size = temp_pdf_path.stat().st_size

    processor.process_file(temp_pdf_path, session, mode="pseudonym")

    # Исходный файл должен остаться нетронутым
    assert temp_pdf_path.exists()
    assert temp_pdf_path.stat().st_size == original_size
