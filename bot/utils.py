import re

CITIES = {
    "москва": "MOW",
    "мск": "MOW",
    "moscow": "MOW",
    "санкт-петербург": "LED",
    "санкт петербург": "LED",
    "спб": "LED",
    "питер": "LED",
    "петербург": "LED",
}


def get_iata_code(user_input: str | None) -> str | None:
    """Ищет IATA-код по введенному тексту. Возвращает None, если не нашел."""
    if not user_input:
        return None

    text = user_input.lower().strip()

    # Сначала проверяем точное совпадение
    if text in CITIES:
        return CITIES[text]

    # Поиск по границам слов (чтобы «Омск» не определялся как «мск»)
    for city_name, code in CITIES.items():
        if re.search(rf"\b{re.escape(city_name)}\b", text):
            return code

    return None
