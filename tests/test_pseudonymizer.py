"""Тесты Pseudonymizer, RAM Store и ReverseDecoder (шаг 1.4)."""
import pytest

from app.core.dto import CategoryEnum, DetectedEntity, SessionMapping
from app.core.text_utils import apply_replacements, merge_entities
from app.detectors.validators import luhn_check
from app.pseudonymizer import PseudonymGenerator, PseudonymPool, ReverseDecoder
from app.storage.ram_store import RAMSessionStore

ALL = [c.value for c in CategoryEnum]


@pytest.fixture
def session():
    return SessionMapping()


@pytest.fixture
def generator():
    return PseudonymGenerator(PseudonymPool())


@pytest.fixture
def decoder():
    return ReverseDecoder()


def _fio(text="Иванов И.И.", start=0):
    return DetectedEntity(
        category=CategoryEnum.FIO, original_text=text,
        start_pos=start, end_pos=start + len(text),
    )


# --- Генератор ---
def test_generator_assigns_pseudonym(generator, session):
    e = _fio()
    generator.generate([e], session)
    assert e.pseudonym and e.pseudonym != "Иванов И.И."
    assert e.original_text == "Иванов И.И."          # оригинал не мутирует
    assert session.get_pseudonym("Иванов И.И.") == e.pseudonym


def test_generator_deterministic_same_original(generator, session):
    e1, e2 = _fio(start=0), _fio(start=50)
    generator.generate([e1, e2], session)
    assert e1.pseudonym == e2.pseudonym
    assert session.mappings_count == 1


def test_generator_case_and_space_normalization(generator, session):
    e1, e2 = _fio("Иванов И.И."), _fio("иванов  и.и.", start=30)
    generator.generate([e1, e2], session)
    assert e1.pseudonym == e2.pseudonym


def test_generator_unique_for_different_originals(generator, session):
    entities = [_fio("Иванов И.И.", 0), _fio("Петров П.П.", 20), _fio("Сидоров С.С.", 40)]
    generator.generate(entities, session)
    assert len({e.pseudonym for e in entities}) == 3


def test_generator_skips_inactive(generator, session):
    e = _fio()
    e.is_active = False
    generator.generate([e], session)
    assert e.pseudonym is None
    assert session.mappings_count == 0


def test_generator_pool_exhaustion_stays_unique(generator, session):
    entities = [_fio(f"Фамилия{i} И.И.", i * 20) for i in range(30)]
    generator.generate(entities, session)
    assert len({e.pseudonym for e in entities}) == 30
    assert len(session.reverse_map) == 30


def test_generator_synthetic_categories(generator, session):
    entities = [
        DetectedEntity(category=CategoryEnum.EMAIL, original_text="a@b.ru", start_pos=0, end_pos=6),
        DetectedEntity(category=CategoryEnum.PHONE, original_text="+79991234567", start_pos=10, end_pos=22),
        DetectedEntity(category=CategoryEnum.CARD, original_text="4111111111111111", start_pos=30, end_pos=46),
        DetectedEntity(category=CategoryEnum.INN_SNILS, original_text="7707083893", start_pos=50, end_pos=60),
    ]
    generator.generate(entities, session)
    email, phone, card, inn = (e.pseudonym for e in entities)
    assert email.endswith("@example.com") and email != "a@b.ru"
    assert phone.startswith("+7 (900)")
    assert luhn_check(card)                     # синтетическая карта валидна по Луну
    assert inn.startswith("[INN_SNILS_")


# --- Декодер ---
def test_decoder_restores(decoder, session):
    session.add_mapping("Иванов И.И.", "Смирнов А.В.")
    session.add_mapping("ООО Ромашка", 'ООО "Вектор"')
    answer = 'Смирнов А.В. работает в ООО "Вектор".'
    assert decoder.restore(answer, session) == 'Иванов И.И. работает в ООО Ромашка.'


def test_decoder_case_insensitive_and_upper(decoder, session):
    session.add_mapping("Иванов И.И.", "Смирнов А.В.")
    assert "Иванов И.И." in decoder.restore("смирнов а.в. пришёл.", session)
    assert "ИВАНОВ И.И." in decoder.restore("СМИРНОВ А.В. пришёл.", session)


def test_decoder_longest_first_single_pass(decoder, session):
    session.add_mapping("Иванов", "Соколов")
    session.add_mapping("Иванов И.И.", "Соколов Д.М.")
    restored = decoder.restore("Соколов Д.М. и Соколов — разные люди.", session)
    assert restored == "Иванов И.И. и Иванов — разные люди."


def test_decoder_no_double_replacement(decoder, session):
    # псевдоним одной сущности совпадает с оригиналом другой
    session.add_mapping("Петров П.П.", "Иванов И.И.")
    session.add_mapping("Иванов И.И.", "Смирнов А.В.")
    assert decoder.restore("Иванов И.И. упомянут.", session) == "Петров П.П. упомянут."


def test_decoder_word_boundary(decoder, session):
    session.add_mapping("Ромашка", "Вектор")
    assert decoder.restore("Векторный завод", session) == "Векторный завод"


def test_decoder_empty_session(decoder, session):
    assert decoder.restore("Любой текст", session) == "Любой текст"


def test_decoder_verbose_counter(decoder, session):
    session.add_mapping("Иванов И.И.", "Смирнов А.В.")
    text, count = decoder.restore_verbose("Смирнов А.В. и смирнов а.в.", session)
    assert count == 2 and text.count("Иванов И.И.") == 2


# --- RAM Store ---
def test_ram_store_lifecycle():
    store = RAMSessionStore(register_atexit=False)
    s1, s2 = store.create_session(), store.create_session()
    assert store.active_sessions_count == 2
    assert store.current_session is s2
    assert store.get_session(s1.session_id) is s1

    s1.add_mapping("test", "pseudo")
    store.destroy_session(s1.session_id)
    assert store.get_session(s1.session_id) is None
    assert s1.forward_map == {} and s1.reverse_map == {}
    assert store.active_sessions_count == 1

    store.destroy_all()
    assert store.active_sessions_count == 0
    assert store.current_session is None


# --- Применение замен / слияние ---
def test_apply_pseudonyms_and_redact(generator, session):
    text = "Иванов И.И., почта ivanov@example.com"
    entities = [
        _fio("Иванов И.И.", 0),
        DetectedEntity(category=CategoryEnum.EMAIL, original_text="ivanov@example.com",
                       start_pos=19, end_pos=37),
    ]
    generator.generate(entities, session)

    pseudo = apply_replacements(text, entities, mode="pseudonym")
    assert "Иванов И.И." not in pseudo and "ivanov@example.com" not in pseudo
    assert entities[0].pseudonym in pseudo

    redacted = apply_replacements(text, entities, mode="redact")
    assert "█" * 11 in redacted and "ivanov@example.com" not in redacted


def test_merge_entities_priority_and_no_overlap():
    ner = [DetectedEntity(category=CategoryEnum.FIO, original_text="Иванов Иван",
                          start_pos=0, end_pos=11)]
    regex = [DetectedEntity(category=CategoryEnum.CARD, original_text="4111111111111111",
                            start_pos=5, end_pos=21)]
    merged = merge_entities(ner, regex)
    assert len(merged) == 1
    assert merged[0].category == CategoryEnum.CARD


# --- Полный цикл FR-3 ---
def test_full_cycle(generator, decoder, session):
    text = "Иванов И.И. работает в ООО Ромашка, email ivanov@example.com"
    entities = [
        _fio("Иванов И.И.", 0),
        DetectedEntity(category=CategoryEnum.ORG, original_text="ООО Ромашка",
                       start_pos=22, end_pos=33),
        DetectedEntity(category=CategoryEnum.EMAIL, original_text="ivanov@example.com",
                       start_pos=41, end_pos=59),
    ]
    generator.generate(entities, session)
    safe_text = apply_replacements(text, entities, mode="pseudonym")

    # оригинальных данных не осталось
    for e in entities:
        assert e.original_text not in safe_text

    # имитация ответа LLM
    fio, org, email = (e.pseudonym for e in entities)
    ai_answer = f"{fio} является сотрудником {org}. Контакт: {email}."
    restored = decoder.restore(ai_answer, session)

    assert "Иванов И.И." in restored
    assert "ООО Ромашка" in restored
    assert "ivanov@example.com" in restored
