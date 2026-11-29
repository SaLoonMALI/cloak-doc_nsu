"""Модуль данных (DTO) — центральные объекты CloakDoc (ТЗ 3.1)."""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Tuple
import uuid


class CategoryEnum(str, Enum):
    """Категории обнаруживаемых сущностей (ТЗ 3.1)."""
    FIO = "FIO"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    CARD = "CARD"
    PASSPORT = "PASSPORT"
    INN_SNILS = "INN_SNILS"
    ADDRESS = "ADDRESS"
    ORG = "ORG"
    SECRET_KEY = "SECRET_KEY"
    CUSTOM = "CUSTOM"


@dataclass
class DetectedEntity:
    """Обнаруженный фрагмент с координатами (ТЗ 3.1)."""
    entity_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    category: CategoryEnum = CategoryEnum.CUSTOM
    original_text: str = ""
    start_pos: Optional[int] = None
    end_pos: Optional[int] = None
    bbox: Optional[Tuple[int, int, int, int]] = None  # (x1, y1, x2, y2)
    page_num: int = 0
    is_active: bool = True
    # --- Расширение MVP: результат режима «Псевдонимизация» ---
    pseudonym: Optional[str] = None

    def __post_init__(self):
        if isinstance(self.category, str):
            self.category = CategoryEnum(self.category)

    @property
    def length(self) -> int:
        """Длина сущности (приоритет при разрешении пересечений)."""
        return len(self.original_text)

    @property
    def replacement(self) -> Optional[str]:
        """Что подставлять вместо оригинала (псевдоним, если задан)."""
        return self.pseudonym


@dataclass
class SessionMapping:
    """
    Контекст текущей сессии псевдонимизации (ТЗ 3.1, 3.2).
    Хранится ИСКЛЮЧИТЕЛЬНО в RAM (NFR-3).
    """
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    forward_map: Dict[str, str] = field(default_factory=dict)  # original.lower() -> pseudonym
    reverse_map: Dict[str, str] = field(default_factory=dict)  # pseudonym.lower() -> original
    # Счётчики выдачи псевдонимов по категориям (детерминизм внутри сессии)
    pool_counters: Dict[str, int] = field(default_factory=dict)

    # --- Нормализация ключей (ТЗ 3.2.1) ---
    @staticmethod
    def _norm(value: str) -> str:
        return " ".join(value.split()).lower()

    def add_mapping(self, original: str, pseudonym: str) -> None:
        """Добавляет пару с нормализацией ключей к нижнему регистру."""
        fkey = self._norm(original)
        rkey = self._norm(pseudonym)
        self.forward_map[fkey] = pseudonym
        # Регистр оригинала сохраняем как впервые обнаружен
        self.reverse_map.setdefault(rkey, original)

    def get_pseudonym(self, original: str) -> Optional[str]:
        return self.forward_map.get(self._norm(original))

    def get_original(self, pseudonym: str) -> Optional[str]:
        return self.reverse_map.get(self._norm(pseudonym))

    def next_index(self, category: str) -> int:
        """Возвращает и инкрементирует счётчик пула для категории."""
        idx = self.pool_counters.get(category, 0)
        self.pool_counters[category] = idx + 1
        return idx

    @property
    def mappings_count(self) -> int:
        return len(self.forward_map)

    def clear(self) -> None:
        """Затирание ссылок (ТЗ 3.2.2 / NFR-3)."""
        self.forward_map.clear()
        self.reverse_map.clear()
        self.pool_counters.clear()


@dataclass
class DailyUsageConfig:
    """Конфигурация лимитов (Free-тариф, ТЗ 3.1)."""
    current_date: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    processed_count: int = 0
    is_pro: bool = False
    enabled_categories: List[str] = field(
        default_factory=lambda: [c.value for c in CategoryEnum]
    )

    def can_process(self, daily_limit: int) -> bool:
        if self.is_pro:
            return True
        return self.processed_count < daily_limit

    def increment(self) -> None:
        self.processed_count += 1

    def reset_if_new_day(self) -> None:
        today = datetime.now().strftime("%Y-%m-%d")
        if self.current_date != today:
            self.current_date = today
            self.processed_count = 0
