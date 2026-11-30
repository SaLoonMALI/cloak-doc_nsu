"""Утилиты для поиска шрифтов с поддержкой кириллицы."""
import subprocess
from pathlib import Path
from typing import List, Optional


# Статический список кандидатов (fallback, если fc-list недоступен)
STATIC_FONT_CANDIDATES = [
    # Noto Sans (Google)
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSans-Regular.otf",
    "/usr/share/fonts/noto-sans/NotoSans-Regular.ttf",
    "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    
    # Liberation (Red Hat) — разные дистрибутивы
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",  # Arch Linux
    "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",  # Fedora
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",  # Ubuntu/Debian
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    
    # Adwaita / Cantarell (GNOME)
    "/usr/share/fonts/cantarell/Cantarell-Regular.otf",
    "/usr/share/fonts/cantarell/Cantarell-Regular.ttf",
    "/usr/share/fonts/adwaita/Adwaita-Mono.ttf",
    "/usr/share/fonts/truetype/cantarell/Cantarell-Regular.otf",
    "/usr/share/fonts/cantarell/Cantarell-Regular.ttf",
    
    # Ubuntu
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
    "/usr/share/fonts/ubuntu-font-family/Ubuntu-R.ttf",
    
    # DejaVu
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
    
    # FreeFont (GNU)
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/usr/share/fonts/freefont/FreeSans.ttf",
    
    # Droid Sans (Android)
    "/usr/share/fonts/truetype/droid/DroidSans.ttf",
    
    # PT Sans (Paratype)
    "/usr/share/fonts/truetype/pt-sans/PTSans-Regular.ttf",
    "/usr/share/fonts/pt-sans/PTSans-Regular.ttf",
    
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    
    # Windows
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    "C:/Windows/Fonts/times.ttf",
]


def find_cyrillic_fonts_via_fc_list() -> List[Path]:
    """
    Использует fontconfig (fc-list) для поиска всех шрифтов с кириллицей.
    Возвращает список путей к шрифтам.
    """
    try:
        # Запрашиваем все шрифты, поддерживающие кириллицу (lang=ru)
        result = subprocess.run(
            ["fc-list", ":lang=ru", "file"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        
        if result.returncode != 0:
            return []
        
        fonts = []
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            
            # fc-list может возвращать "путь:индекс" для TTC/TTC
            path_str = line.split(":")[0].strip()
            path = Path(path_str)
            
            if path.exists() and path.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                fonts.append(path)
        
        return fonts
    
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return []


def find_cyrillic_font() -> Optional[Path]:
    """
    Ищет первый доступный шрифт с поддержкой кириллицы.
    
    Стратегия:
    1. Сначала пробуем fc-list (динамический поиск)
    2. Если не получилось — используем статический список кандидатов
    3. Предпочтение отдаём Noto Sans, Liberation Sans, DejaVu Sans
    """
    # Приоритетные семейства (в порядке предпочтения)
    preferred_families = [
        "NotoSans", "Noto Sans",
        "LiberationSans", "Liberation Sans",
        "DejaVuSans", "DejaVu Sans",
        "Cantarell", "Adwaita",
        "Ubuntu",
        "FreeSans", "Free Sans",
        "PTSans", "PT Sans",
        "DroidSans", "Droid Sans",
    ]
    
    # 1. Динамический поиск через fc-list
    dynamic_fonts = find_cyrillic_fonts_via_fc_list()
    
    if dynamic_fonts:
        # Сначала ищем приоритетные семейства
        for font_path in dynamic_fonts:
            font_name = font_path.stem.lower()
            for preferred in preferred_families:
                if preferred.lower() in font_name:
                    return font_path
        
        # Если приоритетных нет — берём первый найденный
        return dynamic_fonts[0]
    
    # 2. Fallback на статический список
    for candidate in STATIC_FONT_CANDIDATES:
        path = Path(candidate)
        if path.exists():
            return path
    
    return None


def list_all_cyrillic_fonts() -> List[Path]:
    """Возвращает список всех доступных кириллических шрифтов (для диагностики)."""
    return find_cyrillic_fonts_via_fc_list()
