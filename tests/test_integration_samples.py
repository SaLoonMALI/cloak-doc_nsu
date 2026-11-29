"""
Интеграционные тесты на 20+ образцах документов (ТЗ 1.5).
Проверяет:
  - полноту детекции (все expected_categories найдены);
  - корректность псевдонимизации (исходные данные не остались в тексте);
  - детерминизм (повторный запуск даёт те же псевдонимы);
  - обратимость (ReverseDecoder восстанавливает оригиналы).
"""
import pytest

from app.core.dto import CategoryEnum, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.pseudonymizer import ReverseDecoder
from tests.fixtures.samples import SAMPLES


@pytest.fixture(scope="module")
def analyzer():
    return TextAnalyzer()


@pytest.fixture
def session():
    return SessionMapping()


@pytest.fixture
def decoder():
    return ReverseDecoder()


@pytest.mark.parametrize(
    "sample",
    SAMPLES,
    ids=[s["name"] for s in SAMPLES],
)
def test_sample_detection_coverage(analyzer, sample):
    """Все ожидаемые категории должны быть найдены."""
    entities = analyzer.analyze(sample["text"])
    found_categories = {e.category for e in entities if e.is_active}

    missing = sample["expected_categories"] - found_categories
    assert not missing, (
        f"Образец «{sample['name']}»: не найдены категории {missing}. "
        f"Найдено: {found_categories}"
    )


@pytest.mark.parametrize(
    "sample",
    [s for s in SAMPLES if s["forbidden_originals"]],
    ids=[s["name"] for s in SAMPLES if s["forbidden_originals"]],
)
def test_sample_pseudonymization_removes_originals(analyzer, session, sample):
    """После псевдонимизации ни один исходный фрагмент не должен остаться."""
    safe_text, entities = analyzer.pseudonymize(sample["text"], session)

    for original in sample["forbidden_originals"]:
        normalized_safe = " ".join(safe_text.split())
        normalized_original = " ".join(original.split())
        assert normalized_original not in normalized_safe, (
            f"Образец «{sample['name']}»: оригинал «{original}» остался в безопасном тексте"
        )


@pytest.mark.parametrize(
    "sample",
    [s for s in SAMPLES if s["expected_categories"]],
    ids=[s["name"] for s in SAMPLES if s["expected_categories"]],
)
def test_sample_pseudonymization_deterministic(analyzer, sample):
    """Повторный запуск на том же тексте даёт те же псевдонимы."""
    session1 = SessionMapping()
    session2 = SessionMapping()

    _, entities1 = analyzer.pseudonymize(sample["text"], session1)
    _, entities2 = analyzer.pseudonymize(sample["text"], session2)

    def _map(ents):
        return {(e.category, e.original_text): e.pseudonym for e in ents if e.pseudonym}

    assert _map(entities1) == _map(entities2), (
        f"Образец «{sample['name']}»: псевдонимы не детерминированы"
    )


@pytest.mark.parametrize(
    "sample",
    [s for s in SAMPLES if s["expected_categories"]],
    ids=[s["name"] for s in SAMPLES if s["expected_categories"]],
)
def test_sample_reverse_decoder_restores(analyzer, session, decoder, sample):
    """
    Полный цикл FR-3: псевдонимизация -> имитация ответа LLM -> восстановление.
    Проверяем, что хотя бы одна сущность была восстановлена.
    """
    safe_text, entities = analyzer.pseudonymize(sample["text"], session)

    # Имитируем ответ LLM — он использует те же псевдонимы
    ai_response = safe_text

    restored = decoder.restore(ai_response, session)

    # Для каждого forbidden_original проверяем, вернулся ли он
    restored_count = 0
    for original in sample["forbidden_originals"]:
        if original in restored:
            restored_count += 1

    # Если есть forbidden_originals, хотя бы один должен вернуться
    if sample["forbidden_originals"]:
        assert restored_count >= 1, (
            f"Образец «{sample['name']}»: ReverseDecoder не восстановил ни одного оригинала. "
            f"Safe text: {safe_text[:100]}..., Restored: {restored[:100]}..."
        )


@pytest.mark.parametrize(
    "sample",
    SAMPLES,
    ids=[s["name"] for s in SAMPLES],
)
def test_sample_no_overlapping_entities(analyzer, sample):
    """Результат merge_entities не должен содержать пересечений."""
    entities = analyzer.analyze(sample["text"])
    positioned = [e for e in entities if e.start_pos is not None and e.end_pos is not None]

    for i, e1 in enumerate(positioned):
        for e2 in positioned[i + 1:]:
            assert not (e1.start_pos < e2.end_pos and e2.start_pos < e1.end_pos), (
                f"Образец «{sample['name']}»: пересечение "
                f"{e1.category.value} [{e1.start_pos}:{e1.end_pos}] "
                f"и {e2.category.value} [{e2.start_pos}:{e2.end_pos}]"
            )


def test_all_samples_count():
    """Проверяем, что образцов действительно 20+ (требование ТЗ 1.5)."""
    assert len(SAMPLES) >= 20, f"Мало образцов: {len(SAMPLES)}, нужно 20+"
