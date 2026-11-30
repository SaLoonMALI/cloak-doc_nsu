"""Обработчик PDF-документов через PyMuPDF (fitz)."""
from __future__ import annotations

import re
import shutil
import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple, Union

import fitz  # PyMuPDF

from app import settings
from app.core.dto import DetectedEntity, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.errors import (
    CloakDocError,
    ERR_CORRUPTED_FILE,
    ERR_EMPTY_PDF_TEXT,
    ERR_FILE_TOO_LARGE,
    ERR_UNSUPPORTED_FORMAT,
)
from app.processors.base import IDocumentProcessor


class PdfProcessor(IDocumentProcessor):
    """
    PDF-процессор CloakDoc.

    Архитектурные особенности:
    - Многоуровневое извлечение текста (text → words → dict → rawdict chars)
      для обхода сломанных ToUnicode-карт в PDF из LibreOffice/Word.
    - Автоматический поиск системного TTF-шрифта с кириллицей для вставки
      псевдонимов (встроенные helv/tiro не поддерживают кириллицу).
    - Физическое удаление слоёв через apply_redactions() (NFR-3).
    - Сохранение результата с суффиксом _cloaked.pdf.
    """

    # Системные пути к TTF-шрифтам с поддержкой кириллицы
    _FONT_CANDIDATES = [
        # Linux
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        # macOS
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        # Windows
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/times.ttf",
    ]

    def __init__(self, analyzer: Optional[TextAnalyzer] = None):
        self.analyzer = analyzer or TextAnalyzer()
        self._font_path = self._find_cyrillic_font()

    # =========================================================================
    # Валидация файла
    # =========================================================================

    def _check_file(self, file_path: Path) -> None:
        """Проверка расширения, существования и размера (NFR, ТЗ 1.4)."""
        if file_path.suffix.lower() != ".pdf":
            raise CloakDocError(
                ERR_UNSUPPORTED_FORMAT,
                "Формат не поддерживается. Загрузите текст, PDF, DOCX или скриншот (PNG/JPG).",
            )

        if not file_path.exists():
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                "Файл не найден или недоступен.",
            )

        file_size_mb = file_path.stat().st_size / (1024 * 1024)
        if file_size_mb > settings.MAX_FILE_SIZE_MB:
            raise CloakDocError(
                ERR_FILE_TOO_LARGE,
                f"Файл слишком большой ({file_size_mb:.1f} МБ). "
                f"Максимум {settings.MAX_FILE_SIZE_MB} МБ.",
            )

    def _check_page_limit(self, doc: fitz.Document) -> None:
        """Проверка лимита страниц (ТЗ 1.4)."""
        if len(doc) > settings.MAX_PDF_PAGES:
            raise CloakDocError(
                ERR_FILE_TOO_LARGE,
                f"PDF содержит {len(doc)} страниц. "
                f"Максимум {settings.MAX_PDF_PAGES} страниц.",
            )

    @staticmethod
    def _validate_mode(mode: str) -> None:
        if mode not in {"pseudonym", "redact"}:
            raise ValueError(f"Неизвестный режим обработки PDF: {mode}")

    # =========================================================================
    # Поиск системного шрифта с кириллицей
    # =========================================================================

    def _find_cyrillic_font(self) -> Optional[Path]:
        """Ищет первый доступный TTF-шрифт с поддержкой кириллицы."""
        for candidate in self._FONT_CANDIDATES:
            path = Path(candidate)
            if path.exists():
                return path
        return None

    def _ensure_page_font(self, page: fitz.Page) -> str:
        """
        Регистрирует Unicode-шрифт на странице для вставки псевдонимов.
        Fallback на helv, если системный шрифт не найден (кириллица не будет работать).
        """
        if self._font_path:
            fontname = "CloakDocFont"
            try:
                page.insert_font(fontname=fontname, fontfile=str(self._font_path))
                return fontname
            except Exception:
                pass
        return "helv"

    # =========================================================================
    # Извлечение текста
    # =========================================================================

    @staticmethod
    def _normalize_text(text: str) -> str:
        """
        Нормализация PDF-текста:
        - NFKC-нормализация (разбирает лигатуры)
        - Замена всех Unicode-пробелов на обычный пробел
        - Удаление невидимых управляющих символов
        - Сжатие множественных пробелов
        """
        if not text:
            return ""

        text = unicodedata.normalize("NFKC", text)
        text = re.sub(r"[\u00A0\u2000-\u200B\u202F\u205F\uFEFF\u3000]", " ", text)
        text = re.sub(r"[\u200C-\u200F\u202A-\u202E\u2060-\u206F]", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def _is_corrupted_replacement(text: str) -> bool:
        """
        Определяет, состоит ли текст преимущественно из точек-заменителей (·).
        Это типичный признак сломанной ToUnicode-карты.
        """
        if not text:
            return True

        dot_count = text.count("·") + text.count("•")
        non_space_count = sum(1 for c in text if not c.isspace())

        if non_space_count == 0:
            return True

        # Если более 15% символов — точки, и их минимум 3
        if dot_count >= 3 and dot_count / max(1, non_space_count) > 0.15:
            return True

        # Последовательность из 3+ точек подряд
        if re.search(r"[·•]{3,}", text):
            return True

        return False

    @staticmethod
    def _has_readable_payload(text: str) -> bool:
        """
        Проверяет наличие осмысленного содержимого:
        - хотя бы одно слово из 2+ букв (кириллица или латиница)
        - ИЛИ число из 4+ цифр
        ВАЖНО: не требует минимальной длины — короткие тексты валидны.
        """
        if not text:
            return False
        return bool(re.search(r"[A-Za-zА-Яа-яЁё]{2,}|\d{4}", text))

    def _candidate_is_good(self, text: str) -> bool:
        """Проверяет, что извлечённый текст является валидным."""
        normalized = self._normalize_text(text)
        return (
            bool(normalized)
            and self._has_readable_payload(normalized)
            and not self._is_corrupted_replacement(normalized)
        )

    @staticmethod
    def _text_from_words(page: fitz.Page) -> str:
        """Извлечение по словам (обходит сломанную ToUnicode map)."""
        words = page.get_text("words")
        # words: (x0, y0, x1, y1, word, block_no, line_no, word_no)
        return " ".join(w[4] for w in words if len(w) >= 5 and w[4])

    @staticmethod
    def _text_from_dict(page: fitz.Page) -> str:
        """Извлечение через структурированный словарь."""
        data = page.get_text("dict")
        lines: List[str] = []

        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                line_text = "".join(
                    span.get("text", "")
                    for span in line.get("spans", [])
                )
                if line_text.strip():
                    lines.append(line_text)

        return "\n".join(lines)

    @staticmethod
    def _text_from_rawdict(page: fitz.Page) -> str:
        """
        Посимвольная реконструкция из rawdict.
        Самый низкоуровневый метод — спасает PDF с полностью сломанной ToUnicode.
        """
        data = page.get_text("rawdict")
        lines: List[str] = []

        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                line_chars: List[str] = []
                for span in line.get("spans", []):
                    for char in span.get("chars", []):
                        c = char.get("c", "")
                        # Игнорируем символы-заменители
                        if c and c not in ("·", "•", "\u00B7"):
                            line_chars.append(c)
                line_text = "".join(line_chars)
                if line_text.strip():
                    lines.append(line_text)

        return "\n".join(lines)

    def _extract_text_from_page(self, page: fitz.Page) -> str:
        """
        Многоуровневое извлечение текста.
        Пробует 4 метода и возвращает первый валидный результат.
        """
        extractors = [
            lambda: page.get_text("text"),
            lambda: self._text_from_words(page),
            lambda: self._text_from_dict(page),
            lambda: self._text_from_rawdict(page),
        ]

        for extractor in extractors:
            try:
                raw = extractor()
                normalized = self._normalize_text(raw)
                if self._candidate_is_good(normalized):
                    return normalized
            except Exception:
                continue

        return ""

    # =========================================================================
    # Анализ файла
    # =========================================================================

    def analyze_file(self, file_path: Union[str, Path]) -> List[DetectedEntity]:
        """Извлекает все сущности из PDF для предпросмотра."""
        path = Path(file_path)
        self._check_file(path)

        doc = None
        try:
            doc = fitz.open(path)
            self._check_page_limit(doc)

            all_entities: List[DetectedEntity] = []
            has_readable_text = False

            for page_num, page in enumerate(doc):
                page_text = self._extract_text_from_page(page)
                if not page_text:
                    continue

                has_readable_text = True
                entities = self.analyzer.analyze(page_text)

                for entity in entities:
                    entity.page_num = page_num

                all_entities.extend(entities)

            if not has_readable_text:
                raise CloakDocError(
                    ERR_EMPTY_PDF_TEXT,
                    "PDF не содержит читаемого текстового слоя. "
                    "Возможно, это скан (требуется OCR).",
                )

            return all_entities

        except CloakDocError:
            raise
        except fitz.FileDataError:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                "Не удалось открыть PDF. Файл повреждён или защищён паролем.",
            )
        except Exception as exc:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Ошибка при чтении PDF: {exc}",
            )
        finally:
            if doc is not None:
                doc.close()

    # =========================================================================
    # Применение замен
    # =========================================================================

    def _process_page(
        self,
        page: fitz.Page,
        page_num: int,
        session: SessionMapping,
        mode: str,
    ) -> bool:
        """
        Обрабатывает одну страницу PDF.
        Возвращает True, если были внесены изменения.
        """
        page_text = self._extract_text_from_page(page)
        if not page_text:
            return False

        # Получаем сущности в зависимости от режима
        if mode == "pseudonym":
            _, entities = self.analyzer.pseudonymize(page_text, session)
        else:
            entities = self.analyzer.analyze(page_text)

        # Собираем задания на вставку псевдонимов (после применения redactions)
        insert_jobs: List[Tuple[fitz.Rect, str]] = []
        changed = False

        for entity in entities:
            if not entity.is_active:
                continue

            rects = page.search_for(entity.original_text)
            if not rects:
                continue

            for rect in rects:
                # Немного расширяем рамку для надёжного перекрытия
                rect = fitz.Rect(
                    rect.x0 - 1, rect.y0 - 1,
                    rect.x1 + 1, rect.y1 + 1,
                )

                if mode == "redact":
                    # Чёрная маска (полное удаление)
                    page.add_redact_annot(rect, fill=(0, 0, 0))
                    changed = True

                elif mode == "pseudonym" and entity.pseudonym:
                    # Белая маска (скрываем оригинал, потом вставим псевдоним)
                    page.add_redact_annot(rect, fill=(1, 1, 1))
                    insert_jobs.append((rect, entity.pseudonym))
                    changed = True

        if not changed:
            return False

        # Физически удаляем исходный текст (NFR-3)
        page.apply_redactions()

        # Вставляем псевдонимы после удаления оригиналов
        if mode == "pseudonym" and insert_jobs:
            fontname = self._ensure_page_font(page)

            for rect, pseudonym in insert_jobs:
                # Размер шрифта подстраиваем под высоту рамки
                fontsize = max(6.0, min(11.0, rect.height * 0.75))
                page.insert_text(
                    (rect.x0, rect.y1 - 2),
                    pseudonym,
                    fontname=fontname,
                    fontsize=fontsize,
                    color=(0, 0, 0),
                )

        return True

    def process_file(
        self,
        file_path: Union[str, Path],
        session: SessionMapping,
        mode: str = "pseudonym",
    ) -> Path:
        """Применяет замены и сохраняет файл с суффиксом _cloaked (NFR-3)."""
        self._validate_mode(mode)

        path = Path(file_path)
        self._check_file(path)

        doc = None
        try:
            doc = fitz.open(path)
            self._check_page_limit(doc)

            modified = False
            has_readable_text = False

            for page_num, page in enumerate(doc):
                page_text = self._extract_text_from_page(page)
                if page_text:
                    has_readable_text = True

                if self._process_page(page, page_num, session, mode):
                    modified = True

            if not has_readable_text:
                raise CloakDocError(
                    ERR_EMPTY_PDF_TEXT,
                    "PDF не содержит читаемого текстового слоя. "
                    "Возможно, это скан (требуется OCR).",
                )

            # Сохранение результата
            output_path = path.parent / f"{path.stem}_cloaked{path.suffix}"

            if modified:
                doc.save(output_path, garbage=4, deflate=True)
            else:
                shutil.copy2(path, output_path)

            return output_path

        except CloakDocError:
            raise
        except fitz.FileDataError:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                "Не удалось открыть PDF. Файл повреждён или защищён паролем.",
            )
        except Exception as exc:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Ошибка при обработке PDF: {exc}",
            )
        finally:
            if doc is not None:
                doc.close()
