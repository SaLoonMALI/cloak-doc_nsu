"""ReverseDecoder — восстановление ответов LLM (FR-3.c, ТЗ 2.2 шаг 7)."""
import re
from typing import Dict, List, Optional, Tuple

from app.core.dto import SessionMapping
from app.pseudonymizer.base import IPseudonymizer


class ReverseDecoder(IPseudonymizer):
    """
    Однопроходная замена.
    Особенности:
      * длинные псевдонимы имеют приоритет над короткими;
      * регистронезависимый поиск, регистр оригинала сохраняется;
      * границы слов только там, где край псевдонима — буквенно-цифровой.
    """

    def restore(self, ai_response_text: str, session: SessionMapping) -> str:
        text, _ = self.restore_verbose(ai_response_text, session)
        return text

    def restore_verbose(
        self,
        ai_response_text: str,
        session: SessionMapping,
        extra_reverse_map: Optional[Dict[str, str]] = None,
    ) -> Tuple[str, int]:
        """Возвращает (текст, количество восстановленных подстановок)."""
        if not ai_response_text:
            return ai_response_text, 0

        lookup: Dict[str, str] = dict(session.reverse_map)
        if extra_reverse_map:
            lookup.update(extra_reverse_map)
        if not lookup:
            return ai_response_text, 0

        ordered = sorted(lookup.items(), key=lambda kv: len(kv[0]), reverse=True)
        pattern = re.compile(
            "|".join(self._wrap(re.escape(p)) for p, _ in ordered),
            re.IGNORECASE,
        )

        counter = 0

        def _replace(match: "re.Match") -> str:
            nonlocal counter
            found = match.group(0)
            original = lookup.get(found.lower())
            if original is None:
                return found
            counter += 1
            return self._match_case(found, original)

        return pattern.sub(_replace, ai_response_text), counter

    def restore_batch(self, texts: List[str], session: SessionMapping) -> List[str]:
        return [self.restore(t, session) for t in texts]

    @staticmethod
    def _wrap(escaped: str) -> str:
        """Добавляет \\b только по «словесным» краям псевдонима."""
        if not escaped:
            return escaped
        
        first, last = escaped[0], escaped[-1]
        prefix = r"\b" if first.isalnum() or first == "_" else ""
        suffix = r"\b" if last.isalnum() or last == "_" else ""
        return f"{prefix}{escaped}{suffix}"

    @staticmethod
    def _match_case(found: str, original: str) -> str:
        """
        Применяет верхний регистр к оригиналу, ТОЛЬКО если найденный псевдоним 
        состоит исключительно из букв и написан в верхнем регистре.
        Это предотвращает превращение "Bearer token" в "BEARER TOKEN" из-за псевдонима "[SECRET_KEY_1]".
        """
        # Проверяем, что 'found' содержит только буквы и они в верхнем регистре
        if found.isalpha() and found.isupper() and len(found) > 1:
            return original.upper()
        return original
