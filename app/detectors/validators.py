"""Алгоритмические валидаторы для структурированных ПДн."""
import re
from typing import Optional


def luhn_check(card_number: str) -> bool:
    """Проверка номера карты по алгоритму Луна (ТЗ 2.1.10.b)."""
    # Извлекаем только цифры
    digits = [int(d) for d in card_number if d.isdigit()]
    if len(digits) < 13 or len(digits) > 19:
        return False
    total = 0
    reverse_digits = digits[::-1]
    for i, d in enumerate(reverse_digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def validate_russian_passport(passport: str) -> bool:
    """Валидация паспорта РФ: 4 цифры + 6 цифр."""
    # Извлекаем ТОЛЬКО цифры (игнорируем префиксы "Паспорт", "серия" и т.д.)
    digits = re.sub(r'\D', '', passport)
    return len(digits) == 10


def validate_inn(inn: str) -> bool:
    """Валидация ИНН (10 или 12 цифр с контрольными суммами)."""
    # Извлекаем ТОЛЬКО цифры
    clean = re.sub(r'\D', '', inn)
    if not clean:
        return False
    
    if len(clean) == 10:
        coefficients = [2, 4, 10, 3, 5, 9, 4, 6, 8]
        checksum = sum(int(clean[i]) * coefficients[i] for i in range(9)) % 11 % 10
        return checksum == int(clean[9])
    
    if len(clean) == 12:
        coeff1 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
        coeff2 = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
        sum1 = sum(int(clean[i]) * coeff1[i] for i in range(10)) % 11 % 10
        sum2 = sum(int(clean[i]) * coeff2[i] for i in range(11)) % 11 % 10
        return sum1 == int(clean[10]) and sum2 == int(clean[11])
    
    return False


def validate_snils(snils: str) -> bool:
    """Валидация СНИЛС (11 цифр, формат XXX-XXX-XXX XX)."""
    # Извлекаем ТОЛЬКО цифры
    clean = re.sub(r'\D', '', snils)
    if len(clean) != 11:
        return False
    
    # Контрольная сумма
    number = int(clean[:9])
    checksum = int(clean[9:])
    
    if number < 1001:
        return False
    
    # Правильная формула: коэффициенты от 9 до 1
    total = sum(int(clean[i]) * (9 - i) for i in range(9))
    expected = total % 101
    if expected == 100:
        expected = 0
    return expected == checksum


def validate_api_key(text: str) -> Optional[str]:
    """Определяет тип API-ключа/токена."""
    patterns = {
        "OPENAI": r"sk-[A-Za-z0-9]{20,}",
        "ANTHROPIC": r"sk-ant-[A-Za-z0-9\-]{20,}",
        "GITHUB": r"ghp_[A-Za-z0-9]{36}",
        "AWS": r"AKIA[0-9A-Z]{16}",
        "GENERIC_BEARER": r"(?i)bearer\s+[A-Za-z0-9\-._~+/]+=*",
        "GENERIC_TOKEN": r"(?i)(api[_-]?key|token|secret)\s*[:=]\s*['\"]?([A-Za-z0-9\-._~+/]{20,})['\"]?",
    }
    for key_type, pattern in patterns.items():
        match = re.search(pattern, text)
        if match:
            return key_type
    return None
