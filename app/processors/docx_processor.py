"""Обработчик документов Microsoft Word (.docx) через python-docx."""
import shutil
from pathlib import Path
from typing import List, Union

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from app import settings
from app.core.dto import DetectedEntity, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.errors import CloakDocError, ERR_FILE_TOO_LARGE, ERR_UNSUPPORTED_FORMAT, ERR_CORRUPTED_FILE
from app.processors.base import IDocumentProcessor
from app.core.usage_tracker import UsageTracker


class DocxProcessor(IDocumentProcessor):
    """
    Процессор .docx файлов.
    
    Архитектурное примечание (MVP):
    python-docx разбивает текст на Run'ы непредсказуемо. Для гарантированного 
    сохранения форматирования без сложной XML-манипуляции, при наличии замен 
    мы очищаем все Run'ы абзаца и создаем один новый Run с замененным текстом, 
    копируя стиль первого оригинального Run.
    """
    
    def __init__(self, analyzer: TextAnalyzer = None):
        self.analyzer = analyzer or TextAnalyzer()
        self.usage_tracker = UsageTracker()  # <-- НОВОЕ

    def _check_file(self, file_path: Path) -> None:
        """Проверка ограничений файла (NFR, ТЗ 1.4)."""
        if file_path.suffix.lower() != ".docx":
            raise CloakDocError(
                ERR_UNSUPPORTED_FORMAT,
                "Формат не поддерживается. Загрузите текст, PDF, DOCX или скриншот (PNG/JPG)."
            )
        
        file_size_mb = file_path.stat().st_size / (1024 * 1024)
        if file_size_mb > settings.MAX_FILE_SIZE_MB:
            raise CloakDocError(
                ERR_FILE_TOO_LARGE,
                f"Файл слишком большой ({file_size_mb:.1f} МБ). Максимум {settings.MAX_FILE_SIZE_MB} МБ."
            )

    def analyze_file(self, file_path: Union[str, Path]) -> List[DetectedEntity]:
        """Извлекает все сущности из документа для предпросмотра."""
        path = Path(file_path)
        self._check_file(path)
        
        all_entities = []
        try:
            doc = Document(path)
            page_num = 0  # В .docx нет строгих страниц, используем 0
            
            # Обработка параграфов
            for para in doc.paragraphs:
                if para.text.strip():
                    entities = self.analyzer.analyze(para.text)
                    for e in entities:
                        e.page_num = page_num
                    all_entities.extend(entities)
            
            # Обработка таблиц
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            if para.text.strip():
                                entities = self.analyzer.analyze(para.text)
                                for e in entities:
                                    e.page_num = page_num
                                all_entities.extend(entities)
                                
        except PackageNotFoundError:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                "Не удалось открыть файл. Убедитесь, что документ не повреждён и не защищён паролем."
            )
        except Exception as e:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Ошибка при чтении документа: {str(e)}"
            )
            
        return all_entities

    def _process_paragraph(self, para, session: SessionMapping, mode: str) -> bool:
        """
        Обрабатывает отдельный параграф. Возвращает True, если были изменения.
        """
        text = para.text
        if not text.strip():
            return False
        
        if mode == "pseudonym":
            new_text, _ = self.analyzer.pseudonymize(text, session)
        else:
            new_text, _ = self.analyzer.redact(text)
            
        if new_text != text:
            # Сохраняем стиль первого Run (или создаем дефолтный)
            base_style = para.runs[0].style if para.runs else None
            
            # Очищаем все существующие Run'ы
            for run in para.runs:
                run.text = ""
                
            # Добавляем один новый Run с обработанным текстом
            new_run = para.add_run(new_text)
            if base_style:
                new_run.style = base_style
            return True
            
        return False

    def process_file(
        self,
        file_path: Union[str, Path],
        session: SessionMapping,
        mode: str = "pseudonym"
    ) -> Path:
        """Применяет замены и сохраняет файл с суффиксом _cloaked (NFR-3)."""
        path = Path(file_path)
        self._check_file(path)
        self.usage_tracker.check_limit()
        
        try:
            doc = Document(path)
            modified = False
            
            # 1. Обработка основных параграфов
            for para in doc.paragraphs:
                if self._process_paragraph(para, session, mode):
                    modified = True
                    
            # 2. Обработка таблиц
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            if self._process_paragraph(para, session, mode):
                                modified = True
                                
            self.usage_tracker.increment_usage()
            # 3. Сохранение результата
            if modified:
                output_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
                doc.save(output_path)
                return output_path
            else:
                # Если изменений нет, возвращаем копию оригинала с суффиксом
                output_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
                shutil.copy2(path, output_path)
                return output_path
                
        except PackageNotFoundError:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                "Не удалось открыть файл. Убедитесь, что документ не повреждён и не защищён паролем."
            )
        except Exception as e:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Ошибка при обработке документа: {str(e)}"
            )
