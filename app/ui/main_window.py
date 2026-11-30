"""Главное окно приложения с навигацией между экранами."""
import os
import platform
from pathlib import Path
from typing import List

import customtkinter as ctk

from app.core.dto import DetectedEntity, SessionMapping
from app.ui.theme import COLORS, SIZES
from app.ui.screens.splash_screen import SplashScreen
from app.ui.screens.home_screen import HomeScreen


class MainWindow(ctk.CTk):
    """Главное окно приложения CloakDoc."""
    
    def __init__(self):
        super().__init__()
        
        self.title("CloakDoc — Защита персональных данных")
        self.geometry(f"{SIZES['window_min_width']}x{SIZES['window_min_height']}")
        self.minsize(SIZES['window_min_width'], SIZES['window_min_height'])
        
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # Загрузка tkdnd
        self._init_dnd()
        
        self._screens = {}
        self._current_screen = None
        
        self._setup_ui()
        self._show_splash()
    
    def _init_dnd(self) -> bool:
        """Трёхуровневая стратегия загрузки tkdnd."""
        # === Стратегия 1: Системный tkdnd ===
        try:
            version = self.tk.call("package", "require", "tkdnd")
            print(f"[MainWindow] ✓ Стратегия 1: Системный tkdnd {version} загружен")
            return True
        except Exception as e:
            print(f"[MainWindow] Стратегия 1 не сработала: {e}")
        
        # === Стратегия 2: tkinterdnd2 из pip ===
        try:
            import tkinterdnd2
            package_dir = os.path.dirname(tkinterdnd2.__file__)
            tkdnd_base_dir = os.path.join(package_dir, "tkdnd")
            
            if os.path.exists(tkdnd_base_dir):
                machine = platform.machine().lower()
                if machine in ("x86_64", "amd64"):
                    arch = "x64"
                elif machine in ("aarch64", "arm64"):
                    arch = "arm64"
                else:
                    arch = "x64"
                
                tcl_version = self.tk.call("info", "tclversion")
                tcl_major = tcl_version.split(".")[0]
                
                if tcl_major == "9":
                    subdir = f"linux-{arch}-tcl9"
                else:
                    subdir = f"linux-{arch}"
                
                tkdnd_native_dir = os.path.join(tkdnd_base_dir, subdir)
                
                if os.path.exists(tkdnd_native_dir):
                    self.tk.eval(f"global auto_path; lappend auto_path {{{tkdnd_native_dir}}}")
                    version = self.tk.call("package", "require", "tkdnd")
                    print(f"[MainWindow] ✓ Стратегия 2: tkdnd {version} из {subdir} загружен")
                    return True
        except Exception as e:
            print(f"[MainWindow] Стратегия 2 не сработала: {e}")
        
        # === Стратегия 3: Graceful degradation ===
        print("[MainWindow] ℹ Drag-and-drop недоступен. Используйте клик для выбора файлов.")
        return False
    
    def _setup_ui(self) -> None:
        self.screen_container = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.screen_container.pack(fill="both", expand=True)
    
    def _update_splash(self, progress: float, status: str) -> None:
        if "splash" in self._screens:
            self._screens["splash"].set_progress(progress, status)
    
    def _switch_screen(self, screen_name: str, screen_widget) -> None:
        """
        Универсальный метод переключения экранов.
        
        1. Скрывает текущий экран (если есть)
        2. Показывает новый экран
        3. Обновляет _current_screen
        """
        # Скрываем текущий экран
        if self._current_screen and self._current_screen in self._screens:
            current = self._screens[self._current_screen]
            current.pack_forget()
        
        # Показываем новый экран
        screen_widget.pack(fill="both", expand=True)
        self._screens[screen_name] = screen_widget
        self._current_screen = screen_name
    
    def _show_home(self) -> None:
        """Переключается на главный экран."""
        # Уничтожаем splash, если он есть
        if "splash" in self._screens:
            self._screens["splash"].destroy()
            del self._screens["splash"]
        
        # Уничтожаем preview, если он есть (чтобы освободить память)
        if "preview" in self._screens:
            self._screens["preview"].destroy()
            del self._screens["preview"]
        
        # Создаём новый HomeScreen
        home = HomeScreen(
            self.screen_container,
            on_files_selected=self._on_files_selected,
        )
        
        # Переключаемся на home
        self._switch_screen("home", home)
    
    def _show_preview(self, file_path: Path) -> None:
        """Переключается на экран предпросмотра."""
        from app.ui.screens.preview_screen import PreviewScreen
        
        # Скрываем текущий экран (home)
        if self._current_screen and self._current_screen in self._screens:
            self._screens[self._current_screen].pack_forget()
        
        # Создаём экран предпросмотра
        preview = PreviewScreen(
            self.screen_container,
            file_path=file_path,
            on_process=self._on_process_file,
            on_back=self._show_home,
        )
        
        # Переключаемся на preview
        self._switch_screen("preview", preview)
    
    def _on_process_file(
        self,
        file_path: Path,
        entities: List[DetectedEntity],
        session: SessionMapping,
    ) -> None:
        """Обработчик обработки файла."""
        print(f"\n[MainWindow] Обработка файла: {file_path.name}")
        print(f"  Активных сущностей: {sum(1 for e in entities if e.is_active)}")
        
        # Выбираем процессор в зависимости от расширения
        ext = file_path.suffix.lower()
        
        try:
            if ext in {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}:
                from app.processors.ocr_processor import OcrProcessor
                processor = OcrProcessor()
            elif ext == ".docx":
                from app.processors.docx_processor import DocxProcessor
                processor = DocxProcessor()
            elif ext == ".pdf":
                from app.processors.pdf_processor import PdfProcessor
                processor = PdfProcessor()
            else:
                print(f"  ❌ Неподдерживаемый формат: {ext}")
                return
            
            # Обрабатываем файл
            output_path = processor.process_file(file_path, session, mode="pseudonym")
            print(f"  ✓ Результат сохранён: {output_path}")
            
            # Переходим к экрану декодера
            self._show_decoder(session)
            
        except Exception as e:
            print(f"  ❌ Ошибка обработки: {e}")
            # TODO: Показать диалог ошибки в UI
    
    def _show_decoder(self, session: SessionMapping) -> None:
        """Переключается на экран декодера."""
        from app.ui.screens.decoder_screen import DecoderScreen
        
        # Скрываем текущий экран
        if self._current_screen and self._current_screen in self._screens:
            self._screens[self._current_screen].pack_forget()
        
        # Уничтожаем preview, если он есть
        if "preview" in self._screens:
            self._screens["preview"].destroy()
            del self._screens["preview"]
        
        # Создаём экран декодера
        decoder = DecoderScreen(
            self.screen_container,
            session=session,
            on_back=self._show_home,
        )
        
        # Переключаемся на decoder
        self._switch_screen("decoder", decoder)

    def _show_splash(self) -> None:
        splash = SplashScreen(self.screen_container)
        splash.pack(fill="both", expand=True)
        self._screens["splash"] = splash
        self._current_screen = "splash"
        
        # 🔧 Pre-warm тяжёлых компонентов
        self.after(100, lambda: self._prewarm_components(splash))
    
    def _prewarm_components(self, splash: SplashScreen) -> None:
        """
        Инициализирует тяжёлые компоненты в фоне, чтобы при первом использовании
        они уже были готовы.
        """
        try:
            # 1. Pre-load шрифтов
            splash.set_progress(0.2, "Загрузка шрифтов...")
            from app.utils.font_utils import find_cyrillic_font
            font_path = find_cyrillic_font()
            if font_path:
                print(f"[MainWindow] ✓ Шрифт pre-loaded: {font_path}")
            else:
                print("[MainWindow] ⚠ Шрифт не найден")
        except Exception as e:
            print(f"[MainWindow] Ошибка pre-load шрифтов: {e}")
        
        try:
            # 2. Pre-warm EasyOCR (самая тяжёлая операция)
            splash.set_progress(0.4, "Инициализация EasyOCR...")
            from app.processors.ocr_processor import OcrProcessor
            # Создаём экземпляр, но не используем — это инициализирует EasyOCR Reader
            _ = OcrProcessor()
            print("[MainWindow] ✓ EasyOCR pre-warmed")
        except Exception as e:
            print(f"[MainWindow] Ошибка pre-warm EasyOCR: {e}")
        
        try:
            # 3. Pre-warm Natasha
            splash.set_progress(0.7, "Загрузка Natasha NER...")
            from app.core.orchestrator import TextAnalyzer
            _ = TextAnalyzer()
            print("[MainWindow] ✓ Natasha pre-warmed")
        except Exception as e:
            print(f"[MainWindow] Ошибка pre-warm Natasha: {e}")
        
        splash.set_progress(1.0, "Готово!")
        self.after(1000, self._show_home)

    def _on_files_selected(self, files: List[Path]) -> None:
        """Обработчик выбора файлов."""
        if len(files) == 0:
            return
        
        if len(files) == 1:
            # Один файл — сразу к preview
            self._show_preview(files[0])
        else:
            # Несколько файлов — показываем экран выбора
            self._show_file_list(files)
    
    def _show_file_list(self, files: List[Path]) -> None:
        """Переключается на экран списка файлов."""
        from app.ui.screens.file_list_screen import FileListScreen
        
        # Скрываем текущий экран
        if self._current_screen and self._current_screen in self._screens:
            self._screens[self._current_screen].pack_forget()
        
        # Уничтожаем предыдущий file_list, если есть
        if "file_list" in self._screens:
            self._screens["file_list"].destroy()
            del self._screens["file_list"]
        
        # Создаём экран списка файлов
        file_list = FileListScreen(
            self.screen_container,
            files=files,
            on_file_selected=self._on_single_file_selected,
            on_back=self._show_home,
        )
        
        # Переключаемся
        self._switch_screen("file_list", file_list)
    
    def _on_single_file_selected(self, file_path: Path) -> None:
        """Обработчик выбора одного файла из списка."""
        self._show_preview(file_path)
