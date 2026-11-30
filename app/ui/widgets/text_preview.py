"""Текстовый предпросмотр для DOCX и PDF."""
from typing import List

import customtkinter as ctk

from app.core.dto import DetectedEntity
from app.ui.widgets.entity_card import CATEGORY_COLORS


class TextPreview(ctk.CTkTextbox):
    """
    Текстовый предпросмотр для DOCX и PDF.
    
    Функционал:
    - Отображает текст документа
    - Подсвечивает сущности цветом категории
    - Кликабельные выделения для деактивации
    """
    
    def __init__(self, master, **kwargs):
        super().__init__(master, wrap="word", **kwargs)
        
        self._entities: List[DetectedEntity] = []
        self._text_content: str = ""
        
        # Настраиваем виджет
        self.configure(state="disabled", font=("Consolas", 12))
        
        # Привязываем клик
        self.bind("<Button-1>", self._on_click)
    
    def set_text(self, text: str) -> None:
        """Устанавливает текст документа."""
        self._text_content = text
        self._redraw()
    
    def set_entities(self, entities: List[DetectedEntity]) -> None:
        """Устанавливает список сущностей для подсветки."""
        self._entities = entities
        self._redraw()
    
    def update_entity(self, entity: DetectedEntity) -> None:
        """Обновляет отображение конкретной сущности."""
        self._redraw()
    
    def _redraw(self) -> None:
        """Перерисовывает текст с подсветкой."""
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.insert("1.0", self._text_content)
        
        # Подсвечиваем сущности
        for entity in self._entities:
            if entity.start_pos is None or entity.end_pos is None:
                continue
            
            # Конвертируем позиции символов в индексы Tkinter
            start_idx = self._char_to_index(entity.start_pos)
            end_idx = self._char_to_index(entity.end_pos)
            
            # Цвет категории
            color = CATEGORY_COLORS.get(entity.category, "#6b7280")
            
            # Создаём тег для этой сущности
            tag_name = f"entity_{id(entity)}"
            
            if entity.is_active:
                # Активная сущность: цветной фон
                self.tag_add(tag_name, start_idx, end_idx)
                self.tag_config(tag_name, background=color, foreground="white")
            else:
                # Неактивная сущность: подчёркивание
                self.tag_add(tag_name, start_idx, end_idx)
                self.tag_config(tag_name, underline=True, foreground=color)
            
            # Сохраняем связь тег -> сущность
            self.tag_bind(tag_name, "<Button-1>", lambda e, ent=entity: self._on_entity_click(ent))
        
        self.configure(state="disabled")
    
    def _char_to_index(self, char_pos: int) -> str:
        """Конвертирует позицию символа в индекс Tkinter (строка.символ)."""
        # Считаем строки и символы
        text_before = self._text_content[:char_pos]
        line_num = text_before.count("\n") + 1
        last_newline = text_before.rfind("\n")
        char_num = char_pos - last_newline - 1 if last_newline >= 0 else char_pos
        
        return f"{line_num}.{char_num}"
    
    def _on_click(self, event) -> None:
        """Обработчик клика по тексту."""
        # Получаем индекс символа под курсором
        index = self.index(f"@{event.x},{event.y}")
        
        # Находим сущность, которая покрывает эту позицию
        for entity in self._entities:
            if entity.start_pos is None or entity.end_pos is None:
                continue
            
            start_idx = self._char_to_index(entity.start_pos)
            end_idx = self._char_to_index(entity.end_pos)
            
            if self.compare(start_idx, "<=", index) and self.compare(index, "<", end_idx):
                # Переключаем активность
                entity.is_active = not entity.is_active
                self._redraw()
                # Уведомляем внешний мир
                if hasattr(self, "on_entity_toggle"):
                    self.on_entity_toggle(entity, entity.is_active)
                break
    
    def _on_entity_click(self, entity: DetectedEntity) -> None:
        """Обработчик клика по сущности."""
        entity.is_active = not entity.is_active
        self._redraw()
        if hasattr(self, "on_entity_toggle"):
            self.on_entity_toggle(entity, entity.is_active)
