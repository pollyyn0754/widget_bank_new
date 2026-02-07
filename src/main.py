import json

from src.reports import spending_by_category
from src.services import search_transactions
from src.utils import load_operation_xlsx
from src.views import post_events

# Пример использования функции
if __name__ == "__main__":

    # Загружает транзакции из XLSX-файла (по умолчанию operations.xlsx)
    transactions = load_operation_xlsx()

    # Пример 1.
    # Страница События (дата - 24.12.2025, интервал - неделя)
    json_answer_events = post_events(transactions, "24.12.2025", "W")
    print("отчет за текущую неделю:")
    print(json_answer_events)
    # Поиск по категории Супермаркеты
    print("Поиск по описанию 'Супермаркеты'")
    json_answer_services = search_transactions(
        transactions,
        "Супермаркеты",
    )
    print(f"Найдено транзакций: {len(json.loads(json_answer_services))}")

    print("Отчет о тратах за последние три месяца от 24.12.2025")
    report1 = spending_by_category(transactions, "Супермаркеты", "24.12.2025")
    print(report1)

    # Пример 2.
    # Страница События (по умолчанию: дата - сегодняшнее число, интервал - месяц)
    json_answer_events = post_events(transactions, None)
    print(" отчет за текущий месяц:")
    print(json_answer_events)
    # Поиск по описанию Магнит
    print("Поиск по описанию 'Магнит'")
    json_answer_services = search_transactions(
        transactions,
        "Магнит",
    )
    print(f"Найдено транзакций: {len(json.loads(json_answer_services))}")
    print("Отчет о тратах за последние три месяца от сегодняшней даты")
    report2 = spending_by_category(transactions, "Аптеки")
    print(report2)
