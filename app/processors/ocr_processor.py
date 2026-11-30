"""OCR-процессор для скриншотов и сканов (EasyOCR + OpenCV)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple, Union

import cv2
import easyocr
import numpy as np
from PIL import Image

from app import settings
from app.core.dto import CategoryEnum, DetectedEntity, SessionMapping
from app.core.orchestrator import TextAnalyzer
from app.errors import (
    CloakDocError,
    ERR_CORRUPTED_FILE,
    ERR_EMPTY_PDF_TEXT,
    ERR_FILE_TOO_LARGE,
    ERR_UNSUPPORTED_FORMAT,
)
from app.processors.base import IImageProcessor
from app.processors.redactor import ImageRedactor


# Поддерживаемые форматы изображений
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}


class OcrProcessor(IImageProcessor):
    """
    OCR-процессор CloakDoc.

    Архитектурные особенности:
    - EasyOCR Reader инициализируется один раз (тяжёлый объект, ~2 сек cold start).
    - Автоматический даунскейлинг до OCR_MAX_DIMENSION (NFR-2: < 5 сек на FullHD).
    - Координаты после OCR масштабируются обратно к оригинальному размеру.
    - УМНАЯ склейка OCR-блоков: сохраняет email, URL и другие составные сущности.
    - Предобработка: grayscale + CLAHE (мягкое улучшение контраста).
    """

    def __init__(
        self,
        analyzer: Optional[TextAnalyzer] = None,
        ocr_reader: Optional[easyocr.Reader] = None,
    ):
        self.analyzer = analyzer or TextAnalyzer()
        # EasyOCR Reader — тяжёлый объект, создаём один раз на приложение
        if ocr_reader is not None:
            self._reader = ocr_reader
        else:
            self._reader = easyocr.Reader(
                settings.OCR_LANGUAGES,
                gpu=False,
                verbose=False,
                quantize=False,  # Отключаем квантование (оно ломает torch)
            )
        self._redactor = ImageRedactor()

    # =========================================================================
    # Валидация
    # =========================================================================

    def _check_file(self, file_path: Path) -> None:
        """Проверка расширения, существования и размера."""
        if file_path.suffix.lower() not in IMAGE_EXTENSIONS:
            raise CloakDocError(
                ERR_UNSUPPORTED_FORMAT,
                f"Формат '{file_path.suffix}' не поддерживается. "
                f"Загрузите PNG, JPG, BMP, TIFF или WebP.",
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

    # =========================================================================
    # Загрузка и даунскейлинг
    # =========================================================================

    def _load_and_downscale(
        self, file_path: Path
    ) -> Tuple[np.ndarray, np.ndarray, float]:
        """
        Загружает изображение и уменьшает его, если нужно.

        Возвращает:
          - original_image: исходное изображение (RGB, numpy array)
          - processed_image: изображение для OCR (возможно уменьшенное)
          - scale_factor: коэффициент масштабирования (1.0 если не менялось)
        """
        # Читаем через PIL (надёжнее работает с разными форматами)
        try:
            pil_img = Image.open(file_path).convert("RGB")
        except Exception as exc:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Не удалось открыть изображение: {exc}",
            )

        original_image = np.array(pil_img)
        width, height = pil_img.size
        max_dim = settings.OCR_MAX_DIMENSION

        # Даунскейлинг, если изображение больше лимита
        if width > max_dim or height > max_dim:
            scale = min(max_dim / width, max_dim / height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            pil_img = pil_img.resize((new_width, new_height), Image.LANCZOS)
            processed_image = np.array(pil_img)
            scale_factor = scale
        else:
            processed_image = original_image
            scale_factor = 1.0

        return original_image, processed_image, scale_factor

    # =========================================================================
    # Предобработка изображения
    # =========================================================================

    @staticmethod
    def _preprocess_for_ocr(image: np.ndarray) -> np.ndarray:
        """
        ЛЁГКАЯ предобработка изображения для улучшения качества OCR.
        УБРАЛИ агрессивную бинаризацию — она портит email и мелкие символы.
        """
        # Только конвертация в grayscale (без бинаризации)
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        
        # Увеличение контраста (мягкое) через CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Возвращаем в RGB для совместимости с EasyOCR
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)

    # =========================================================================
    # OCR
    # =========================================================================

    def _run_ocr(
        self, image: np.ndarray
    ) -> List[Tuple[List[List[float]], str, float]]:
        """
        Запускает EasyOCR на изображении.
        Пробует сначала с предобработкой, потом без неё.
        """
        # Предобработка (мягкая)
        preprocessed = self._preprocess_for_ocr(image)

        # Запуск OCR
        try:
            results = self._reader.readtext(preprocessed)
        except Exception as exc:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Ошибка при распознавании текста: {exc}",
            )

        # Если результатов мало — пробуем без предобработки
        if len(results) < 3:
            try:
                results_alt = self._reader.readtext(image)
                if len(results_alt) > len(results):
                    results = results_alt
            except Exception:
                pass

        return results

    @staticmethod
    def _polygon_to_bbox(
        polygon: List[List[float]], scale_factor: float
    ) -> Tuple[int, int, int, int]:
        """
        Конвертирует полигон EasyOCR (4 точки) в bbox (x1, y1, x2, y2)
        с учётом масштабирования обратно к оригинальному размеру.
        """
        # Извлекаем все X и Y координаты
        xs = [point[0] for point in polygon]
        ys = [point[1] for point in polygon]

        # Находим границы
        x1 = min(xs) / scale_factor
        y1 = min(ys) / scale_factor
        x2 = max(xs) / scale_factor
        y2 = max(ys) / scale_factor

        return int(x1), int(y1), int(x2), int(y2)

    # =========================================================================
    # УМНАЯ сборка текста
    # =========================================================================

    def _build_text_from_blocks(
        self,
        ocr_results: List[Tuple[List[List[float]], str, float]],
        scale_factor: float,
    ) -> Tuple[str, List[Tuple[int, int, int, int, int, int]]]:
        """
        УМНАЯ сборка текста из OCR-блоков с защитой для Email/URL.
        """
        if not ocr_results:
            return "", []

        blocks = []
        for polygon, text, confidence in ocr_results:
            if not text.strip():
                continue
            bbox = self._polygon_to_bbox(polygon, scale_factor)
            blocks.append({
                "text": text,
                "bbox": bbox,
                "x1": bbox[0],
                "y1": bbox[1],
                "x2": bbox[2],
                "y2": bbox[3],
            })

        # Сортируем: сверху вниз, затем слева направо
        blocks.sort(key=lambda b: (b["y1"], b["x1"]))

        text_parts: List[str] = []
        block_positions: List[Tuple[int, int, int, int, int, int]] = []

        GLUE_THRESHOLD = 8   # Чуть увеличили порог для надёжности
        LINE_THRESHOLD = 8   

        current_pos = 0
        prev_block = None

        for block in blocks:
            separator = ""
            if prev_block is not None:
                y_diff = block["y1"] - prev_block["y2"]
                x_gap = block["x1"] - prev_block["x2"]
                
                # 🛡️ ЗАЩИТА EMAIL/URL: принудительная склейка без пробела
                if prev_block["text"].endswith("@") or block["text"].startswith("."):
                    separator = ""
                elif y_diff > LINE_THRESHOLD:
                    # Новая строка
                    separator = " "
                elif x_gap <= 0 or x_gap > GLUE_THRESHOLD:
                    # Разные слова или перенос строки внутри абзаца
                    separator = " "
                else:
                    # Блоки очень близко (части одного слова)
                    separator = ""

            if separator:
                text_parts.append(separator)
                current_pos += len(separator)

            start = current_pos
            end = current_pos + len(block["text"])
            text_parts.append(block["text"])
            block_positions.append((start, end, *block["bbox"]))
            current_pos = end

            prev_block = block

        full_text = "".join(text_parts)
        return full_text, block_positions

    @staticmethod
    def _postprocess_ocr_text(text: str) -> str:
        """
        Исправляет типичные ошибки EasyOCR.
        
        Известная проблема: EasyOCR часто заменяет точку в домене на пробел 
        (например, 'test@example com' вместо 'test@example.com').
        Это правило исправляет такие случаи, не затрагивая обычный текст.
        """
        # Ищем паттерн: @ [символы домена] пробел [2-4 буквы конца слова]
        # Пример: '@example com' -> '@example.com'
        text = re.sub(r'(@[A-Za-z0-9.\-]+)\s+([A-Za-z]{2,4})\b', r'\1.\2', text)
        
        # Дополнительная защита: если email разбит на 'test @ example . com'
        # (пробелы вокруг @ или .), убираем их
        text = re.sub(r'\s*@\s*', '@', text)
        text = re.sub(r'\s*\.\s*', '.', text)
        
        return text
    
    # =========================================================================
    # Анализ файла
    # =========================================================================

    def analyze_file(self, file_path: Union[str, Path]) -> List[DetectedEntity]:
        path = Path(file_path)
        self._check_file(path)

        # 1. Загрузка и даунскейлинг
        original_image, processed_image, scale_factor = self._load_and_downscale(path)

        # 2. OCR
        ocr_results = self._run_ocr(processed_image)
        if not ocr_results:
            raise CloakDocError(
                ERR_EMPTY_PDF_TEXT,
                "Изображение не содержит распознаваемого текста.",
            )

        # 3. УМНАЯ сборка текста
        full_text, block_positions = self._build_text_from_blocks(
            ocr_results, scale_factor
        )

        if not full_text.strip():
            raise CloakDocError(
                ERR_EMPTY_PDF_TEXT,
                "Изображение не содержит распознаваемого текста.",
            )

        # 4. ✨ НОВОЕ: Постобработка текста (исправление ошибок OCR)
        full_text = self._postprocess_ocr_text(full_text)

        # 5. Анализ через TextAnalyzer
        entities = self.analyzer.analyze(full_text)

        # 6. Привязка сущностей к bbox'ам
        for entity in entities:
            if entity.start_pos is None or entity.end_pos is None:
                continue

            for start, end, x1, y1, x2, y2 in block_positions:
                if not (entity.end_pos <= start or end <= entity.start_pos):
                    if entity.bbox is None:
                        entity.bbox = (x1, y1, x2, y2)
                    else:
                        ex1, ey1, ex2, ey2 = entity.bbox
                        entity.bbox = (
                            min(ex1, x1),
                            min(ey1, y1),
                            max(ex2, x2),
                            max(ey2, y2),
                        )

        return entities

    # =========================================================================
    # Применение замен
    # =========================================================================

    def process_file(
        self,
        file_path: Union[str, Path],
        session: SessionMapping,
        mode: str = "pseudonym",
    ) -> Path:
        """
        Применяет маски/псевдонимы к изображению и сохраняет результат.
        """
        if mode not in {"pseudonym", "redact"}:
            raise ValueError(f"Неизвестный режим: {mode}")

        path = Path(file_path)
        self._check_file(path)

        # 1. Загружаем оригинал (без даунскейлинга — работаем с полным размером)
        try:
            pil_img = Image.open(path).convert("RGB")
        except Exception as exc:
            raise CloakDocError(
                ERR_CORRUPTED_FILE,
                f"Не удалось открыть изображение: {exc}",
            )

        original_image = np.array(pil_img)

        # 2. Получаем сущности (с bbox'ами в координатах оригинала)
        entities = self.analyze_file(path)

        if mode == "pseudonym":
            # Генерируем псевдонимы
            self.analyzer._generator.generate(entities, session)

        # 3. Применяем маски
        result_image = original_image.copy()
        for entity in entities:
            if not entity.is_active or entity.bbox is None:
                continue

            if mode == "redact":
                result_image = self._redactor.apply_redaction(
                    result_image, entity.bbox
                )
            elif mode == "pseudonym" and entity.pseudonym:
                result_image = self._redactor.apply_pseudonym(
                    result_image,
                    entity.bbox,
                    entity.pseudonym,
                )

        # 4. Сохраняем результат
        output_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
        result_pil = Image.fromarray(result_image)
        result_pil.save(output_path)

        return output_path
