"""
Core Orchestrator — связывает детекторы, псевдонимизатор и текстовые утилиты
в единый пайплайн анализа текста (ТЗ 2.2, шаг 2-5).
"""
from typing import List, Optional, Tuple

from app.core.dto import CategoryEnum, DetectedEntity, SessionMapping
from app.core.text_utils import apply_replacements, merge_entities
from app.detectors.natasha_engine import NatashaEngine
from app.detectors.regex_engine import RegexEngine
from app.pseudonymizer import PseudonymGenerator


class TextAnalyzer:
    def __init__(self):
        self._regex = RegexEngine()
        self._natasha = NatashaEngine()
        self._generator = PseudonymGenerator()

    def analyze(
        self,
        text: str,
        enabled_categories: Optional[List[str]] = None,
    ) -> List[DetectedEntity]:
        if not text or not text.strip():
            return []

        cats = enabled_categories or [c.value for c in CategoryEnum]

        regex_results = self._regex.detect(text, cats)
        natasha_results = self._natasha.detect(text, cats)

        return merge_entities(regex_results, natasha_results)

    def pseudonymize(
        self,
        text: str,
        session: SessionMapping,
        enabled_categories: Optional[List[str]] = None,
    ) -> Tuple[str, List[DetectedEntity]]:
        entities = self.analyze(text, enabled_categories)
        self._generator.generate(entities, session)
        safe_text = apply_replacements(text, entities, mode="pseudonym")
        return safe_text, entities

    def redact(
        self,
        text: str,
        enabled_categories: Optional[List[str]] = None,
        mask_char: str = "█",
    ) -> Tuple[str, List[DetectedEntity]]:
        entities = self.analyze(text, enabled_categories)
        redacted = apply_replacements(text, entities, mode="redact", mask_char=mask_char)
        return redacted, entities

    @property
    def regex_engine(self) -> RegexEngine:
        return self._regex

    @property
    def natasha_engine(self) -> NatashaEngine:
        return self._natasha
