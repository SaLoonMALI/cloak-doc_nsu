"""Цветовая схема и настройки UI (ТЗ 4.5)."""

# Цветовая палитра
COLORS = {
    # Основные цвета
    "primary": "#2563eb",           # Синий (акцент)
    "primary_hover": "#1d4ed8",
    "primary_disabled": "#93c5fd",
    
    "success": "#10b981",           # Зелёный (успех)
    "warning": "#f59e0b",           # Жёлтый (предупреждение)
    "danger": "#ef4444",            # Красный (ошибка)
    
    # Фоны
    "bg_dark": "#0f172a",           # Тёмный фон (основной)
    "bg_dark_secondary": "#1e293b", # Тёмный фон (вторичный)
    "bg_light": "#ffffff",          # Светлый фон
    "bg_light_secondary": "#f1f5f9",
    
    # Текст
    "text_dark": "#0f172a",
    "text_light": "#f8fafc",
    "text_muted_dark": "#94a3b8",
    "text_muted_light": "#64748b",
    
    # Границы
    "border_dark": "#334155",
    "border_light": "#e2e8f0",
    
    # Drag-and-drop
    "drop_zone_bg": "#1e293b",
    "drop_zone_hover": "#2563eb20",
    "drop_zone_border": "#2563eb",
}

# Размеры
SIZES = {
    "window_min_width": 1000,
    "window_min_height": 700,
    "button_height": 40,
    "card_radius": 12,
    "padding": 20,
    "padding_small": 10,
    "padding_large": 30,
}

# Шрифты (CustomTkinter использует системные шрифты)
FONTS = {
    "title": ("Segoe UI", 24, "bold"),
    "heading": ("Segoe UI", 18, "bold"),
    "body": ("Segoe UI", 14),
    "small": ("Segoe UI", 12),
    "mono": ("Consolas", 12),
}

# Анимации
ANIMATIONS = {
    "fade_duration_ms": 200,
    "slide_duration_ms": 300,
}
