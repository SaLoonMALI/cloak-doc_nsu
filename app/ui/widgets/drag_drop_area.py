"""Виджет зоны drag-and-drop для загрузки файлов."""
import re
from pathlib import Path
from typing import Callable, List, Optional

import customtkinter as ctk

from app.ui.theme import COLORS, SIZES


class DragDropArea(ctk.CTkFrame):
    """
    Зона drag-and-drop для загрузки файлов.
    
    Поддерживает tkdnd 2.9.x (drop_target) и 2.10+ (droptarget).
    Если tkdnd недоступен — работает режим "клик для выбора".
    """
    
    def __init__(
        self,
        master,
        on_files_selected: Callable[[List[Path]], None],
        supported_extensions: Optional[List[str]] = None,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        
        self.on_files_selected = on_files_selected
        self.supported_extensions = supported_extensions or [
            ".docx", ".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"
        ]
        
        self._is_hovering = False
        self._dnd_available = False
        self._dnd_command = None  # Сохраняем имя команды для использования
        
        self._setup_ui()
        self._setup_dnd()
    
    def _setup_ui(self) -> None:
        self.configure(
            corner_radius=SIZES["card_radius"],
            border_width=2,
            border_color=COLORS["border_dark"],
            fg_color=COLORS["drop_zone_bg"],
        )
        
        self.center_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.center_frame.pack(expand=True, fill="both", padx=40, pady=40)
        
        self.icon_label = ctk.CTkLabel(
            self.center_frame,
            text="📁",
            font=("Segoe UI Emoji", 48),
            text_color=COLORS["primary"],
        )
        self.icon_label.pack(pady=(0, 10))
        
        self.title_label = ctk.CTkLabel(
            self.center_frame,
            text="Перетащите файлы сюда",
            font=("Segoe UI", 18, "bold"),
            text_color=COLORS["text_light"],
        )
        self.title_label.pack(pady=(0, 5))
        
        self.hint_label = ctk.CTkLabel(
            self.center_frame,
            text="или нажмите для выбора",
            font=("Segoe UI", 12),
            text_color=COLORS["text_muted_dark"],
        )
        self.hint_label.pack(pady=(0, 15))
        
        formats_text = ", ".join(self.supported_extensions)
        self.formats_label = ctk.CTkLabel(
            self.center_frame,
            text=f"Форматы: {formats_text}",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted_dark"],
        )
        self.formats_label.pack()
        
        # Привязываем клик
        self.bind("<Button-1>", self._on_click)
        for widget in self.center_frame.winfo_children():
            widget.bind("<Button-1>", self._on_click)
    
    def _setup_dnd(self) -> None:
        """
        Регистрирует виджет как drop target через прямые Tcl-команды.
        Поддерживает обе версии tkdnd API.
        """
        try:
            # Проверяем, что tkdnd загружен
            version = self.tk.call("package", "require", "tkdnd")
            print(f"[DragDropArea] tkdnd версия: {version}")
            
            # Пробуем новую версию API (2.10+)
            try:
                self.tk.call("tkdnd::droptarget", "register", self._w, "DND_Files Files")
                self._dnd_command = "tkdnd::droptarget"
                print("[DragDropArea] ✓ Используется API: tkdnd::droptarget (2.10+)")
            except Exception:
                # Fallback на старую версию API (2.9.x)
                self.tk.call("tkdnd::drop_target", "register", self._w, "DND_Files Files")
                self._dnd_command = "tkdnd::drop_target"
                print("[DragDropArea] ✓ Используется API: tkdnd::drop_target (2.9.x)")
            
            # Создаём Tcl-команды, которые будут вызывать Python-методы
            drop_cmd = self.register(self._on_drop_tcl)
            enter_cmd = self.register(self._on_drag_enter_tcl)
            leave_cmd = self.register(self._on_drag_leave_tcl)
            
            # Привязываем события через Tcl-скрипты
            self.tk.call("bind", self._w, "<<Drop>>", f"{drop_cmd} %D")
            self.tk.call("bind", self._w, "<<DragEnter>>", enter_cmd)
            self.tk.call("bind", self._w, "<<DragLeave>>", leave_cmd)
            
            self._dnd_available = True
            print("[DragDropArea] ✓ Drag-and-drop активирован")
            
        except Exception as e:
            print(f"[DragDropArea] ⚠ DnD недоступен: {e}")
            self._dnd_available = False
            self.title_label.configure(text="Нажмите для выбора файлов")
            self.hint_label.configure(text="(Drag-and-drop недоступен в этой системе)")
    
    def _on_click(self, event) -> None:
        from tkinter import filedialog
        
        filetypes = [
            ("Все поддерживаемые", " ".join(f"*{ext}" for ext in self.supported_extensions)),
            ("Документы", "*.docx *.pdf"),
            ("Изображения", "*.png *.jpg *.jpeg *.bmp *.tiff *.webp"),
            ("Все файлы", "*.*"),
        ]
        
        files = filedialog.askopenfilenames(title="Выберите файлы", filetypes=filetypes)
        if files:
            self._validate_and_notify([Path(f) for f in files])
    
    def _on_drop_tcl(self, data: str) -> None:
        """Обработчик drop-события из Tcl."""
        self._set_hover_state(False)
        if data:
            paths = self._parse_dnd_data(data)
            if paths:
                self._validate_and_notify(paths)
    
    def _on_drag_enter_tcl(self) -> None:
        """Обработчик drag-enter из Tcl."""
        self._set_hover_state(True)
    
    def _on_drag_leave_tcl(self) -> None:
        """Обработчик drag-leave из Tcl."""
        self._set_hover_state(False)
    
    def _parse_dnd_data(self, raw_data: str) -> List[Path]:
        """Парсит строку от tkdnd в список путей."""
        paths = []
        pattern = r'\{([^}]+)\}|(\S+)'
        for brace_path, simple_path in re.findall(pattern, raw_data):
            path_str = brace_path if brace_path else simple_path
            if path_str:
                path = Path(path_str)
                if path.exists():
                    paths.append(path)
        return paths
    
    def _set_hover_state(self, is_hovering: bool) -> None:
        self._is_hovering = is_hovering
        if is_hovering:
            self.configure(
                border_color=COLORS["drop_zone_border"],
                fg_color=COLORS["drop_zone_hover"],
            )
            if self._dnd_available:
                self.title_label.configure(text="Отпустите файлы здесь")
        else:
            self.configure(
                border_color=COLORS["border_dark"],
                fg_color=COLORS["drop_zone_bg"],
            )
            self.title_label.configure(
                text="Перетащите файлы сюда" if self._dnd_available else "Нажмите для выбора файлов"
            )
    
    def _validate_and_notify(self, paths: List[Path]) -> None:
        valid_paths = [p for p in paths if p.suffix.lower() in self.supported_extensions]
        if valid_paths:
            self.on_files_selected(valid_paths)
