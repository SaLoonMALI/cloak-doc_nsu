"""Экран загрузки приложения (splash screen)."""
import customtkinter as ctk

from app.ui.theme import COLORS, SIZES


class SplashScreen(ctk.CTkFrame):
    """
    Экран загрузки с прогресс-баром.
    Показывается при инициализации тяжёлых компонентов (EasyOCR, Natasha).
    """
    
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], **kwargs)
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Настраивает UI экрана загрузки."""
        # Центральная часть
        self.center_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.center_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        # Логотип / название
        self.logo_label = ctk.CTkLabel(
            self.center_frame,
            text="🛡️",
            font=("Segoe UI Emoji", 64),
        )
        self.logo_label.pack(pady=(0, 10))
        
        self.title_label = ctk.CTkLabel(
            self.center_frame,
            text="CloakDoc",
            font=("Segoe UI", 32, "bold"),
            text_color=COLORS["text_light"],
        )
        self.title_label.pack(pady=(0, 5))
        
        self.subtitle_label = ctk.CTkLabel(
            self.center_frame,
            text="Защита персональных данных",
            font=("Segoe UI", 14),
            text_color=COLORS["text_muted_dark"],
        )
        self.subtitle_label.pack(pady=(0, 30))
        
        # Прогресс-бар
        self.progress_bar = ctk.CTkProgressBar(
            self.center_frame,
            width=300,
            height=8,
            corner_radius=4,
            progress_color=COLORS["primary"],
            fg_color=COLORS["bg_dark_secondary"],
        )
        self.progress_bar.pack(pady=(0, 15))
        self.progress_bar.set(0)
        
        # Статус
        self.status_label = ctk.CTkLabel(
            self.center_frame,
            text="Инициализация...",
            font=("Segoe UI", 12),
            text_color=COLORS["text_muted_dark"],
        )
        self.status_label.pack()
    
    def set_progress(self, value: float, status_text: str = "") -> None:
        """
        Обновляет прогресс и статус.
        
        Args:
            value: от 0.0 до 1.0
            status_text: текст статуса (опционально)
        """
        self.progress_bar.set(value)
        if status_text:
            self.status_label.configure(text=status_text)
        self.update_idletasks()
