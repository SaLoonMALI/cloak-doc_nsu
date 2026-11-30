"""Тесты для LocalDB и UsageTracker (Шаг 2.4)."""
import tempfile
from pathlib import Path

import pytest

from app import settings
from app.core.usage_tracker import UsageTracker
from app.errors import CloakDocError, ERR_DAILY_LIMIT_EXCEEDED
from app.storage.local_db import LocalDB


@pytest.fixture
def temp_db():
    """Создаёт временную БД для тестов."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield LocalDB(db_path=db_path)


@pytest.fixture
def tracker(temp_db):
    """Создаёт UsageTracker с временной БД."""
    return UsageTracker(db=temp_db)


# =========================================================================
# Тесты LocalDB
# =========================================================================

def test_local_db_creates_file(temp_db):
    """Проверяет, что БД создаётся автоматически."""
    assert temp_db.db_path.exists()


def test_local_db_initial_usage_is_zero(temp_db):
    """Проверяет, что начальный счётчик = 0."""
    count, is_pro = temp_db.get_today_usage()
    assert count == 0
    assert is_pro is False


def test_local_db_increment_usage(temp_db):
    """Проверяет инкремент счётчика."""
    temp_db.increment_usage()
    count, _ = temp_db.get_today_usage()
    assert count == 1
    
    temp_db.increment_usage()
    count, _ = temp_db.get_today_usage()
    assert count == 2


def test_local_db_set_pro_status(temp_db):
    """Проверяет установку Pro-статуса."""
    temp_db.set_pro_status(True)
    _, is_pro = temp_db.get_today_usage()
    assert is_pro is True
    
    temp_db.set_pro_status(False)
    _, is_pro = temp_db.get_today_usage()
    assert is_pro is False


def test_local_db_cleanup_old_records(temp_db):
    """Проверяет очистку старых записей."""
    # Добавляем несколько записей
    temp_db.increment_usage()
    temp_db.cleanup_old_records(days_to_keep=0)  # Удаляем всё
    
    # Сегодняшняя запись должна остаться
    count, _ = temp_db.get_today_usage()
    assert count == 1


# =========================================================================
# Тесты UsageTracker
# =========================================================================

def test_usage_tracker_check_limit_passes(tracker):
    """Проверяет, что check_limit не выбрасывает ошибку при наличии лимита."""
    tracker.check_limit()  # Не должно выбросить исключение


def test_usage_tracker_check_limit_exceeded(tracker, monkeypatch):
    """Проверяет, что check_limit выбрасывает ошибку при исчерпании лимита."""
    monkeypatch.setattr(settings, "FREE_DAILY_LIMIT", 2)
    
    tracker.increment_usage()
    tracker.increment_usage()
    
    with pytest.raises(CloakDocError) as exc_info:
        tracker.check_limit()
    
    assert exc_info.value.code == ERR_DAILY_LIMIT_EXCEEDED


def test_usage_tracker_pro_unlimited(tracker, monkeypatch):
    """Проверяет, что Pro-пользователи не ограничены."""
    monkeypatch.setattr(settings, "FREE_DAILY_LIMIT", 1)
    
    tracker.set_pro_status(True)
    
    # Даже после 10 обработок лимит не должен сработать
    for _ in range(10):
        tracker.check_limit()
        tracker.increment_usage()


def test_usage_tracker_get_remaining(tracker, monkeypatch):
    """Проверяет расчёт оставшихся документов."""
    monkeypatch.setattr(settings, "FREE_DAILY_LIMIT", 5)
    
    assert tracker.get_remaining() == 5
    
    tracker.increment_usage()
    assert tracker.get_remaining() == 4
    
    tracker.increment_usage()
    assert tracker.get_remaining() == 3


def test_usage_tracker_get_remaining_pro(tracker, monkeypatch):
    """Проверяет, что Pro-пользователи имеют бесконечный лимит."""
    tracker.set_pro_status(True)
    remaining = tracker.get_remaining()
    assert remaining == float("inf")


# =========================================================================
# Интеграционный тест
# =========================================================================

def test_usage_tracker_integration_with_processor(temp_db, monkeypatch):
    """
    Интеграционный тест: проверяет, что процессор учитывает лимит.
    """
    from app.processors.docx_processor import DocxProcessor
    from app.core.dto import SessionMapping
    from docx import Document
    
    monkeypatch.setattr(settings, "FREE_DAILY_LIMIT", 2)
    
    # Создаём тестовый DOCX
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        docx_path = Path(tmp.name)
    
    doc = Document()
    doc.add_paragraph("Тестовый документ")
    doc.save(docx_path)
    
    # Создаём процессор с временной БД
    processor = DocxProcessor()
    processor.usage_tracker = UsageTracker(db=temp_db)
    
    session = SessionMapping()
    
    # Первые 2 обработки должны пройти
    processor.process_file(docx_path, session, mode="pseudonym")
    processor.process_file(docx_path, session, mode="pseudonym")
    
    # Третья должна выбросить ошибку
    with pytest.raises(CloakDocError) as exc_info:
        processor.process_file(docx_path, session, mode="pseudonym")
    
    assert exc_info.value.code == ERR_DAILY_LIMIT_EXCEEDED
    
    # Очистка
    docx_path.unlink()
    cloaked_path = docx_path.parent / f"{docx_path.stem}_cloaked{docx_path.suffix}"
    if cloaked_path.exists():
        cloaked_path.unlink()
