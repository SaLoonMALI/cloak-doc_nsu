"""
20+ реалистичных образцов документов для интеграционных тестов.
"""
from app.core.dto import CategoryEnum


SAMPLES = [
    # === 1. Договор ===
    {
        "name": "Договор с ФИО, ИНН, адресом",
        "text": (
            "Договор №45 от 12.03.2024\n"
            "Сторона 1: ООО «Ромашка», ИНН 7707083893, "
            "г. Москва, ул. Ленина, д. 10.\n"
            "Представитель: Иванов Иван Иванович, "
            "действующий на основании доверенности."
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.ORG,
                                CategoryEnum.INN_SNILS, CategoryEnum.ADDRESS},
        "forbidden_originals": [
            "Иванов Иван Иванович", 
            "ООО «Ромашка»",
            "7707083893", 
            "г. Москва, ул. Ленина, д. 10"
        ],
    },

    # === 2. Резюме ===
    {
        "name": "Резюме с email и телефоном",
        "text": (
            "Резюме: Петров Пётр Петрович\n"
            "Email: petrov@example.com\n"
            "Телефон: +7 (999) 123-45-67\n"
            "Опыт: 5 лет в IT-сфере."
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.EMAIL, CategoryEnum.PHONE},
        "forbidden_originals": ["Петров Пётр Петрович", "petrov@example.com", "+7 (999) 123-45-67"],
    },

    # === 3. Медицинская карта ===
    {
        "name": "Медицинская карта со СНИЛС",
        "text": (
            "Пациент: Сидорова Анна Сергеевна\n"
            "СНИЛС: 112-233-445 95\n"
            "Диагноз: J06.9 — ОРВИ."
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.INN_SNILS},
        "forbidden_originals": ["Сидорова Анна Сергеевна", "11223344595"],
    },

    # === 4. Паспортные данные ===
    {
        "name": "Паспорт РФ",
        "text": "Паспорт 4510 123456, выдан ОВД Тверского района г. Москвы.",
        "expected_categories": {CategoryEnum.PASSPORT},
        "forbidden_originals": ["4510 123456", "4510123456"],
    },

    # === 5. Банковская выписка ===
    {
        "name": "Номер карты Visa",
        "text": "Оплата по карте 4111 1111 1111 1111 от 01.01.2024, сумма 5000 руб.",
        "expected_categories": {CategoryEnum.CARD},
        "forbidden_originals": ["4111 1111 1111 1111", "4111111111111111"],
    },

    # === 6. Код с API-ключами ===
    {
        "name": "API-ключи в коде",
        "text": (
            "OPENAI_API_KEY = 'sk-abc123def456ghi789jkl012mno345pqr678'\n"
            "GITHUB_TOKEN = 'ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij'\n"
            "AWS_KEY = 'AKIAIOSFODNN7EXAMPLE'"
        ),
        "expected_categories": {CategoryEnum.SECRET_KEY},
        "forbidden_originals": [
            "sk-abc123def456ghi789jkl012mno345pqr678",
            "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij",
            "AKIAIOSFODNN7EXAMPLE",
        ],
    },

    # === 7. Переписка с несколькими ФИО ===
    {
        "name": "Переписка — несколько ФИО",
        "text": (
            "От: Иванов И.И. <ivanov@example.com>\n"
            "Кому: Петров П.П. <petrov@example.com>\n"
            "Тема: Встреча завтра в 15:00."
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.EMAIL},
        "forbidden_originals": ["Иванов И.И.", "Петров П.П.",
                                "ivanov@example.com", "petrov@example.com"],
    },

    # === 8. Смешанный текст ===
    {
        "name": "Микс всех типов ПДн в одном абзаце",
        "text": (
            "Сотрудник Кузнецов К.Л. (ИНН 500100732259) работает в ЗАО «Альфа-Проект». "
            "Его карта 5500 0000 0000 0004, почта kuznetsov@example.com, "
            "тел. +7 (900) 555-35-35."
        ),
        "expected_categories": {
            CategoryEnum.FIO, CategoryEnum.INN_SNILS, CategoryEnum.ORG,
            CategoryEnum.CARD, CategoryEnum.EMAIL, CategoryEnum.PHONE,
        },
        "forbidden_originals": [
            "Кузнецов К.Л.", "500100732259", "ЗАО «Альфа-Проект»",
            "5500 0000 0000 0004", "kuznetsov@example.com", "+7 (900) 555-35-35",
        ],
    },

    # === 9. Bearer-токен ===
    {
        "name": "Bearer-токен в HTTP-заголовке",
        "text": "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVC.eyJzdWIiOiIxMjM0NTY3ODkw",
        "expected_categories": {CategoryEnum.SECRET_KEY},
        # Regex захватывает всю строку "Bearer ...", поэтому forbidden_originals должен быть таким же
        "forbidden_originals": ["Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVC.eyJzdWIiOiIxMjM0NTY3ODkw"],
    },

    # === 10. JSON с ПДн ===
    {
        "name": "JSON-объект с персональными данными",
        "text": (
            '{"name": "Морозова А.А.", '
            '"inn": "7707083893", '
            '"email": "morozova@example.com", '
            '"phone": "+79001234567"}'
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.INN_SNILS,
                                CategoryEnum.EMAIL, CategoryEnum.PHONE},
        "forbidden_originals": ["Морозова А.А.", "7707083893",
                                "morozova@example.com", "+79001234567"],
    },

    # === 11. Повторяющиеся сущности ===
    {
        "name": "Повтор одного ФИО в тексте",
        "text": (
            "Иванов И.И. пришёл на работу. Иванов И.И. сел за компьютер. "
            "Затем Иванов И.И. пошёл на обед."
        ),
        "expected_categories": {CategoryEnum.FIO},
        "forbidden_originals": ["Иванов И.И."],
    },

    # === 12. Ложные срабатывания (должно быть чисто) ===
    {
        "name": "Текст без ПДн (ложные срабатывания)",
        "text": "Заказ №12345 от 2024 года, сумма 5000 рублей, артикул ABC-123.",
        "expected_categories": set(),
        "forbidden_originals": [],
    },

    # === 13. Пустой текст ===
    {
        "name": "Пустой текст",
        "text": "",
        "expected_categories": set(),
        "forbidden_originals": [],
    },

    # === 14. Только спецсимволы ===
    {
        "name": "Только спецсимволы",
        "text": "!@#$%^&*()_+-=[]{}|;':\",./<>?",
        "expected_categories": set(),
        "forbidden_originals": [],
    },

    # === 15. Пересечение ФИО и адреса ===
    {
        "name": "ФИО внутри адреса (пересечение)",
        "text": "Проживает по адресу: г. Иваново, ул. Ленина, д. 5.",
        "expected_categories": {CategoryEnum.ADDRESS},
        "forbidden_originals": [],
    },

    # === 16. Кириллица + латиница ===
    {
        "name": "Смешанный алфавит",
        "text": "User John Smith, email john@example.com, телефон +7 (999) 111-22-33.",
        "expected_categories": {CategoryEnum.EMAIL, CategoryEnum.PHONE},
        "forbidden_originals": ["john@example.com", "+7 (999) 111-22-33"],
    },

    # === 17. Длинный текст (10 страниц) ===
    {
        "name": "Длинный документ ~50К символов",
        "text": (
            "Договор №1 от 01.01.2024.\n"
            "Сторона 1: ООО «Тест», ИНН 7707083893.\n"
            "Представитель: Иванов Иван Иванович.\n\n"
            + ("Стандартный пункт договора. " * 1500)
            + "\n\nПодписи сторон:\n"
            + "Иванов Иван Иванович / Петров Пётр Петрович\n"
            + "Email: ivanov@example.com, petrov@example.com"
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.ORG,
                                CategoryEnum.INN_SNILS, CategoryEnum.EMAIL},
        "forbidden_originals": ["Иванов Иван Иванович", "Петров Пётр Петрович",
                                "7707083893", "ivanov@example.com"],
    },

    # === 18. HTML-подобный текст ===
    {
        "name": "HTML с ПДн",
        "text": (
            "<div class='user'>\n"
            "  <span>Смирнов А.В.</span>\n"
            "  <a href='mailto:smirnov@example.com'>smirnov@example.com</a>\n"
            "</div>"
        ),
        "expected_categories": {CategoryEnum.FIO, CategoryEnum.EMAIL},
        "forbidden_originals": ["Смирнов А.В.", "smirnov@example.com"],
    },

    # === 19. Несколько ИНН в одном тексте ===
    {
        "name": "Несколько ИНН",
        "text": "ИНН компании 1: 7707083893, ИНН компании 2: 500100732259.",
        "expected_categories": {CategoryEnum.INN_SNILS},
        "forbidden_originals": ["7707083893", "500100732259"],
    },

    # === 20. СНИЛС в разных форматах ===
    {
        "name": "СНИЛС с дефисами и пробелами",
        "text": "СНИЛС: 112-233-445 95 и ещё один: 11223344595.",
        "expected_categories": {CategoryEnum.INN_SNILS},
        "forbidden_originals": ["11223344595"],
    },

    # === 21. MasterCard ===
    {
        "name": "Карта MasterCard",
        "text": "Оплата картой 5500 0000 0000 0004 прошла успешно.",
        "expected_categories": {CategoryEnum.CARD},
        "forbidden_originals": ["5500 0000 0000 0004", "5500000000000004"],
    },

    # === 22. Адрес в предложении ===
    {
        "name": "Адрес внутри предложения",
        "text": "Встреча состоится в городе Москва на Тверской улице, дом 5.",
        "expected_categories": {CategoryEnum.ADDRESS},
        "forbidden_originals": ["Тверской"],
    },
]


def get_sample_names():
    """Возвращает список имён образцов для параметризации тестов."""
    return [s["name"] for s in SAMPLES]
