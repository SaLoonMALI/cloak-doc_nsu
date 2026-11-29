"""Контракт IPseudonymizer (ТЗ 4.1.3)."""
from abc import ABC, abstractmethod

from app.core.dto import SessionMapping


class IPseudonymizer(ABC):
    @abstractmethod
    def restore(self, ai_response_text: str, session: SessionMapping) -> str:
        """
        Сопоставляет псевдонимы из session.reverse_map в тексте ответа ИИ.
        Возвращает реконструированный текст с оригинальными данными.
        """
        raise NotImplementedError
