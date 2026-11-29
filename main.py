"""CloakDoc — Точка входа приложения."""
import sys


def main():
    print("=" * 50)
    print("  CloakDoc — Локальный деперсонализатор")
    print("  Версия: 0.1.0 (MVP)")
    print("=" * 50)
    
    # Проверка импортов
    try:
        import customtkinter
        import fitz  # PyMuPDF
        import docx
        import easyocr
        import cv2
        import natasha
        print("[✓] Все ключевые зависимости загружены")
    except ImportError as e:
        print(f"[✗] Ошибка импорта: {e}")
        sys.exit(1)
    
    # TODO: Запуск UI (Спринт 3)
    print("[i] UI будет реализован в Спринте 3")


if __name__ == "__main__":
    main()
