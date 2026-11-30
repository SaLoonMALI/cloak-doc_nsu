"""Главный экран приложения: выбор файлов и список загрузки."""
from pathlib import Path
from typing import Callable, List, Optional

import customtkinter as ctx
import customtkinter as ctk

from app.ui.theme import COLORS, SIZES
from app.ui.widgets.drag_drop_area import DragDropArea


SUPPORTED_EXTENSIONS = [
    ".docx",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".tiff",
    ".tif",
    ".webp",
]


class HomeScreen(ctk.CTkFrame):
    """
    Главный экран CloakDoc.

    Функции:
    - выбор файлов через DnD или диалог;
    - отображение списка выбранных файлов;
    - удаление отдельных файлов;
    - очистка списка;
    - запуск обработки.

    Важно:
    dnd_available принимается только для совместимости со старым MainWindow,
    но не пробрасывается в CTkFrame и не используется напрямую.
    DragDropArea сам определяет доступность DnD.
    """

    def __init__(
        self,
        master,
        on_files_selected: Callable[[List[Path]], None],
        dnd_available: Optional[bool] = None,  # compatibility only
        **kwargs,
    ):
        super().__init__(master, fg_color=COLORS["bg_dark"], **kwargs)

        self.on_files_selected = on_files_selected
        self._loaded_files: List[Path] = []

        self._setup_ui()
        self._refresh_files_view()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SIZES["padding"],
            pady=(SIZES["padding"], 0),
        )
        self.header_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self.header_frame,
            text="Загрузка документов",
            font=("Segoe UI", 24, "bold"),
            text_color=COLORS["text_light"],
            anchor="w",
        )
        self.title_label.grid(row=0, column=0, sticky="w")

        self.subtitle_label = ctk.CTkLabel(
            self.header_frame,
            text="Выберите DOCX, PDF или изображение для анализа и защиты данных",
            font=("Segoe UI", 13),
            text_color=COLORS["text_muted_dark"],
            anchor="w",
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(4, 0))

        # Content
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SIZES["padding"],
            pady=SIZES["padding"],
        )
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

        # Drop zone
        self.drop_area = DragDropArea(
            self.content_frame,
            on_files_selected=self._handle_files_selected,
            supported_extensions=SUPPORTED_EXTENSIONS,
            height=280,
        )
        self.drop_area.grid(row=0, column=0, sticky="nsew", pady=(0, 16))

        # Files block
        self.files_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
        )
        self.files_frame.grid(row=1, column=0, sticky="ew")
        self.files_frame.grid_columnconfigure(0, weight=1)

        self.files_header_frame = ctk.CTkFrame(
            self.files_frame,
            fg_color="transparent",
        )
        self.files_header_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=14,
            pady=(12, 6),
        )
        self.files_header_frame.grid_columnconfigure(0, weight=1)

        self.files_title = ctk.CTkLabel(
            self.files_header_frame,
            text="Загруженные файлы",
            font=("Segoe UI", 15, "bold"),
            text_color=COLORS["text_light"],
            anchor="w",
        )
        self.files_title.grid(row=0, column=0, sticky="w")

        self.clear_button = ctk.CTkButton(
            self.files_header_frame,
            text="Очистить",
            width=90,
            height=28,
            fg_color=COLORS["danger"],
            hover_color="#dc2626",
            command=self.clear_files,
        )
        self.clear_button.grid(row=0, column=1, sticky="e")

        self.files_list = ctk.CTkScrollableFrame(
            self.files_frame,
            fg_color="transparent",
            height=160,
        )
        self.files_list.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=10,
            pady=(0, 10),
        )
        self.files_list.grid_columnconfigure(0, weight=1)

        self.process_button = ctk.CTkButton(
            self.files_frame,
            text="Обработать файлы",
            font=("Segoe UI", 14, "bold"),
            height=SIZES["button_height"],
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            command=self._on_process_click,
        )
        self.process_button.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=14,
            pady=(0, 14),
        )

    # ------------------------------------------------------------------
    # File handling
    # ------------------------------------------------------------------

    def _handle_files_selected(self, files: List[Path]) -> None:
        """Добавляет выбранные файлы без дублей."""
        existing = {self._path_key(p) for p in self._loaded_files}

        for file_path in files:
            path = Path(file_path)
            key = self._path_key(path)

            if key in existing:
                continue

            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                print(f"[HomeScreen] Неподдерживаемый формат: {path}")
                continue

            self._loaded_files.append(path)
            existing.add(key)

        self._refresh_files_view()

    def _refresh_files_view(self) -> None:
        """Обновляет список файлов и состояние кнопки обработки."""
        for widget in self.files_list.winfo_children():
            widget.destroy()

        has_files = bool(self._loaded_files)

        if has_files:
            self.files_frame.grid()
            self.process_button.configure(state="normal")
        else:
            self.files_frame.grid_remove()
            self.process_button.configure(state="disabled")
            return

        for index, file_path in enumerate(self._loaded_files):
            self._create_file_row(index, file_path)

        self.files_title.configure(
            text=f"Загруженные файлы ({len(self._loaded_files)})"
        )

    def _create_file_row(self, index: int, file_path: Path) -> None:
        row = ctk.CTkFrame(
            self.files_list,
            fg_color=COLORS["bg_dark"],
            corner_radius=8,
            height=44,
        )
        row.grid(row=index, column=0, sticky="ew", padx=4, pady=4)
        row.grid_columnconfigure(1, weight=1)

        icon = self._get_file_icon(file_path)

        icon_label = ctk.CTkLabel(
            row,
            text=icon,
            font=("Segoe UI Emoji", 16),
            width=32,
        )
        icon_label.grid(row=0, column=0, padx=(10, 6), pady=8)

        name_label = ctk.CTkLabel(
            row,
            text=file_path.name,
            font=("Segoe UI", 13),
            text_color=COLORS["text_light"],
            anchor="w",
        )
        name_label.grid(row=0, column=1, sticky="ew", pady=8)

        size_label = ctk.CTkLabel(
            row,
            text=self._format_size(file_path),
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted_dark"],
            width=80,
            anchor="e",
        )
        size_label.grid(row=0, column=2, padx=(8, 8), pady=8)

        remove_button = ctk.CTkButton(
            row,
            text="×",
            width=28,
            height=28,
            fg_color=COLORS["danger"],
            hover_color="#dc2626",
            command=lambda p=file_path: self._remove_file(p),
        )
        remove_button.grid(row=0, column=3, padx=(0, 10), pady=8)

    def _remove_file(self, file_path: Path) -> None:
        key = self._path_key(file_path)
        self._loaded_files = [
            p for p in self._loaded_files
            if self._path_key(p) != key
        ]
        self._refresh_files_view()

    def clear_files(self) -> None:
        """Очищает список выбранных файлов."""
        self._loaded_files.clear()
        self._refresh_files_view()

    def _on_process_click(self) -> None:
        if self._loaded_files:
            self.on_files_selected(list(self._loaded_files))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _path_key(path: Path) -> str:
        try:
            return str(path.resolve()).lower()
        except Exception:
            return str(path).lower()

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

    @staticmethod
    def _format_size(path: Path) -> str:
        try:
            size = path.stat().st_size
        except OSError:
            return "—"

        if size < 1024:
            return f"{size} Б"

        size_kb = size / 1024
        if size_kb < 1024:
            return f"{size_kb:.1f} КБ"

        size_mb = size_kb / 1024
        return f"{size_mb:.1f} МБ"
