import fitz  # PyMuPDF
import os

# Путь к вашему тестовому файлу
FILE_PATH = "samples/sample.pdf"

def main():
    if not os.path.exists(FILE_PATH):
        print(f"❌ ОШИБКА: Файл не найден по пути: {os.path.abspath(FILE_PATH)}")
        print("Пожалуйста, убедитесь, что файл существует, или измените путь в скрипте.")
        return

    print(f"📂 Открываем файл: {FILE_PATH}\n")
    doc = fitz.open(FILE_PATH)
    
    if len(doc) == 0:
        print("❌ Документ пуст.")
        return

    page = doc[0] # Берем первую страницу

    # ==========================================================
    # МЕТОД 1: Стандартный текст (get_text("text"))
    # ==========================================================
    print("=" * 60)
    print("МЕТОД 1: Стандартный get_text('text')")
    print("=" * 60)
    text_std = page.get_text("text")
    print(f"Результат:\n{text_std}")
    print(f"✅ Содержит 'Иванов': {'Иванов' in text_std}")
    print(f"⚠️ Содержит точки '···': {'···' in text_std or '·' in text_std}")

    # ==========================================================
    # МЕТОД 2: Пословное извлечение (get_text("words"))
    # ==========================================================
    print("\n" + "=" * 60)
    print("МЕТОД 2: Пословное извлечение get_text('words')")
    print("=" * 60)
    words = page.get_text("words")
    # words возвращает кортежи: (x0, y0, x1, y1, "слово", block_no, line_no, word_no)
    reconstructed_words = " ".join([w[4] for w in words])
    print(f"Результат:\n{reconstructed_words}")
    print(f"✅ Содержит 'Иванов': {'Иванов' in reconstructed_words}")

    # ==========================================================
    # МЕТОД 3: Словарь (get_text("dict"))
    # ==========================================================
    print("\n" + "=" * 60)
    print("МЕТОД 3: Структурированный словарь get_text('dict')")
    print("=" * 60)
    text_dict = page.get_text("dict")
    reconstructed_dict = []
    for block in text_dict.get("blocks", []):
        if block.get("type") == 0: # Текстовый блок
            for line in block.get("lines", []):
                line_text = "".join(span.get("text", "") for span in line.get("spans", []))
                reconstructed_dict.append(line_text)
    
    final_dict_text = "\n".join(reconstructed_dict)
    print(f"Результат:\n{final_dict_text}")
    print(f"✅ Содержит 'Иванов': {'Иванов' in final_dict_text}")

    # ==========================================================
    # МЕТОД 4: Низкоуровневый rawdict (посимвольно)
    # Это самый мощный метод обхода сломанных ToUnicode карт
    # ==========================================================
    print("\n" + "=" * 60)
    print("МЕТОД 4: Низкоуровневый get_text('rawdict') -> посимвольно")
    print("=" * 60)
    raw_dict = page.get_text("rawdict")
    reconstructed_chars = []
    
    for block in raw_dict.get("blocks", []):
        if block.get("type") == 0:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    for char in span.get("chars", []):
                        c = char.get("c", "")
                        # Игнорируем символы-заменители, если они вдруг попали
                        if c and c not in ('·', '\u00B7'):
                            reconstructed_chars.append(c)
                        elif c in ('·', '\u00B7'):
                            reconstructed_chars.append("[ТОЧКА]") # Для наглядности

    final_raw_text = "".join(reconstructed_chars)
    print(f"Результат:\n{final_raw_text}")
    print(f"✅ Содержит 'Иванов': {'Иванов' in final_raw_text}")

    doc.close()
    print("\n" + "=" * 60)
    print("Диагностика завершена.")
    print("=" * 60)

if __name__ == "__main__":
    main()
