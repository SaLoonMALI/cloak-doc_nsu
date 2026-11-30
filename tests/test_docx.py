"""Интеграционные тесты для DocxProcessor (Шаг 2.1)."""
import os
import tempfile
from pathlib import Path

import pytest
from docx import Document

from app.core.dto import SessionMapping
from app.errors import CloakDocError, ERR_FILE_TOO_LARGE, ERR_UNSUPPORTED_FORMAT, ERR_CORRUPTED_FILE
from app.processors.docx_processor import DocxProcessor


@pytest.fixture
def temp_docx_path():
    """Создает временный .docx файл с тестовыми ПДн."""
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        path = Path(tmp.name)
    
    # Создаем документ с ПДн
    doc = Document()
    doc.add_paragraph("Договор подписан: Иванов Иван Иванович.")
    doc.add_paragraph("Контактный email: test@example.com")
    
    # Добавляем таблицу с ПДн
    table = doc.add_table(rows=1, cols=2)
    cell = table.cell(0, 0)
    cell.text = "ИНН"
    cell = table.cell(0, 1)
    cell.text = "7707083893"
    
    doc.save(path)
    yield path
    
    # Очистка
    if path.exists():
        path.unlink()
    cloaked_path = path.parent / f"{path.stem}_cloaked{path.suffix}"
    if cloaked_path.exists():
        cloaked_path.unlink()


@pytest.fixture
def processor():
    return DocxProcessor()


@pytest.fixture
def session():
    return SessionMapping()


def test_docx_analyze_finds_entities(processor, temp_docx_path):
    """Проверяет, что анализатор находит сущности в .docx."""
    entities = processor.analyze_file(temp_docx_path)
    
    categories = {e.category.value for e in entities}
    assert "FIO" in categories
    assert "EMAIL" in categories
    assert "INN_SNILS" in categories


def test_docx_process_pseudonymize_removes_pii(processor, temp_docx_path, session):
    """Проверяет, что псевдонимизация удаляет исходные ПДн из файла."""
    output_path = processor.process_file(temp_docx_path, session, mode="pseudonym")
    
    assert output_path.exists()
    assert output_path.name.endswith("_cloaked.docx")
    
    # Читаем результат и проверяем отсутствие оригиналов
    result_doc = Document(output_path)
    full_text = "\n".join([p.text for p in result_doc.paragraphs])
    full_text += "\n".join([cell.text for table in result_doc.tables for row in table.rows for cell in row.cells])
    
    assert "Иванов Иван Иванович" not in full_text
    assert "test@example.com" not in full_text
    assert "7707083893" not in full_text


def test_docx_process_redact_mode(processor, temp_docx_path, session):
    """Проверяет режим маскирования (redact)."""
    output_path = processor.process_file(temp_docx_path, session, mode="redact")
    
    result_doc = Document(output_path)
    full_text = "\n".join([p.text for p in result_doc.paragraphs])
    
    assert "Иванов Иван Иванович" not in full_text
    assert "███" in full_text  # Проверяем наличие маски


def test_docx_unsupported_format(processor, temp_docx_path):
    """Проверяет выброс ошибки для неподдерживаемого формата."""
    wrong_path = temp_docx_path.with_suffix(".txt")
    wrong_path.touch()
    
    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(wrong_path)
        
    assert exc_info.value.code == ERR_UNSUPPORTED_FORMAT
    wrong_path.unlink()


def test_docx_file_too_large(processor, temp_docx_path, monkeypatch):
    """Проверяет выброс ошибки при превышении лимита размера."""
    # Мокаем лимит на 0 МБ для теста
    import app.settings
    monkeypatch.setattr(app.settings, "MAX_FILE_SIZE_MB", 0.0001)
    
    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(temp_docx_path)
        
    assert exc_info.value.code == ERR_FILE_TOO_LARGE


def test_docx_corrupted_file(processor, tmp_path):
    """Проверяет обработку поврежденного файла."""
    fake_docx = tmp_path / "fake.docx"
    fake_docx.write_bytes(b"Not a real docx file")
    
    with pytest.raises(CloakDocError) as exc_info:
        processor.analyze_file(fake_docx)
        
    assert exc_info.value.code == ERR_CORRUPTED_FILE
