"""Тесты Natasha NER (адаптировано под Natasha 1.x)."""
import pytest
from app.core.dto import CategoryEnum
from app.detectors.natasha_engine import NatashaEngine


@pytest.fixture(scope="module")
def engine():
    """Создаём один раз на модуль (cold start дорогой)."""
    return NatashaEngine()


ALL_CATEGORIES = [c.value for c in CategoryEnum]


def test_detect_fio(engine):
    text = "Документ подписал Иванов Иван Иванович."
    results = engine.detect(text, ALL_CATEGORIES)
    fio_entities = [e for e in results if e.category == CategoryEnum.FIO]
    assert len(fio_entities) >= 1
    assert any("Иванов" in e.original_text for e in fio_entities)


def test_detect_org(engine):
    text = "Сотрудник работает в ООО Ромашка."
    results = engine.detect(text, ALL_CATEGORIES)
    org_entities = [e for e in results if e.category == CategoryEnum.ORG]
    assert len(org_entities) >= 1


def test_detect_loc(engine):
    text = "Встреча пройдёт в городе Москва на Тверской улице."
    results = engine.detect(text, ALL_CATEGORIES)
    loc_entities = [e for e in results if e.category == CategoryEnum.ADDRESS]
    assert len(loc_entities) >= 1


def test_empty_text(engine):
    results = engine.detect("", ALL_CATEGORIES)
    assert results == []


def test_category_filter(engine):
    text = "Иванов работает в ООО Ромашка в Москве."
    results = engine.detect(text, [CategoryEnum.FIO.value])
    assert all(e.category == CategoryEnum.FIO for e in results)


def test_multiple_fio(engine):
    text = "Иванов И.И. встретил Петрова П.П."
    results = engine.detect(text, ALL_CATEGORIES)
    fio_entities = [e for e in results if e.category == CategoryEnum.FIO]
    assert len(fio_entities) >= 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
