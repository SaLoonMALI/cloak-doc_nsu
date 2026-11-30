"""Экран предпросмотра с интерактивным выделением сущностей."""
from pathlib import Path
from typing import List

import customtkinter as ctk

from app.core.dto import DetectedEntity, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.processors.docx_processor import DocxProcessor
from app.processors.pdf_processor import PdfProcessor
from app.processors.ocr_processor import OcrProcessor
from app.ui.theme import COLORS, SIZES
from app.ui.widgets.entity_card import EntityCard
from app.ui.widgets.document_canvas import DocumentCanvas
from app.ui.widgets.text_preview import TextPreview


class PreviewScreen(ctk.CTkFrame):
    """
    Экран предпросмотра с интерактивным выделением сущностей.
    
    Функционал:
    - Загружает файл и анализирует сущности
    - Отображает документ (изображение или текст)
    - Показывает список сущностей с переключателями
    - Позволяет деактивировать сущности кликом
    - Кнопка "Обработать" для запуска обработки
    """
    
    def __init__(
        self,
        master,
        file_path: Path,
        on_process: callable,
        on_back: callable,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        
        self.file_path = file_path
        self.on_process = on_process
        self.on_back = on_back
        
        self.entities: List[DetectedEntity] = []
        self.session = SessionMapping()
        
        self._setup_ui()
        self._load_and_analyze()
    
    def _setup_ui(self) -> None:
        """Настраивает UI экрана."""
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
            text=f"Предпросмотр: {self.file_path.name}",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS["text_light"],
        )
        self.title_label.pack(side="left", padx=20)
        
        # Основной контент (две колонки)
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=SIZES["padding"], pady=SIZES["padding"])
        
        # Левая колонка: предпросмотр документа
        self.preview_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
        )
        self.preview_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.preview_label = ctk.CTkLabel(
            self.preview_frame,
            text="Загрузка документа...",
            font=("Segoe UI", 14),
            text_color=COLORS["text_muted_dark"],
        )
        self.preview_label.pack(expand=True)
        
        # Правая колонка: список сущностей
        self.entities_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLORS["bg_dark_secondary"],
            corner_radius=SIZES["card_radius"],
            width=350,
        )
        self.entities_frame.pack(side="right", fill="y")
        self.entities_frame.pack_propagate(False)
        
        # Заголовок списка сущностей
        self.entities_header = ctk.CTkLabel(
            self.entities_frame,
            text="Найденные сущности",
            font=("Segoe UI", 16, "bold"),
            text_color=COLORS["text_light"],
        )
        self.entities_header.pack(fill="x", padx=15, pady=(15, 10))
        
        # Scrollable frame для карточек сущностей
        self.entities_list = ctk.CTkScrollableFrame(
            self.entities_frame,
            fg_color="transparent",
        )
        self.entities_list.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Кнопка "Обработать"
        self.process_button = ctk.CTkButton(
            self.entities_frame,
            text="Обработать",
            font=("Segoe UI", 14, "bold"),
            height=SIZES["button_height"],
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            command=self._on_process_click,
            state="disabled",
        )
        self.process_button.pack(fill="x", padx=15, pady=15)
    
    def _load_and_analyze(self) -> None:
        """Загружает файл и анализирует сущности."""
        ext = self.file_path.suffix.lower()
        
        try:
            if ext in {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}:
                self._load_image()
            elif ext == ".docx":
                self._load_docx()
            elif ext == ".pdf":
                self._load_pdf()
            else:
                self.preview_label.configure(text=f"Неподдерживаемый формат: {ext}")
                return
            
            # Отображаем сущности
            self._populate_entities_list()
            self.process_button.configure(state="normal")
            
        except Exception as e:
            self.preview_label.configure(text=f"Ошибка загрузки: {e}")
            print(f"[PreviewScreen] Ошибка: {e}")
    
    def _load_image(self) -> None:
        """Загружает изображение и анализирует сущности с retry-логикой."""
        from app.processors.ocr_processor import OcrProcessor
        import time
        
        processor = OcrProcessor()
        
        # Создаём canvas для изображения
        self.document_widget = DocumentCanvas(self.preview_frame)
        self.document_widget.pack(fill="both", expand=True, padx=10, pady=10)
        self.document_widget.on_entity_toggle = self._on_entity_toggle
        
        # 🔧 Retry-логика для загрузки изображения
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Даём layout-менеджеру вычислить размеры
                self.update_idletasks()
                time.sleep(0.1)  # Небольшая пауза для стабильности
                
                # Загружаем изображение
                self.document_widget.load_image(self.file_path)
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"[PreviewScreen] Попытка {attempt + 1} не удалась: {e}. Повтор...")
                    time.sleep(0.5)
                else:
                    self.preview_label.configure(text=f"Ошибка загрузки изображения: {e}")
                    print(f"[PreviewScreen] Ошибка после {max_retries} попыток: {e}")
                    return
        
        # Анализируем сущности
        try:
            self.entities = processor.analyze_file(self.file_path)
            self.document_widget.set_entities(self.entities)
        except Exception as e:
            self.preview_label.configure(text=f"Ошибка анализа: {e}")
            print(f"[PreviewScreen] Ошибка анализа: {e}")
            return
        
        self.preview_label.pack_forget()
    
    def _load_docx(self) -> None:
        """Загружает DOCX и анализирует сущности с retry."""
        from docx import Document
        import time
        
        # Retry-логика
        max_retries = 3
        for attempt in range(max_retries):
            try:
                doc = Document(self.file_path)
                text = "\n".join([p.text for p in doc.paragraphs])
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"[PreviewScreen] Попытка {attempt + 1} не удалась: {e}. Повтор...")
                    time.sleep(0.5)
                else:
                    self.preview_label.configure(text=f"Ошибка загрузки DOCX: {e}")
                    return
        
        # Создаём текстовый предпросмотр
        self.document_widget = TextPreview(self.preview_frame)
        self.document_widget.pack(fill="both", expand=True, padx=10, pady=10)
        self.document_widget.on_entity_toggle = self._on_entity_toggle
        
        self.document_widget.set_text(text)
        
        # Анализируем сущности
        from app.core.orchestrator import TextAnalyzer
        analyzer = TextAnalyzer()
        self.entities = analyzer.analyze(text)
        self.document_widget.set_entities(self.entities)
        
        self.preview_label.pack_forget()
    
    def _load_pdf(self) -> None:
        """Загружает PDF и анализирует сущности с retry."""
        import fitz
        import time
        
        # Retry-логика
        max_retries = 3
        for attempt in range(max_retries):
            try:
                doc = fitz.open(self.file_path)
                text = ""
                for page in doc:
                    text += page.get_text()
                doc.close()
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"[PreviewScreen] Попытка {attempt + 1} не удалась: {e}. Повтор...")
                    time.sleep(0.5)
                else:
                    self.preview_label.configure(text=f"Ошибка загрузки PDF: {e}")
                    return
        
        # Создаём текстовый предпросмотр
        self.document_widget = TextPreview(self.preview_frame)
        self.document_widget.pack(fill="both", expand=True, padx=10, pady=10)
        self.document_widget.on_entity_toggle = self._on_entity_toggle
        
        self.document_widget.set_text(text)
        
        # Анализируем сущности
        from app.core.orchestrator import TextAnalyzer
        analyzer = TextAnalyzer()
        self.entities = analyzer.analyze(text)
        self.document_widget.set_entities(self.entities)
        
        self.preview_label.pack_forget()
    
    def _populate_entities_list(self) -> None:
        """Заполняет список карточек сущностей."""
        # Очищаем список
        for widget in self.entities_list.winfo_children():
            widget.destroy()
        
        if not self.entities:
            no_entities_label = ctk.CTkLabel(
                self.entities_list,
                text="Сущности не найдены",
                font=("Segoe UI", 12),
                text_color=COLORS["text_muted_dark"],
            )
            no_entities_label.pack(pady=20)
            return
        
        # Создаём карточки для каждой сущности
        for entity in self.entities:
            card = EntityCard(
                self.entities_list,
                entity=entity,
                on_toggle=self._on_entity_toggle,
            )
            card.pack(fill="x", pady=5)
    
    def _on_entity_toggle(self, entity: DetectedEntity, is_active: bool) -> None:
        """Обработчик переключения активности сущности."""
        # Обновляем отображение в предпросмотре
        if hasattr(self, "document_widget"):
            self.document_widget.update_entity(entity)
    
    def _on_process_click(self) -> None:
        """Обработчик клика по кнопке 'Обработать'."""
        # Генерируем псевдонимы для активных сущностей
        from app.pseudonymizer.generator import PseudonymGenerator
        generator = PseudonymGenerator()
        generator.generate(self.entities, self.session)
        
        # Вызываем callback для обработки файла
        self.on_process(self.file_path, self.entities, self.session)
