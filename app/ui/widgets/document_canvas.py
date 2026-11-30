"""Canvas для отображения изображений с выделенными сущностями."""
from pathlib import Path
from typing import List, Optional

import customtkinter as ctk
import numpy as np
from PIL import Image, ImageTk

from app.core.dto import CategoryEnum, DetectedEntity
from app.ui.widgets.entity_card import CATEGORY_COLORS


class DocumentCanvas(ctk.CTkCanvas):
    """
    Canvas для отображения изображений с выделенными сущностями.
    
    Функционал:
    - Отображает изображение с масштабированием
    - Рисует bbox'ы вокруг сущностей
    - Подсвечивает сущность при наведении
    - Кликабельные bbox'ы для деактивации
    """
    
    def __init__(self, master, **kwargs):
        super().__init__(master, highlightthickness=0, **kwargs)
        
        self._image: Optional[Image.Image] = None
        self._photo_image: Optional[ImageTk.PhotoImage] = None
        self._entities: List[DetectedEntity] = []
        self._bbox_items: dict[int, str] = {}  # item_id -> entity_id
        self._scale_factor: float = 1.0
        
        # Привязываем события
        self.bind("<Configure>", self._on_resize)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Button-1>", self._on_click)
        
        self._hovered_entity_id: Optional[int] = None
    
    def load_image(self, image_path: Path) -> None:
        """Загружает изображение из файла с проверкой целостности."""
        try:
            # Проверяем, что файл существует и доступен
            if not image_path.exists():
                raise FileNotFoundError(f"Файл не найден: {image_path}")
            
            # Проверяем размер файла
            file_size = image_path.stat().st_size
            if file_size == 0:
                raise ValueError(f"Файл пустой: {image_path}")
            
            # Загружаем изображение
            self._image = Image.open(image_path)
            
            # Проверяем, что изображение валидно
            self._image.verify()
            
            # Re-open после verify (verify закрывает файл)
            self._image = Image.open(image_path)
            
            self._redraw()
        except Exception as e:
            print(f"[DocumentCanvas] Ошибка загрузки изображения: {e}")
            raise
            
    def set_entities(self, entities: List[DetectedEntity]) -> None:
        """Устанавливает список сущностей для отображения."""
        self._entities = entities
        self._redraw()
    
    def update_entity(self, entity: DetectedEntity) -> None:
        """Обновляет отображение конкретной сущности."""
        self._redraw()
    
    def _on_resize(self, event) -> None:
        """Обработчик изменения размера canvas."""
        self._redraw()
    
    def _redraw(self) -> None:
        """Перерисовывает canvas."""
        self.delete("all")
        
        if self._image is None:
            return
        
        canvas_width = self.winfo_width()
        canvas_height = self.winfo_height()
        
        # 🔧 ЗАЩИТА: если canvas ещё не получил размеры — выходим
        if canvas_width <= 1 or canvas_height <= 1:
            return
        
        img_width, img_height = self._image.size
        if img_width <= 0 or img_height <= 0:
            return
        
        scale_x = canvas_width / img_width
        scale_y = canvas_height / img_height
        self._scale_factor = min(scale_x, scale_y)
        
        new_width = int(img_width * self._scale_factor)
        new_height = int(img_height * self._scale_factor)
        
        # 🔧 Дополнительная защита
        if new_width <= 0 or new_height <= 0:
            return
        
        resized_image = self._image.resize((new_width, new_height), Image.LANCZOS)
        
        self._photo_image = ImageTk.PhotoImage(resized_image)
        
        x_offset = (canvas_width - new_width) // 2
        y_offset = (canvas_height - new_height) // 2
        
        self.create_image(x_offset, y_offset, image=self._photo_image, anchor="nw")
        
        # Рисуем bbox'ы для сущностей
        for entity in self._entities:
            if entity.bbox is None:
                continue
            
            x1, y1, x2, y2 = entity.bbox
            
            sx1 = int(x1 * self._scale_factor) + x_offset
            sy1 = int(y1 * self._scale_factor) + y_offset
            sx2 = int(x2 * self._scale_factor) + x_offset
            sy2 = int(y2 * self._scale_factor) + y_offset
            
            color = CATEGORY_COLORS.get(entity.category, "#6b7280")
            
            if entity.is_active:
                width = 3
                dash = ()
            else:
                width = 2
                dash = (4, 4)
            
            item_id = self.create_rectangle(
                sx1, sy1, sx2, sy2,
                outline=color,
                width=width,
                dash=dash,
            )
            
            self._bbox_items[item_id] = id(entity)
            
            label_text = entity.category.value
            self.create_text(
                sx1 + 5, sy1 - 10,
                text=label_text,
                fill=color,
                font=("Segoe UI", 10, "bold"),
                anchor="nw",
            )
    
    def _on_motion(self, event) -> None:
        """Обработчик движения мыши."""
        # Находим bbox под курсором
        items = self.find_overlapping(event.x, event.y, event.x, event.y)
        
        hovered_entity_id = None
        for item in items:
            if item in self._bbox_items:
                hovered_entity_id = self._bbox_items[item]
                break
        
        # Обновляем подсветку
        if hovered_entity_id != self._hovered_entity_id:
            # Убираем подсветку с предыдущего
            if self._hovered_entity_id is not None:
                for item_id, entity_id in self._bbox_items.items():
                    if entity_id == self._hovered_entity_id:
                        self.itemconfig(item_id, width=3 if self._get_entity_by_id(entity_id).is_active else 2)
            
            # Добавляем подсветку к новому
            if hovered_entity_id is not None:
                for item_id, entity_id in self._bbox_items.items():
                    if entity_id == hovered_entity_id:
                        self.itemconfig(item_id, width=5)
            
            self._hovered_entity_id = hovered_entity_id
    
    def _on_click(self, event) -> None:
        """Обработчик клика."""
        items = self.find_overlapping(event.x, event.y, event.x, event.y)
        
        for item in items:
            if item in self._bbox_items:
                entity_id = self._bbox_items[item]
                entity = self._get_entity_by_id(entity_id)
                if entity:
                    # Переключаем активность
                    entity.is_active = not entity.is_active
                    self._redraw()
                    # Уведомляем внешний мир (через callback, если он есть)
                    if hasattr(self, "on_entity_toggle"):
                        self.on_entity_toggle(entity, entity.is_active)
                break
    
    def _get_entity_by_id(self, entity_id: int) -> Optional[DetectedEntity]:
        """Находит сущность по её id."""
        for entity in self._entities:
            if id(entity) == entity_id:
                return entity
        return None
