"""Трекер использования для учёта лимитов Free-тарифа (ТЗ 3.1, FR-5)."""
from app import settings
from app.core.dto import DailyUsageConfig
from app.errors import CloakDocError, ERR_DAILY_LIMIT_EXCEEDED
from app.storage.local_db import LocalDB


class UsageTracker:
    """
    Управляет ежедневными лимитами Free-тарифа.
    
    Использование:
        tracker = UsageTracker()
        tracker.check_limit()  # Выбросит ошибку, если лимит исчерпан
        tracker.increment_usage()  # После успешной обработки
    """
    
    def __init__(self, db: LocalDB = None):
        self.db = db or LocalDB()
    
    def get_config(self) -> DailyUsageConfig:
        """Возвращает текущую конфигурацию использования."""
        processed_count, is_pro = self.db.get_today_usage()
        
        return DailyUsageConfig(
            current_date=self.db.db_path.parent / "app_state.db",  # Для совместимости с DTO
            processed_count=processed_count,
            is_pro=is_pro,
        )
    
    def check_limit(self) -> None:
        """
        Проверяет, можно ли обработать ещё один документ.
        Выбрасывает CloakDocError(ERR_DAILY_LIMIT_EXCEEDED), если лимит исчерпан.
        """
        self.db.reset_if_new_day()
        processed_count, is_pro = self.db.get_today_usage()
        
        # Pro-пользователи не ограничены
        if is_pro:
            return
        
        # Проверяем лимит
        if processed_count >= settings.FREE_DAILY_LIMIT:
            raise CloakDocError(
                ERR_DAILY_LIMIT_EXCEEDED,
                f"Превышен дневной лимит Free-тарифа ({settings.FREE_DAILY_LIMIT} документов). "
                f"Обновите до Pro для неограниченной обработки."
            )
    
    def increment_usage(self) -> None:
        """Увеличивает счётчик обработанных документов на 1."""
        self.db.increment_usage()
    
    def get_remaining(self) -> int:
        """Возвращает количество оставшихся документов для обработки сегодня."""
        processed_count, is_pro = self.db.get_today_usage()
        
        if is_pro:
            return float("inf")  # Бесконечность для Pro
        
        return max(0, settings.FREE_DAILY_LIMIT - processed_count)
    
    def set_pro_status(self, is_pro: bool) -> None:
        """Устанавливает статус Pro-пользователя."""
        self.db.set_pro_status(is_pro)
