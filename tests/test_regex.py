"""Тесты Regex Engine + валидаторов."""
import pytest
from app.core.dto import CategoryEnum
from app.detectors.regex_engine import RegexEngine
from app.detectors.validators import (
    luhn_check, validate_russian_passport, validate_inn, validate_snils,
)


# === Валидаторы ===
def test_luhn_valid():
    assert luhn_check("4111111111111111") is True  # Тестовая Visa
    assert luhn_check("5500000000000004") is True  # Тестовая MC


def test_luhn_invalid():
    assert luhn_check("4111111111111112") is False
    assert luhn_check("1234") is False


def test_passport_valid():
    assert validate_russian_passport("4510 123456") is True
    assert validate_russian_passport("4510123456") is True


def test_passport_invalid():
    assert validate_russian_passport("12345") is False
    assert validate_russian_passport("abcd123456") is False


def test_inn_valid():
    assert validate_inn("7707083893") is True  # ИНН Сбербанка (10 цифр)
    assert validate_inn("500100732259") is True  # 12 цифр


def test_inn_invalid():
    assert validate_inn("1234567890") is False
    assert validate_inn("123") is False


def test_snils_valid():
    assert validate_snils("11223344595") is True


def test_snils_invalid():
    assert validate_snils("12345678901") is False


# === Regex Engine ===
ALL_CATEGORIES = [c.value for c in CategoryEnum]


def test_detect_email():
    engine = RegexEngine()
    results = engine.detect("Мой email: test@example.com", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.EMAIL for e in results)


def test_detect_phone():
    engine = RegexEngine()
    results = engine.detect("Звоните: +7 (999) 123-45-67", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.PHONE for e in results)


def test_detect_card():
    engine = RegexEngine()
    results = engine.detect("Карта: 4111 1111 1111 1111", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.CARD for e in results)


def test_detect_passport():
    engine = RegexEngine()
    results = engine.detect("Паспорт 4510 123456", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.PASSPORT for e in results)


def test_detect_inn():
    engine = RegexEngine()
    results = engine.detect("ИНН 7707083893", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.INN_SNILS for e in results)


def test_detect_api_key():
    engine = RegexEngine()
    results = engine.detect("KEY=sk-abc123def456ghi789jkl012mno345", ALL_CATEGORIES)
    assert any(e.category == CategoryEnum.SECRET_KEY for e in results)


def test_no_false_positive_on_short_numbers():
    engine = RegexEngine()
    results = engine.detect("Заказ №12345 от 2024 года", ALL_CATEGORIES)
    # Не должно детектировать короткие числа как ИНН/СНИЛС
    assert not any(e.category == CategoryEnum.INN_SNILS for e in results)


def test_category_filter():
    engine = RegexEngine()
    results = engine.detect(
        "Email: test@example.com, карта 4111111111111111",
        [CategoryEnum.EMAIL.value]  # Только email
    )
    assert len(results) == 1
    assert results[0].category == CategoryEnum.EMAIL


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
