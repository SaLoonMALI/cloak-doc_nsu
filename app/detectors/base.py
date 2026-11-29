"""Абстрактный интерфейс детектора сущностей."""
from abc import ABC, abstractmethod
from typing import List

from app.core.dto import DetectedEntity


class IDetector(ABC):
    """Интерфейс детектора (по ТЗ раздел 4.1)."""
    
    @abstractmethod
    def detect(
        self,
        text: str,
        enabled_categories: List[str]
    ) -> List[DetectedEntity]:
        """
        Принимает исходный текст и список активных категорий.
        Возвращает отсортированный список без перекрывающихся интервалов.
        При пересечении приоритет отдаётся Regex или более длинной цепочке.
        """
        pass
