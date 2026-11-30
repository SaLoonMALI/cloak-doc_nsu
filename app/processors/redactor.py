"""Применение масок и псевдонимов к изображениям."""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.utils.font_utils import find_cyrillic_font


class ImageRedactor:
    """
    Применяет маски и псевдонимы к изображениям.

    Архитектурные особенности:
    - Использует Pillow для точной работы со шрифтами (кириллица).
    - OpenCV используется только для простых операций (рисование прямоугольников).
    - УЛУЧШЕНО: Правильное центрирование текста, автоуменьшение шрифта.
    """

    def __init__(self):
        self._font_path = find_cyrillic_font()
        if self._font_path:
            print(f"[ImageRedactor] Используем шрифт: {self._font_path}")
        else:
            print("[ImageRedactor] ⚠ Шрифт не найден, будет использован fallback")

    def _load_font(self, fontsize: int) -> ImageFont.FreeTypeFont:
        """Загружает шрифт с проверкой поддержки кириллицы."""
        try:
            if self._font_path:
                font = ImageFont.truetype(str(self._font_path), fontsize)
                # Проверяем, что шрифт поддерживает кириллицу
                test_bbox = font.getbbox("А")
                if test_bbox[2] - test_bbox[0] > 0:  # Ширина > 0
                    return font
                else:
                    print(f"[ImageRedactor] ⚠ Шрифт {self._font_path} не поддерживает кириллицу")
        except Exception as e:
            print(f"[ImageRedactor] ⚠ Ошибка загрузки шрифта: {e}")
        
        # Fallback — ищем любой шрифт с кириллицей
        fallback_path = find_cyrillic_font()
        if fallback_path:
            try:
                return ImageFont.truetype(str(fallback_path), fontsize)
            except Exception:
                pass
        
        # Последний fallback
        return ImageFont.load_default()

    def apply_redaction(
        self,
        image: np.ndarray,
        bbox: Tuple[int, int, int, int],
        color: Tuple[int, int, int] = (15, 15, 15),
    ) -> np.ndarray:
        """
        Применяет чёрную (или заданного цвета) маску к области bbox.
        """
        x1, y1, x2, y2 = bbox
        result = image.copy()
        cv2.rectangle(result, (x1, y1), (x2, y2), color, thickness=cv2.FILLED)
        return result

    def apply_pseudonym(
        self,
        image: np.ndarray,
        bbox: Tuple[int, int, int, int],
        text: str,
    ) -> np.ndarray:
        """
        Применяет псевдоним к области bbox.

        УЛУЧШЕНИЯ:
        - Правильное центрирование (если текст не помещается — уменьшаем шрифт)
        - Точное измерение ширины через font.getlength()
        - Padding по краям для красоты
        """
        x1, y1, x2, y2 = bbox
        height = y2 - y1
        width = x2 - x1

        if height <= 0 or width <= 0:
            return image

        # Конвертируем в PIL
        pil_img = Image.fromarray(image)
        draw = ImageDraw.Draw(pil_img)

        # Заливаем область белым
        draw.rectangle([x1, y1, x2, y2], fill=(255, 255, 255))

        # Padding внутри области (чтобы текст не прилипал к краям)
        padding = max(2, int(height * 0.1))
        available_width = width - 2 * padding
        available_height = height - 2 * padding

        if available_width <= 0 or available_height <= 0:
            return np.array(pil_img)

        # Подбираем размер шрифта так, чтобы текст ПОМЕСТИЛСЯ
        # Начинаем с 80% от высоты, затем уменьшаем, если не помещается
        fontsize = max(10, int(available_height * 0.9))
        font = self._load_font(fontsize)

        # Уменьшаем шрифт, пока текст не поместится по ширине
        min_fontsize = 8
        while fontsize > min_fontsize:
            try:
                text_width = font.getlength(text)
            except AttributeError:
                # Fallback для старых Pillow
                text_bbox = font.getbbox(text)
                text_width = text_bbox[2] - text_bbox[0]

            if text_width <= available_width:
                break

            fontsize -= 1
            font = self._load_font(fontsize)

        # Вычисляем точные размеры текста
        try:
            text_width = font.getlength(text)
        except AttributeError:
            text_bbox = font.getbbox(text)
            text_width = text_bbox[2] - text_bbox[0]

        text_bbox = font.getbbox(text)
        text_height = text_bbox[3] - text_bbox[1]

        # ЦЕНТРИРОВАНИЕ по обеим осям
        text_x = x1 + padding + (available_width - text_width) / 2
        text_y = y1 + padding + (available_height - text_height) / 2

        # Убедимся, что текст не выходит за пределы bbox
        text_x = max(x1, min(text_x, x2 - text_width))
        text_y = max(y1, min(text_y, y2 - text_height))

        # Рисуем текст
        draw.text((int(text_x), int(text_y)), text, fill=(0, 0, 0), font=font)

        return np.array(pil_img)
