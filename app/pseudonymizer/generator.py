"""Генератор детерминированных псевдонимов (FR-3, ТЗ 2.2 шаг 5)."""
from typing import Callable, Dict, List, Optional

from app.core.dto import CategoryEnum, DetectedEntity, SessionMapping
from app.pseudonymizer.pools import PseudonymPool


def _luhn_check_digit(number_without_check: str) -> str:
    """Вычисляет контрольную цифру по алгоритму Луна."""
    digits = [int(d) for d in number_without_check]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def _fake_card(index: int) -> str:
    """Синтетический, но валидный по Луну номер карты."""
    body = f"41111111111{index:04d}"[:15]
    body = body.ljust(15, "0")
    full = body + _luhn_check_digit(body)
    return " ".join(full[i:i + 4] for i in range(0, 16, 4))


def _fake_phone(index: int) -> str:
    return f"+7 (900) {index // 10000 % 1000:03d}-{index // 100 % 100:02d}-{index % 100:02d}"


def _fake_email(index: int) -> str:
    return f"user{index + 1}@example.com"


# Синтетические генераторы для категорий без словарного пула
SYNTHETIC: Dict[str, Callable[[int], str]] = {
    CategoryEnum.PHONE.value: _fake_phone,
    CategoryEnum.EMAIL.value: _fake_email,
    CategoryEnum.CARD.value: _fake_card,
}


class PseudonymGenerator:
    """
    Заполняет DetectedEntity.pseudonym и таблицу SessionMapping.

    Правила:
      * одинаковый оригинал (без учёта регистра/пробелов) -> одинаковый псевдоним;
      * разные оригиналы -> разные псевдонимы;
      * неактивные сущности (is_active=False) не обрабатываются;
      * original_text НИКОГДА не изменяется.
    """

    def __init__(self, pool: Optional[PseudonymPool] = None):
        self.pool = pool or PseudonymPool()

    def generate(
        self,
        entities: List[DetectedEntity],
        session: SessionMapping,
    ) -> List[DetectedEntity]:
        for entity in entities:
            if not entity.is_active or not entity.original_text.strip():
                continue

            existing = session.get_pseudonym(entity.original_text)
            if existing is not None:
                entity.pseudonym = existing
                continue

            pseudonym = self._allocate(entity.category, session)
            session.add_mapping(entity.original_text, pseudonym)
            entity.pseudonym = pseudonym

        return entities

    def _allocate(self, category: CategoryEnum, session: SessionMapping) -> str:
        cat = category.value
        # гарантируем уникальность обратного ключа
        for _ in range(1000):
            idx = session.next_index(cat)
            candidate = self.pool.get(cat, idx)
            if candidate is None:
                synth = SYNTHETIC.get(cat)
                candidate = synth(idx) if synth else f"[{cat}_{idx + 1}]"
            if session.get_original(candidate) is None:
                return candidate
        # практический недостижимый fallback
        return f"[{cat}_{session.mappings_count + 1}]"

    def generate_one(self, entity: DetectedEntity, session: SessionMapping) -> Optional[str]:
        self.generate([entity], session)
        return entity.pseudonym
