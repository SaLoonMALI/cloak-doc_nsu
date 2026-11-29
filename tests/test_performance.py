"""
Проверка NFR-2:
  - Текстовый блок / документ до 10 страниц — не более 3 секунд.
  - Анализ ~50К символов (эквивалент 10 страниц) должен укладываться в лимит.
"""
import time

import pytest

from app.core.orchestrator import TextAnalyzer
from app.core.dto import SessionMapping


LARGE_TEXT = (
    "Договор №1 от 01.01.2024.\n"
    "Сторона 1: ООО «Тест», ИНН 7707083893, г. Москва, ул. Ленина, д. 10.\n"
    "Представитель: Иванов Иван Иванович, email: ivanov@example.com, "
    "тел. +7 (999) 123-45-67.\n\n"
    + ("Стандартный пункт договора без ПДн. " * 1700)  # ~50К символов
    + "\n\nПодписи:\nИванов Иван Иванович / Петров Пётр Петрович\n"
    + "Карта 4111 1111 1111 1111, СНИЛС 112-233-445 95."
)


@pytest.fixture(scope="module")
def analyzer():
    return TextAnalyzer()


def test_large_text_analysis_under_3_seconds(analyzer):
    """NFR-2: анализ ~50К символов должен занимать < 3 секунд."""
    assert len(LARGE_TEXT) >= 45_000, f"Текст слишком короткий: {len(LARGE_TEXT)}"

    start = time.perf_counter()
    entities = analyzer.analyze(LARGE_TEXT)
    elapsed = time.perf_counter() - start

    assert elapsed < 3.0, f"Превышен лимит NFR-2: {elapsed:.2f} сек (нужно < 3 сек)"
    assert len(entities) >= 5, f"Слишком мало сущностей найдено: {len(entities)}"
    print(f"\n[PERF] Анализ {len(LARGE_TEXT)} символов: {elapsed:.2f} сек, "
          f"найдено {len(entities)} сущностей")


def test_large_text_pseudonymization_under_3_seconds(analyzer):
    """NFR-2: полный цикл псевдонимизации на ~50К символов < 3 сек."""
    session = SessionMapping()

    start = time.perf_counter()
    safe_text, entities = analyzer.pseudonymize(LARGE_TEXT, session)
    elapsed = time.perf_counter() - start

    assert elapsed < 3.0, f"Превышен лимит NFR-2: {elapsed:.2f} сек"
    assert "Иванов Иван Иванович" not in safe_text
    assert "7707083893" not in safe_text
    print(f"\n[PERF] Псевдонимизация {len(LARGE_TEXT)} символов: {elapsed:.2f} сек")


def test_empty_text_fast(analyzer):
    """Пустой текст должен обрабатываться мгновенно."""
    start = time.perf_counter()
    entities = analyzer.analyze("")
    elapsed = time.perf_counter() - start

    assert elapsed < 0.1
    assert entities == []


def test_short_text_fast(analyzer):
    """Короткий текст (< 100 символов) — < 0.5 сек."""
    text = "Иванов И.И., email ivanov@example.com, тел +7 (999) 123-45-67"

    start = time.perf_counter()
    entities = analyzer.analyze(text)
    elapsed = time.perf_counter() - start

    assert elapsed < 0.5
    assert len(entities) >= 3
