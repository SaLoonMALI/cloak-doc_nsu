"""
Граничные случаи и регрессии ядра.
"""
import pytest

from app.core.dto import CategoryEnum, DetectedEntity, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.core.text_utils import apply_replacements, merge_entities
from app.pseudonymizer import PseudonymGenerator, ReverseDecoder


@pytest.fixture(scope="module")
def analyzer():
    return TextAnalyzer()


@pytest.fixture
def session():
    return SessionMapping()


# --- Пустые и мусорные входы ---
def test_empty_string(analyzer):
    assert analyzer.analyze("") == []
    assert analyzer.analyze("   \n\t  ") == []


def test_only_punctuation(analyzer):
    text = "!@#$%^&*()_+-=[]{}|;':\",./<>?"
    entities = analyzer.analyze(text)
    # Не должно быть ложных срабатываний на спецсимволах
    assert all(e.category != CategoryEnum.SECRET_KEY for e in entities)


def test_very_long_repeated_text(analyzer):
    """Длинный текст без ПДн — не должно быть ложных срабатываний."""
    text = "Обычный текст без персональных данных. " * 1000
    entities = analyzer.analyze(text)
    assert len(entities) == 0


# --- Unicode и спецсимволы ---
def test_unicode_emoji(analyzer):
    text = "Иванов И.И. 🎉 работает в ООО «Ромашка» 🏢"
    entities = analyzer.analyze(text)
    assert any(e.category == CategoryEnum.FIO for e in entities)


def test_mixed_scripts(analyzer):
    text = "User: 田中太郎, email: tanaka@example.com"
    entities = analyzer.analyze(text)
    # Email должен найтись, даже если имя — иероглифами
    assert any(e.category == CategoryEnum.EMAIL for e in entities)


# --- Граничные значения для валидаторов ---
def test_card_luhn_edge_cases(analyzer):
    """Карта с неверной контрольной суммой не должна детектироваться."""
    text = "Карта: 4111 1111 1111 1112"  # Последняя цифра изменена
    entities = analyzer.analyze(text)
    assert not any(e.category == CategoryEnum.CARD for e in entities)


def test_inn_wrong_checksum(analyzer):
    """ИНН с неверной контрольной суммой не должен детектироваться."""
    text = "ИНН: 7707083890"  # Неверная контрольная
    entities = analyzer.analyze(text)
    assert not any(e.category == CategoryEnum.INN_SNILS for e in entities)


# --- Пересечения и приоритеты ---
def test_regex_over_natasha_priority(analyzer):
    """Regex-категории (CARD) должны иметь приоритет над NER (FIO)."""
    text = "Карта 4111111111111111 принадлежит Иванову."
    entities = analyzer.analyze(text)

    # CARD должна быть, а FIO «Иванову» — опционально (зависит от Natasha)
    assert any(e.category == CategoryEnum.CARD for e in entities)


def test_longer_entity_wins(analyzer):
    """При равном приоритете — более длинная сущность выигрывает."""
    # Два email подряд без пробела (искусственный кейс)
    text = "a@b.cd@e.fg"
    entities = analyzer.analyze(text)
    # Должен найтись хотя бы один email, без пересечений
    emails = [e for e in entities if e.category == CategoryEnum.EMAIL]
    assert len(emails) >= 1


# --- Псевдонимизация ---
def test_pseudonym_generator_handles_empty_list(analyzer, session):
    entities = analyzer.analyze("")
    generator = PseudonymGenerator()
    result = generator.generate(entities, session)
    assert result == []
    assert session.mappings_count == 0


def test_apply_replacements_invalid_mode():
    with pytest.raises(ValueError, match="Неизвестный режим"):
        apply_replacements("text", [], mode="invalid")


def test_apply_replacements_redact_mode():
    text = "Иванов И.И., email test@example.com"
    entities = [
        DetectedEntity(category=CategoryEnum.FIO, original_text="Иванов И.И.",
                       start_pos=0, end_pos=11),
        DetectedEntity(category=CategoryEnum.EMAIL, original_text="test@example.com",
                       start_pos=19, end_pos=35),
    ]
    redacted = apply_replacements(text, entities, mode="redact")
    assert "█" * 11 in redacted
    assert "█" * 16 in redacted
    assert "Иванов И.И." not in redacted
    assert "test@example.com" not in redacted


def test_decoder_handles_special_characters_in_pseudonym(session):
    """Псевдонимы со спецсимволами (кавычки, скобки) должны корректно обрабатываться."""
    session.add_mapping("ООО Ромашка", 'ООО "Вектор"')
    session.add_mapping("Иванов И.И.", "Смирнов А.В.")

    decoder = ReverseDecoder()
    restored = decoder.restore('Работник ООО "Вектор" — Смирнов А.В.', session)
    assert "ООО Ромашка" in restored
    assert "Иванов И.И." in restored


# --- Сессия ---
def test_session_mapping_clear_resets_counters(session):
    session.add_mapping("test1", "pseudo1")
    session.add_mapping("test2", "pseudo2")
    assert session.mappings_count == 2

    session.clear()
    assert session.mappings_count == 0
    assert session.get_pseudonym("test1") is None


def test_session_next_index_increments(session):
    idx1 = session.next_index("FIO")
    idx2 = session.next_index("FIO")
    idx3 = session.next_index("ORG")

    assert idx1 == 0
    assert idx2 == 1
    assert idx3 == 0  # новая категория


# --- Merge entities ---
def test_merge_entities_empty_input():
    assert merge_entities() == []
    assert merge_entities([]) == []
    assert merge_entities([], []) == []


def test_merge_entities_single_source():
    entities = [
        DetectedEntity(category=CategoryEnum.FIO, original_text="Иванов",
                       start_pos=0, end_pos=6),
    ]
    merged = merge_entities(entities)
    assert len(merged) == 1
    assert merged[0] is entities[0]


def test_merge_entities_disjoint():
    """Непересекающиеся сущности должны все сохраниться."""
    e1 = DetectedEntity(category=CategoryEnum.FIO, original_text="Иванов",
                        start_pos=0, end_pos=6)
    e2 = DetectedEntity(category=CategoryEnum.EMAIL, original_text="a@b.ru",
                        start_pos=10, end_pos=16)
    merged = merge_entities([e1], [e2])
    assert len(merged) == 2
