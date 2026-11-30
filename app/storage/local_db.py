"""Локальное SQLite-хранилище для учёта лимитов (ТЗ 3.1, FR-5)."""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional


# Путь к БД по умолчанию
DEFAULT_DB_PATH = Path.home() / ".cloak_doc" / "app_state.db"


class LocalDB:
    """
    SQLite-хранилище для учёта ежедневных лимитов.
    
    Архитектурные особенности:
    - Graceful degradation: если БД недоступна, приложение работает без лимитов.
    - Автоматическое создание БД и таблиц при первом запуске.
    - Атомарные операции (транзакции) для избежания race conditions.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self._init_db()
    
    def _init_db(self) -> None:
        """Создаёт БД и таблицы, если они не существуют."""
        try:
            # Создаём директорию, если её нет
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            with self._get_connection() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS daily_usage (
                        date TEXT PRIMARY KEY,
                        processed_count INTEGER DEFAULT 0,
                        is_pro INTEGER DEFAULT 0
                    )
                """)
                conn.commit()
        except Exception as e:
            print(f"[LocalDB] Ошибка инициализации БД: {e}")
            print("[LocalDB] Приложение будет работать без лимитов.")
    
    def _get_connection(self) -> sqlite3.Connection:
        """Возвращает соединение с БД."""
        return sqlite3.connect(self.db_path, timeout=5)
    
    def get_today_usage(self) -> tuple[int, bool]:
        """
        Возвращает (processed_count, is_pro) за сегодня.
        Если записи нет — возвращает (0, False).
        """
        today = datetime.now().strftime("%Y-%m-%d")
        
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT processed_count, is_pro FROM daily_usage WHERE date = ?",
                    (today,)
                )
                row = cursor.fetchone()
                
                if row:
                    return row[0], bool(row[1])
                else:
                    return 0, False
        except Exception as e:
            print(f"[LocalDB] Ошибка чтения usage: {e}")
            return 0, False
    
    def increment_usage(self) -> None:
        """Увеличивает счётчик обработанных документов за сегодня на 1."""
        today = datetime.now().strftime("%Y-%m-%d")
        
        try:
            with self._get_connection() as conn:
                # Проверяем, есть ли запись за сегодня
                cursor = conn.execute(
                    "SELECT processed_count FROM daily_usage WHERE date = ?",
                    (today,)
                )
                row = cursor.fetchone()
                
                if row:
                    # Увеличиваем существующую запись
                    conn.execute(
                        "UPDATE daily_usage SET processed_count = processed_count + 1 WHERE date = ?",
                        (today,)
                    )
                else:
                    # Создаём новую запись
                    conn.execute(
                        "INSERT INTO daily_usage (date, processed_count, is_pro) VALUES (?, 1, 0)",
                        (today,)
                    )
                
                conn.commit()
        except Exception as e:
            print(f"[LocalDB] Ошибка инкремента usage: {e}")
    
    def set_pro_status(self, is_pro: bool) -> None:
        """Устанавливает статус Pro-пользователя за сегодня."""
        today = datetime.now().strftime("%Y-%m-%d")
        
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT processed_count FROM daily_usage WHERE date = ?",
                    (today,)
                )
                row = cursor.fetchone()
                
                if row:
                    conn.execute(
                        "UPDATE daily_usage SET is_pro = ? WHERE date = ?",
                        (1 if is_pro else 0, today)
                    )
                else:
                    conn.execute(
                        "INSERT INTO daily_usage (date, processed_count, is_pro) VALUES (?, 0, ?)",
                        (today, 1 if is_pro else 0)
                    )
                
                conn.commit()
        except Exception as e:
            print(f"[LocalDB] Ошибка установки Pro-статуса: {e}")
    
    def reset_if_new_day(self) -> None:
        """
        Проверяет, сменился ли день, и сбрасывает счётчик, если нужно.
        Вызывается перед каждой проверкой лимита.
        """
        # В SQLite это происходит автоматически: мы просто читаем/пишем по дате.
        # Если за сегодня записи нет — счётчик = 0.
        pass
    
    def cleanup_old_records(self, days_to_keep: int = 30) -> None:
        """Удаляет записи старше указанного количества дней (оптимизация БД)."""
        try:
            from datetime import timedelta
            cutoff_date = (datetime.now() - timedelta(days=days_to_keep)).strftime("%Y-%m-%d")
            
            with self._get_connection() as conn:
                conn.execute(
                    "DELETE FROM daily_usage WHERE date < ?",
                    (cutoff_date,)
                )
                conn.commit()
        except Exception as e:
            print(f"[LocalDB] Ошибка очистки старых записей: {e}")
