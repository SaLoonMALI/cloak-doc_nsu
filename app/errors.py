"""Система ошибок CloakDoc."""


class CloakDocError(Exception):
    """Базовый класс ошибок приложения."""
    
    def __init__(self, code: str, user_message: str):
        self.code = code
        self.user_message = user_message
        super().__init__(user_message)


# Предопределённые коды ошибок
ERR_FILE_TOO_LARGE = "ERR_FILE_TOO_LARGE"
ERR_UNSUPPORTED_FORMAT = "ERR_UNSUPPORTED_FORMAT"
ERR_EMPTY_PDF_TEXT = "ERR_EMPTY_PDF_TEXT"
ERR_DAILY_LIMIT_REACHED = "ERR_DAILY_LIMIT_REACHED"
ERR_CORRUPTED_FILE = "ERR_CORRUPTED_FILE"


ERROR_MESSAGES = {
    ERR_FILE_TOO_LARGE: "Файл слишком большой (максимум 25 МБ). Разделите документ на части.",
    ERR_UNSUPPORTED_FORMAT: "Формат не поддерживается. Загрузите текст, PDF, DOCX или скриншот.",
    ERR_EMPTY_PDF_TEXT: "Обнаружен скан PDF, запущено OCR-распознавание (может занять до 10 сек).",
    ERR_DAILY_LIMIT_REACHED: "Дневной лимит бесплатной версии (5 файлов) исчерпан.",
    ERR_CORRUPTED_FILE: "Не удалось открыть файл. Проверьте, не повреждён ли документ.",
}


def raise_error(code: str) -> None:
    """Вспомогательная функция для выброса ошибок."""
    raise CloakDocError(code, ERROR_MESSAGES.get(code, "Неизвестная ошибка"))
