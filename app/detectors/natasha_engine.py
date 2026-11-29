"""Natasha NER — извлечение неструктурированных сущностей (PER, ORG, LOC).
Оптимизировано для производительности: предфильтрация предложений.
"""
import re
from typing import List

from natasha import (
    Doc,
    MorphVocab,
    Segmenter,
    NamesExtractor,
    AddrExtractor,
    NewsEmbedding,
    NewsMorphTagger,
    NewsSyntaxParser,
    NewsNERTagger,
    PER,
    ORG,
    LOC,
)

from app.core.dto import CategoryEnum, DetectedEntity
from app.detectors.base import IDetector


# Паттерн для быстрой проверки: есть ли в предложении потенциальные сущности
_HAS_ENTITIES_PATTERN = re.compile(
    r'[А-ЯЁ][а-яё]{2,}'  # хотя бы одно слово с заглавной буквы
)


class NatashaEngine(IDetector):
    """NER-детектор на базе Natasha 1.x с оптимизацией производительности."""
    
    def __init__(self):
        self.morph_vocab = MorphVocab()
        self.segmenter = Segmenter()
        self.names_extractor = NamesExtractor(self.morph_vocab)
        self.addr_extractor = AddrExtractor(self.morph_vocab)
        
        # NER-пайплайн для ORG (инициализируем лениво)
        self._emb = None
        self._morph_tagger = None
        self._syntax_parser = None
        self._ner_tagger = None
    
    def _init_ner_pipeline(self):
        """Ленивая инициализация тяжелого NER-пайплайна."""
        if self._emb is None:
            self._emb = NewsEmbedding()
            self._morph_tagger = NewsMorphTagger(self._emb)
            self._syntax_parser = NewsSyntaxParser(self._emb)
            self._ner_tagger = NewsNERTagger(self._emb)
    
    def detect(
        self,
        text: str,
        enabled_categories: List[str]
    ) -> List[DetectedEntity]:
        """Извлечение PER/ORG/LOC из текста с предфильтрацией."""
        if not text.strip():
            return []
        
        entities: List[DetectedEntity] = []
        
        # 1. ФИО через NamesExtractor (быстро)
        if CategoryEnum.FIO.value in enabled_categories:
            entities.extend(self._extract_persons(text))
        
        # 2. Адреса через AddrExtractor (быстро)
        if CategoryEnum.ADDRESS.value in enabled_categories:
            entities.extend(self._extract_addresses(text))
        
        # 3. Организации через NER-пайплайн (медленно — только если нужно)
        if CategoryEnum.ORG.value in enabled_categories:
            entities.extend(self._extract_organizations_optimized(text))
        
        return entities
    
    def _extract_persons(self, text: str) -> List[DetectedEntity]:
        """Поиск ФИО через NamesExtractor с фильтрацией."""
        entities = []
        
        try:
            matches = list(self.names_extractor(text))
        except Exception as e:
            print(f"[NatashaEngine] Ошибка NamesExtractor: {e}")
            return []
        
        for match in matches:
            start = match.start
            stop = match.stop
            original = text[start:stop]
            
            # Фильтр: ФИО должно содержать хотя бы 2 слова
            words = original.split()
            if len(words) < 2:
                continue
            
            # Все слова должны начинаться с заглавной буквы
            if not all(w[0].isupper() for w in words if w):
                continue
            
            entities.append(DetectedEntity(
                category=CategoryEnum.FIO,
                original_text=original,
                start_pos=start,
                end_pos=stop,
            ))
        
        return entities
    
    def _extract_addresses(self, text: str) -> List[DetectedEntity]:
        """Поиск адресов через AddrExtractor с агрегацией."""
        entities = []
        
        try:
            matches = list(self.addr_extractor(text))
        except Exception as e:
            print(f"[NatashaEngine] Ошибка AddrExtractor: {e}")
            return []
        
        if not matches:
            return []
        
        matches = sorted(matches, key=lambda m: m.start)
        
        # Агрегируем смежные части (увеличен MAX_GAP до 5)
        MAX_GAP = 5
        aggregated: List[tuple] = []
        
        current_start = matches[0].start
        current_stop = matches[0].stop
        
        for m in matches[1:]:
            if m.start - current_stop <= MAX_GAP:
                current_stop = m.stop
            else:
                aggregated.append((current_start, current_stop))
                current_start = m.start
                current_stop = m.stop
        
        aggregated.append((current_start, current_stop))
        
        for start, stop in aggregated:
            original = text[start:stop]
            
            if len(original.strip()) < 5:
                continue
            
            entities.append(DetectedEntity(
                category=CategoryEnum.ADDRESS,
                original_text=original,
                start_pos=start,
                end_pos=stop,
            ))
        
        return entities
    
    def _extract_organizations_optimized(self, text: str) -> List[DetectedEntity]:
        """
        Оптимизированный поиск ORG: разбиваем текст на предложения,
        обрабатываем только те, где есть потенциальные сущности.
        """
        self._init_ner_pipeline()
        entities = []
        
        # Разбиваем на предложения
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        for sentence in sentences:
            # Предфильтрация: есть ли в предложении заглавные буквы?
            if not _HAS_ENTITIES_PATTERN.search(sentence):
                continue
            
            # Ограничиваем длину предложения для NER
            if len(sentence) > 2000:
                sentence = sentence[:2000]
            
            try:
                doc = Doc(sentence)
                doc.segment(self.segmenter)
                doc.tag_morph(self._morph_tagger)
                doc.parse_syntax(self._syntax_parser)
                doc.tag_ner(self._ner_tagger)
                
                for span in doc.spans:
                    if span.type == ORG:
                        start = text.find(span.text)
                        if start == -1:
                            continue
                        
                        end = start + len(span.text)
                        
                        # Пост-обработка: включаем кавычки, если они есть
                        if start > 0 and text[start - 1] in '«"':
                            start -= 1
                        if end < len(text) and text[end] in '»"':
                            end += 1
                        
                        entities.append(DetectedEntity(
                            category=CategoryEnum.ORG,
                            original_text=text[start:end],
                            start_pos=start,
                            end_pos=end,
                        ))
            except Exception as e:
                print(f"[NatashaEngine] Ошибка NER-пайплайна: {e}")
        
        return entities
