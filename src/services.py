import json

import pandas as pd

from src.utils import convert_to_json, filter_transactions, load_operation_xlsx


def search_transactions(df: pd.DataFrame, search_query: str) -> str:
    """
    Функция для поиска транзакций по запросу.
    Возвращает JSON с транзакциями, содержащими запрос в описании или категории.
    """

    # Фильтруем транзакции
    filtered_df = filter_transactions(df, search_query)

    # Конвертируем в JSON
    json_result = convert_to_json(filtered_df)

    return json_result


if __name__ == "__main__":

    df = load_operation_xlsx()

    # Пример 1: Поиск по категории
    print("Пример 1: Поиск по категории 'Супермаркеты'")
    result = search_transactions(df, "Супермаркеты")
    print(f"Найдено транзакций: {len(json.loads(result))}")

    # Пример 2: Поиск по описанию
    print("\nПример 2: Поиск по описанию 'Магнит'")
    result = search_transactions(df, "Магнит")
    print(f"Найдено транзакций: {len(json.loads(result))}")

    # Пример 3: Поиск по частичному совпадению
    print("\nПример 3: Поиск по запросу 'такси'")
    result = search_transactions(df, "такси")
    print(f"Найдено транзакций: {len(json.loads(result))}")

    # Пример 4: Поиск, который не найдет результатов
    print("\nПример 4: Поиск несуществующего запроса")
    result = search_transactions(df, "несуществующийзапрос")
    print(f"Найдено транзакций: {len(json.loads(result))}")
