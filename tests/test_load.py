"""Нагрузочные тесты для проверки стабильности и лимитов (ТЗ NFR)."""
import tempfile
import time
from pathlib import Path

import pytest
from docx import Document
from PIL import Image, ImageDraw, ImageFont

from app.core.dto import SessionMapping
from app.core.usage_tracker import UsageTracker
from app.errors import CloakDocError, ERR_DAILY_LIMIT_EXCEEDED
from app.processors.docx_processor import DocxProcessor
from app.processors.ocr_processor import OcrProcessor
from app.storage.local_db import LocalDB


@pytest.fixture
def temp_db():
    """Временная БД для изоляции тестов."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield LocalDB(db_path=Path(tmpdir) / "load_test.db")


@pytest.fixture
def tracker(temp_db):
    return UsageTracker(db=temp_db)


def create_test_docx(path: Path) -> None:
    doc = Document()
    doc.add_paragraph("Тестовый документ для нагрузки: Иванов Иван Иванович, email: test@load.com")
    doc.save(path)


def create_test_image(path: Path) -> None:
    img = Image.new("RGB", (800, 400), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 30), "Нагрузочный тест: Иванов Иван Иванович", fill="black")
    draw.text((30, 70), "Email: test@load.com", fill="black")
    img.save(path)


def test_load_sequential_processing(temp_db, tracker, monkeypatch):
    """
    Тест последовательной обработки нескольких файлов.
    Проверяет, что приложение не падает и корректно считает лимиты.
    """
    # Устанавливаем лимит в 5 документов
    monkeypatch.setattr("app.settings.FREE_DAILY_LIMIT", 5)
    
    docx_processor = DocxProcessor()
    docx_processor.usage_tracker = tracker
    
    ocr_processor = OcrProcessor()
    ocr_processor.usage_tracker = tracker
    
    session = SessionMapping()
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # Создаем 6 файлов (5 должны пройти, 6-й должен быть заблокирован)
        files = []
        for i in range(3):
            docx_path = tmp_path / f"test_{i}.docx"
            create_test_docx(docx_path)
            files.append(("docx", docx_path))
            
            img_path = tmp_path / f"test_{i}.png"
            create_test_image(img_path)
            files.append(("img", img_path))
        
        start_time = time.perf_counter()
        
        # Обрабатываем первые 5 файлов
        for i in range(5):
            ftype, fpath = files[i]
            if ftype == "docx":
                docx_processor.process_file(fpath, session, mode="pseudonym")
            else:
                ocr_processor.process_file(fpath, session, mode="pseudonym")
            
            # Проверяем, что счётчик растёт
            assert tracker.get_remaining() == 5 - (i + 1)
        
        # 6-й файл должен вызвать ошибку лимита
        ftype, fpath = files[5]
        with pytest.raises(CloakDocError) as exc_info:
            if ftype == "docx":
                docx_processor.process_file(fpath, session, mode="pseudonym")
            else:
                ocr_processor.process_file(fpath, session, mode="pseudonym")
        
        assert exc_info.value.code == ERR_DAILY_LIMIT_EXCEEDED
        
        elapsed = time.perf_counter() - start_time
        print(f"\n[LOAD TEST] Обработано 5 файлов за {elapsed:.2f} сек. Лимит сработал корректно.")


def test_load_pro_unlimited(temp_db, tracker, monkeypatch):
    """Проверяет, что Pro-пользователь может обработать > 5 файлов."""
    monkeypatch.setattr("app.settings.FREE_DAILY_LIMIT", 5)
    tracker.set_pro_status(True)
    
    docx_processor = DocxProcessor()
    docx_processor.usage_tracker = tracker
    session = SessionMapping()
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # Создаем и обрабатываем 10 файлов
        for i in range(10):
            docx_path = tmp_path / f"pro_test_{i}.docx"
            create_test_docx(docx_path)
            
            # Не должно быть исключений
            docx_processor.process_file(docx_path, session, mode="pseudonym")
            
        assert tracker.get_remaining() == float("inf")
        print("\n[LOAD TEST] Pro-режим: 10 файлов обработаны без ограничений.")
