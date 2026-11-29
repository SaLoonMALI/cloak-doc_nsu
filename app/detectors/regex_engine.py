"""Regex Ruleset Engine — поиск структурированных ПДн."""
import re
from typing import List

from app.core.dto import CategoryEnum, DetectedEntity
from app.detectors.base import IDetector
from app.detectors.validators import (
    luhn_check, validate_russian_passport, validate_inn,
    validate_snils, validate_api_key,
)

# Приоритет категорий при разрешении пересечений (меньше = выше приоритет)
PRIORITY_RANK = {
    CategoryEnum.SECRET_KEY: 1,
    CategoryEnum.CARD: 2,
    CategoryEnum.INN_SNILS: 3,
    CategoryEnum.PASSPORT: 4,
    CategoryEnum.PHONE: 5,
    CategoryEnum.EMAIL: 6,
    CategoryEnum.FIO: 7,
    CategoryEnum.ADDRESS: 8,
    CategoryEnum.ORG: 9,
}


class RegexEngine(IDetector):
    """Детектор на основе регулярных выражений с валидацией."""
    
    PATTERNS = {
        # Упрощенный и надежный паттерн для ФИО (Фамилия И.О. или Фамилия Имя Отчество)
        CategoryEnum.FIO: re.compile(
            r"\b[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ]\.[А-ЯЁ]\.|\b[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ][а-яё]{2,}\b"
        ),
        CategoryEnum.EMAIL: re.compile(
            r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
        ),
        CategoryEnum.PHONE: re.compile(
            r"(?<!\d)(?:\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)"
        ),
        CategoryEnum.CARD: re.compile(
            r"\b(?:\d[ \-]?){13,18}\d\b"
        ),
        CategoryEnum.PASSPORT: re.compile(
            r"\b(?:серия|сер\.|№|номер|паспорт)?[\s:]*\d{4}[\s\-]?\d{6}\b",
            re.IGNORECASE,
        ),
        CategoryEnum.INN_SNILS: re.compile(
            r"\b\d{3}-\d{3}-\d{3}\s\d{2}\b|\b\d{10,12}\b"
        ),
        # Упрощенный и надежный паттерн для Адреса (г. Город, ул. Улица, д. Дом)
        CategoryEnum.ADDRESS: re.compile(
            r"(?i)(?:г\.|город)\s+[а-яё]+(?:,\s*(?:ул\.|улица|пр\.|проспект)\s+[а-яё]+)?(?:,\s*(?:д\.|дом)\s*\d+)?"
        ),
        CategoryEnum.SECRET_KEY: re.compile(
            r"(?i)(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}|bearer\s+[A-Za-z0-9\-._~+/]+=*)"
        ),
    }
    
    def detect(
        self,
        text: str,
        enabled_categories: List[str]
    ) -> List[DetectedEntity]:
        """Поиск всех сущностей с пост-валидацией."""
        entities: List[DetectedEntity] = []
        enabled_set = set(enabled_categories)
        
        for category, pattern in self.PATTERNS.items():
            if category.value not in enabled_set:
                continue
            
            for match in pattern.finditer(text):
                candidate = match.group(0)
                
                if len(candidate.strip()) < 3:
                    continue
                
                if not self._post_validate(category, candidate):
                    continue
                
                entities.append(DetectedEntity(
                    category=category,
                    original_text=candidate,
                    start_pos=match.start(),
                    end_pos=match.end(),
                ))
        
        return self._resolve_overlaps(entities)
    
    def _post_validate(self, category: CategoryEnum, text: str) -> bool:
        """Алгоритмическая валидация найденного фрагмента."""
        clean = re.sub(r'[\s\-()]', '', text)
        
        if category == CategoryEnum.FIO:
            return len(text.strip()) >= 8
        
        if category == CategoryEnum.CARD:
            return luhn_check(clean)
        
        if category == CategoryEnum.PASSPORT:
            return validate_russian_passport(clean)
        
        if category == CategoryEnum.INN_SNILS:
            if len(clean) == 11:
                return validate_snils(clean)
            if len(clean) == 10 or len(clean) == 12:
                return validate_inn(clean)
            return False
        
        if category == CategoryEnum.SECRET_KEY:
            return validate_api_key(text) is not None
        
        if category == CategoryEnum.ADDRESS:
            return len(text.strip()) >= 8
        
        return True
    
    def _resolve_overlaps(
        self, entities: List[DetectedEntity]
    ) -> List[DetectedEntity]:
        """Удаляет пересечения на основе PRIORITY_RANK."""
        if not entities:
            return []
        
        sorted_ents = sorted(
            entities,
            key=lambda e: (e.start_pos or 0, -(e.length))
        )
        
        result: List[DetectedEntity] = []
        for ent in sorted_ents:
            overlaps_with = None
            for existing in result:
                if self._overlaps(ent, existing):
                    overlaps_with = existing
                    break
            
            if overlaps_with is None:
                result.append(ent)
                continue
            
            ent_rank = PRIORITY_RANK.get(ent.category, 99)
            kept_rank = PRIORITY_RANK.get(overlaps_with.category, 99)
            
            if ent_rank < kept_rank:
                result.remove(overlaps_with)
                result.append(ent)
            elif ent_rank == kept_rank and ent.length > overlaps_with.length:
                result.remove(overlaps_with)
                result.append(ent)
        
        return sorted(result, key=lambda e: e.start_pos or 0)
    
    @staticmethod
    def _overlaps(a: DetectedEntity, b: DetectedEntity) -> bool:
        if a.start_pos is None or b.start_pos is None:
            return False
        return not (a.end_pos <= b.start_pos or b.end_pos <= a.start_pos)
