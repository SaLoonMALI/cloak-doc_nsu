"""Точка входа для GUI-приложения CloakDoc."""
import sys
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    """Запускает GUI-приложение."""
    from app.ui.main_window import MainWindow
    
    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
