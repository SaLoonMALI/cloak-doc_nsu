"""Экран декодера ответов ИИ: восстановление псевдонимов в оригиналы."""
from pathlib import Path
from typing import Optional

import customtkinter as ctk

from app.core.dto import SessionMapping
from app.pseudonymizer.decoder import ReverseDecoder
from app.ui.theme import COLORS, SIZES


class DecoderScreen(ctk.CTkFrame):
    """
    Экран декодера ответов ИИ.
    
    Функционал:
    - Поле ввода для вставки ответа LLM (с псевдонимами)
    - Кнопка "Восстановить оригиналы"
    - Отображение результата (восстановленный текст)
    - Кнопка копирования результата
    - Кнопка "Назад" для возврата к предпросмотру
    """
    
    def __init__(
        self,
        master,
        session: SessionMapping,
        on_back: callable,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        
        self.session = session
        self.on_back = on_back
        self.decoder = ReverseDecoder()
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Настраивает UI экрана декодера."""
        # Заголовок с кнопкой "Назад"
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=SIZES["padding"], pady=(SIZES["padding"], 0))
        
        self.back_button = ctk.CTkButton(
            self.header_frame,
            text="← Назад",
            width=100,
            command=self.on_back,
        )
        self.back_button.pack(side="left")
        
        self.title_label = ctk.CTkLabel(
            self.header_frame,
            text="Декодер ответов ИИ",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS["text_light"],
        )
        self.title_label.pack(side="left", padx=20)
        
        # Основной контент (две колонки)
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=SIZES["padding"], pady=SIZES["padding"])
        
        # Левая колонка: ввод ответа LLM
        self.input_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
        )
        self.input_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.input_header = ctk.CTkLabel(
            self.input_frame,
            text="Вставьте ответ LLM (с псевдонимами)",
            font=("Segoe UI", 14, "bold"),
            text_color=COLORS["text_light"],
        )
        self.input_header.pack(fill="x", padx=15, pady=(15, 10))
        
        self.input_textbox = ctk.CTkTextbox(
            self.input_frame,
            wrap="word",
            font=("Consolas", 12),
        )
        self.input_textbox.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Кнопка "Восстановить"
        self.decode_button = ctk.CTkButton(
            self.input_frame,
            text="Восстановить оригиналы",
            font=("Segoe UI", 14, "bold"),
            height=SIZES["button_height"],
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            command=self._on_decode_click,
        )
        self.decode_button.pack(fill="x", padx=15, pady=(0, 15))
        
        # Правая колонка: результат
        self.output_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
        )
        self.output_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))
        
        self.output_header = ctk.CTkLabel(
            self.output_frame,
            text="Результат (с восстановленными оригиналами)",
            font=("Segoe UI", 14, "bold"),
            text_color=COLORS["text_light"],
        )
        self.output_header.pack(fill="x", padx=15, pady=(15, 10))
        
        self.output_textbox = ctk.CTkTextbox(
            self.output_frame,
            wrap="word",
            font=("Consolas", 12),
            state="disabled",
        )
        self.output_textbox.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Кнопка копирования
        self.copy_button = ctk.CTkButton(
            self.output_frame,
            text="📋 Копировать результат",
            font=("Segoe UI", 13),
            height=36,
            fg_color=COLORS["success"],
            hover_color="#059669",
            command=self._on_copy_click,
            state="disabled",
        )
        self.copy_button.pack(fill="x", padx=15, pady=(0, 15))
        
        # Статистика
        self.stats_label = ctk.CTkLabel(
            self.output_frame,
            text="",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted_dark"],
        )
        self.stats_label.pack(fill="x", padx=15, pady=(0, 10))
    
    def _on_decode_click(self) -> None:
        """Обработчик клика по кнопке 'Восстановить'."""
        # Получаем текст из поля ввода
        input_text = self.input_textbox.get("1.0", "end").strip()
        
        if not input_text:
            self._show_error("Поле ввода пустое. Вставьте ответ LLM.")
            return
        
        if not self.session.reverse_map:
            self._show_error("Нет маппинга псевдонимов. Сначала обработайте документ.")
            return
        
        try:
            # Восстанавливаем оригиналы
            restored_text, replacements_count = self.decoder.restore_verbose(
                input_text, self.session
            )
            
            # Отображаем результат
            self.output_textbox.configure(state="normal")
            self.output_textbox.delete("1.0", "end")
            self.output_textbox.insert("1.0", restored_text)
            self.output_textbox.configure(state="disabled")
            
            # Активируем кнопку копирования
            self.copy_button.configure(state="normal")
            
            # Показываем статистику
            self.stats_label.configure(
                text=f"✓ Восстановлено замен: {replacements_count}"
            )
            
        except Exception as e:
            self._show_error(f"Ошибка при восстановлении: {e}")
    
    def _on_copy_click(self) -> None:
        """Обработчик клика по кнопке 'Копировать'."""
        result_text = self.output_textbox.get("1.0", "end").strip()
        
        if result_text:
            # Копируем в буфер обмена
            self.clipboard_clear()
            self.clipboard_append(result_text)
            
            # Визуальная обратная связь
            original_text = self.copy_button.cget("text")
            self.copy_button.configure(text="✓ Скопировано!", fg_color=COLORS["success"])
            self.after(2000, lambda: self.copy_button.configure(
                text=original_text,
                fg_color=COLORS["success"]
            ))
    
    def _show_error(self, message: str) -> None:
        """Показывает сообщение об ошибке."""
        self.output_textbox.configure(state="normal")
        self.output_textbox.delete("1.0", "end")
        self.output_textbox.insert("1.0", f"❌ {message}")
        self.output_textbox.configure(state="disabled")
        
        self.copy_button.configure(state="disabled")
        self.stats_label.configure(text="")
