"""Абстрактные интерфейсы для обработчиков документов (ТЗ 4.1)."""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Union

from app.core.dto import DetectedEntity, SessionMapping


class IDocumentProcessor(ABC):
    """Контракт для обработчиков текстовых документов (.docx, .pdf)."""

    @abstractmethod
    def analyze_file(self, file_path: Union[str, Path]) -> List[DetectedEntity]:
        """Извлекает и анализирует сущности из файла."""
        pass

    @abstractmethod
    def process_file(
        self,
        file_path: Union[str, Path],
        session: SessionMapping,
        mode: str = "pseudonym",
    ) -> Path:
        """Применяет замены и сохраняет результат с суффиксом _cloaked (NFR-3)."""
        pass


class IImageProcessor(IDocumentProcessor):
    """
    Контракт для обработчиков изображений (скриншоты, сканы).
    Расширяет IDocumentProcessor: сущности имеют bbox-координаты.
    """

    @abstractmethod
    def analyze_file(self, file_path: Union[str, Path]) -> List[DetectedEntity]:
        """
        Распознаёт текст на изображении и возвращает список сущностей
        с заполненным полем bbox = (x1, y1, x2, y2) в координатах ОРИГИНАЛА.
        """
        pass
