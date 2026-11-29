"""Тесты DTO."""
from app.core.dto import (
    CategoryEnum, DetectedEntity, SessionMapping, DailyUsageConfig
)


def test_detected_entity_creation():
    e = DetectedEntity(
        category=CategoryEnum.FIO,
        original_text="Иванов И.И",
        start_pos=0,
        end_pos=10,
    )
    assert e.category == CategoryEnum.FIO
    assert e.is_active is True
    assert e.length == 10
    assert e.entity_id  # UUID сгенерирован


def test_session_mapping_normalization():
    s = SessionMapping()
    s.add_mapping("Иванов И.И.", "Смирнов А.В.")
    # Ключ нормализован к lower
    assert "иванов и.и." in s.forward_map
    assert s.forward_map["иванов и.и."] == "Смирнов А.В."
    assert s.reverse_map["смирнов а.в."] == "Иванов И.И."


def test_session_mapping_clear():
    s = SessionMapping()
    s.add_mapping("Test", "Pseudo")
    s.clear()
    assert len(s.forward_map) == 0
    assert len(s.reverse_map) == 0


def test_daily_usage_limit():
    cfg = DailyUsageConfig()
    assert cfg.can_process(5) is True
    for _ in range(5):
        cfg.increment()
    assert cfg.can_process(5) is False


def test_daily_usage_pro():
    cfg = DailyUsageConfig(is_pro=True, processed_count=1000)
    assert cfg.can_process(5) is True


if __name__ == "__main__":
    test_detected_entity_creation()
    test_session_mapping_normalization()
    test_session_mapping_clear()
    test_daily_usage_limit()
    test_daily_usage_pro()
    print("✓ Все DTO-тесты пройдены")
