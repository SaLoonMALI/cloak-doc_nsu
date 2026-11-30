"""Карточка найденной сущности с возможностью деактивации."""
from typing import Callable

import customtkinter as ctk

from app.core.dto import CategoryEnum, DetectedEntity
from app.ui.theme import COLORS, SIZES


# Цвета для разных категорий сущностей
CATEGORY_COLORS = {
    CategoryEnum.FIO: "#3b82f6",        # Синий
    CategoryEnum.EMAIL: "#8b5cf6",      # Фиолетовый
    CategoryEnum.PHONE: "#06b6d4",      # Циан
    CategoryEnum.CARD: "#ef4444",       # Красный
    CategoryEnum.PASSPORT: "#f97316",   # Оранжевый
    CategoryEnum.INN_SNILS: "#eab308",  # Жёлтый
    CategoryEnum.ORG: "#10b981",        # Зелёный
    CategoryEnum.ADDRESS: "#ec4899",    # Розовый
    CategoryEnum.SECRET_KEY: "#6366f1", # Индиго
}


class EntityCard(ctk.CTkFrame):
    """
    Карточка найденной сущности.
    
    Функционал:
    - Отображает категорию, текст и псевдоним (если есть)
    - Переключатель активности (активна/деактивирована)
    - Цветовая индикация категории
    - Callback при изменении состояния
    """
    
    def __init__(
        self,
        master,
        entity: DetectedEntity,
        on_toggle: Callable[[DetectedEntity, bool], None],
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        
        self.entity = entity
        self.on_toggle = on_toggle
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Настраивает UI карточки."""
        # Цвет категории
        category_color = CATEGORY_COLORS.get(self.entity.category, "#6b7280")
        
        self.configure(
            corner_radius=8,
            border_width=2,
            border_color=category_color,
            fg_color=COLORS["bg_dark"],
            height=60,
        )
        
        # Левая часть: цветной индикатор категории
        self.indicator = ctk.CTkFrame(
            self,
            width=4,
            fg_color=category_color,
            corner_radius=2,
        )
        self.indicator.pack(side="left", fill="y", padx=(8, 0), pady=8)
        
        # Центральная часть: информация о сущности
        self.info_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.info_frame.pack(side="left", fill="both", expand=True, padx=12, pady=8)
        
        # Категория
        self.category_label = ctk.CTkLabel(
            self.info_frame,
            text=self.entity.category.value,
            font=("Segoe UI", 11, "bold"),
            text_color=category_color,
            anchor="w",
        )
        self.category_label.pack(fill="x")
        
        # Текст сущности (обрезанный, если длинный)
        original_text = self.entity.original_text
        if len(original_text) > 50:
            original_text = original_text[:47] + "..."
        
        self.text_label = ctk.CTkLabel(
            self.info_frame,
            text=f'"{original_text}"',
            font=("Segoe UI", 12),
            text_color=COLORS["text_light"],
            anchor="w",
        )
        self.text_label.pack(fill="x")
        
        # Псевдоним (если есть)
        if self.entity.pseudonym:
            self.pseudo_label = ctk.CTkLabel(
                self.info_frame,
                text=f"→ {self.entity.pseudonym}",
                font=("Segoe UI", 11),
                text_color=COLORS["text_muted_dark"],
                anchor="w",
            )
            self.pseudo_label.pack(fill="x")
        
        # Правая часть: переключатель активности
        self.toggle_switch = ctk.CTkSwitch(
            self,
            text="",
            width=40,
            command=self._on_toggle_changed,
        )
        self.toggle_switch.pack(side="right", padx=12, pady=8)
        
        # Устанавливаем начальное состояние
        if self.entity.is_active:
            self.toggle_switch.select()
        else:
            self.toggle_switch.deselect()
    
    def _on_toggle_changed(self) -> None:
        """Обработчик изменения состояния переключателя."""
        is_active = self.toggle_switch.get()
        self.entity.is_active = is_active
        
        # Визуальная обратная связь
        if is_active:
            self.configure(fg_color=COLORS["bg_dark"])
            self.text_label.configure(text_color=COLORS["text_light"])
        else:
            self.configure(fg_color=COLORS["bg_dark_secondary"])
            self.text_label.configure(text_color=COLORS["text_muted_dark"])
        
        # Уведомляем callback
        self.on_toggle(self.entity, is_active)
    
    def update_pseudonym(self, pseudonym: str) -> None:
        """Обновляет отображение псевдонима."""
        self.entity.pseudonym = pseudonym
        
        # Создаём или обновляем label псевдонима
        if hasattr(self, "pseudo_label"):
            self.pseudo_label.configure(text=f"→ {pseudonym}")
        else:
            self.pseudo_label = ctk.CTkLabel(
                self.info_frame,
                text=f"→ {pseudonym}",
                font=("Segoe UI", 11),
                text_color=COLORS["text_muted_dark"],
                anchor="w",
            )
            self.pseudo_label.pack(fill="x")
