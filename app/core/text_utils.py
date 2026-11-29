"""Слияние находок детекторов и применение замен к тексту."""
from typing import Iterable, List, Optional

from app.core.dto import CategoryEnum, DetectedEntity

# Структурированные ПДн (Regex + чек-суммы) имеют приоритет над NER (ТЗ 4.1.1)
STRUCTURED_PRIORITY = {
    CategoryEnum.CARD,
    CategoryEnum.PASSPORT,
    CategoryEnum.INN_SNILS,
    CategoryEnum.SECRET_KEY,
    CategoryEnum.PHONE,
    CategoryEnum.EMAIL,
    CategoryEnum.FIO,
    CategoryEnum.ADDRESS,
}


def _overlaps(a: DetectedEntity, b: DetectedEntity) -> bool:
    if a.start_pos is None or b.start_pos is None:
        return False
    if a.page_num != b.page_num:
        return False
    return a.start_pos < b.end_pos and b.start_pos < a.end_pos


def _priority_key(entity: DetectedEntity) -> tuple:
    """
    Ключ для сортировки по приоритету:
      1. Структурированная категория (0) > NER (1)
      2. Более длинная сущность (убыв.)
      3. Ранняя позиция
    """
    return (
        0 if entity.category in STRUCTURED_PRIORITY else 1,
        -entity.length,
        entity.start_pos if entity.start_pos is not None else 0,
    )


def merge_entities(*sources: Iterable[DetectedEntity]) -> List[DetectedEntity]:
    """
    Объединяет результаты Regex и NER в непересекающийся список.
    Приоритет (ТЗ 4.1.1):
      * структурированная категория (Regex) > неструктурированная (NER);
      * при равном приоритете — более длинная сущность;
      * при равной длине — ранняя позиция.
    """
    flat: List[DetectedEntity] = [e for src in sources for e in src]
    flat.sort(key=_priority_key)

    accepted: List[DetectedEntity] = []
    for entity in flat:
        if entity.start_pos is None:
            accepted.append(entity)
            continue

        overlaps_with: Optional[DetectedEntity] = None
        for kept in accepted:
            if _overlaps(entity, kept):
                overlaps_with = kept
                break

        if overlaps_with is None:
            accepted.append(entity)
            continue

        ent_priority = 0 if entity.category in STRUCTURED_PRIORITY else 1
        kept_priority = 0 if overlaps_with.category in STRUCTURED_PRIORITY else 1

        if ent_priority < kept_priority:
            accepted.remove(overlaps_with)
            accepted.append(entity)
        elif ent_priority == kept_priority and entity.length > overlaps_with.length:
            accepted.remove(overlaps_with)
            accepted.append(entity)

    accepted.sort(key=lambda e: e.start_pos if e.start_pos is not None else 0)
    return accepted


def apply_replacements(
    text: str,
    entities: List[DetectedEntity],
    mode: str = "pseudonym",
    mask_char: str = "█",
) -> str:
    """
    Применяет замены к тексту.
      mode="pseudonym" — подставляет entity.pseudonym (FR-3);
      mode="redact"    — перекрывает маской той же длины (FR-1).
    Неактивные сущности пропускаются, порядокApplied — справа налево.
    """
    if mode not in {"pseudonym", "redact"}:
        raise ValueError(f"Неизвестный режим: {mode}")

    applicable = [
        e for e in merge_entities(entities)
        if e.is_active and e.start_pos is not None and e.end_pos is not None
    ]

    result = text
    for entity in sorted(applicable, key=lambda e: e.start_pos, reverse=True):
        if mode == "pseudonym":
            replacement: Optional[str] = entity.pseudonym
            if replacement is None:
                continue
        else:
            replacement = mask_char * max(1, entity.length)
        result = result[:entity.start_pos] + replacement + result[entity.end_pos:]
    return result
