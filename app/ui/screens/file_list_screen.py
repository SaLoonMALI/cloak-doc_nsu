"""Экран выбора файла из списка загруженных."""
from pathlib import Path
from typing import Callable, List

import customtkinter as ctk

from app.ui.theme import COLORS, SIZES


class FileListScreen(ctk.CTkFrame):
    """
    Экран со списком файлов для выбора одного для обработки.
    
    Функционал:
    - Отображает список выбранных файлов
    - Клик по файлу → переход к preview
    - Кнопка "Назад" → возврат на home
    """
    
    def __init__(
        self,
        master,
        files: List[Path],
        on_file_selected: Callable[[Path], None],
        on_back: Callable[[], None],
        **kwargs,
    ):
        super().__init__(master, fg_color=COLORS["bg_dark"], **kwargs)
        
        self.files = files
        self.on_file_selected = on_file_selected
        self.on_back = on_back
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Настраивает UI экрана."""
        # Заголовок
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
            text=f"Выбрано файлов: {len(self.files)}",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS["text_light"],
        )
        self.title_label.pack(side="left", padx=20)
        
        self.subtitle_label = ctk.CTkLabel(
            self.header_frame,
            text="Выберите файл для обработки",
            font=("Segoe UI", 13),
            text_color=COLORS["text_muted_dark"],
        )
        self.subtitle_label.pack(side="left", padx=10)
        
        # Список файлов
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=SIZES["padding"], pady=SIZES["padding"])
        
        self.files_scroll = ctk.CTkScrollableFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
        )
        self.files_scroll.pack(fill="both", expand=True)
        
        # Создаём карточки для каждого файла
        for index, file_path in enumerate(self.files):
            self._create_file_card(index, file_path)
    
    def _create_file_card(self, index: int, file_path: Path) -> None:
        """Создаёт кликабельную карточку файла."""
        card = ctk.CTkFrame(
            self.files_scroll,
            fg_color=COLORS["bg_dark"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border_dark"],
            height=70,
        )
        card.pack(fill="x", padx=10, pady=6)
        
        # Делаем карточку кликабельной
        card.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
        card.bind("<Enter>", lambda e, c=card: c.configure(border_color=COLORS["primary"]))
        card.bind("<Leave>", lambda e, c=card: c.configure(border_color=COLORS["border_dark"]))
        
        # Иконка
        icon = self._get_file_icon(file_path)
        icon_label = ctk.CTkLabel(
            card,
            text=icon,
            font=("Segoe UI Emoji", 28),
            width=50,
        )
        icon_label.pack(side="left", padx=(15, 10), pady=10)
        icon_label.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
        
        # Информация о файле
        info_frame = ctk.CTkFrame(card, fg_color="transparent")
        info_frame.pack(side="left", fill="both", expand=True, pady=10)
        info_frame.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
        
        name_label = ctk.CTkLabel(
            info_frame,
            text=file_path.name,
            font=("Segoe UI", 14, "bold"),
            text_color=COLORS["text_light"],
            anchor="w",
        )
        name_label.pack(fill="x")
        name_label.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
        
        # Путь и размер
        size_mb = file_path.stat().st_size / (1024 * 1024)
        meta_text = f"{file_path.parent} • {size_mb:.2f} МБ • {file_path.suffix.upper()}"
        meta_label = ctk.CTkLabel(
            info_frame,
            text=meta_text,
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted_dark"],
            anchor="w",
        )
        meta_label.pack(fill="x")
        meta_label.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
        
        # Стрелка справа
        arrow_label = ctk.CTkLabel(
            card,
            text="→",
            font=("Segoe UI", 20),
            text_color=COLORS["primary"],
            width=30,
        )
        arrow_label.pack(side="right", padx=15)
        arrow_label.bind("<Button-1>", lambda e, p=file_path: self.on_file_selected(p))
    
    @staticmethod
    def _get_file_icon(path: Path) -> str:
        ext = path.suffix.lower()
        if ext == ".docx":
            return "📄"
        if ext == ".pdf":
            return "📕"
        if ext in {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}:
            return "🖼️"
        return "📎"
