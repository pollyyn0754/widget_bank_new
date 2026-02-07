import json
from typing import Optional

import pandas as pd

from src.utils import (filter_expenses, filter_income, filter_operation_by_date, get_currency_rates, get_stock_prices,
                       load_operation_xlsx, load_user_settings)


def post_events(transactions: pd.DataFrame, target_date_str: Optional[str], interval: str = "M") -> str:
    """Главная функция, возвращающая финансовый отчет в формате JSON"""
    try:

        if transactions.empty:
            return json.dumps({"error": "Нет данных для анализа."}, ensure_ascii=False, indent=2)

        # Фильтруем данные по дате
        filtered_df = filter_operation_by_date(transactions, target_date_str, interval)

        if filtered_df.empty:
            return json.dumps(
                {"error": f"Нет данных за указанный период: {target_date_str}, интервал: {interval}"},
                ensure_ascii=False,
                indent=2,
            )

        # Анализируем расходы
        expenses_data = filter_expenses(filtered_df)

        # Анализируем поступления
        income_data = filter_income(filtered_df)

        # Загружаем настройки пользователя
        settings = load_user_settings()

        # Получаем списки с проверкой типов
        user_currencies = settings.get("user_currencies", [])
        user_stocks = settings.get("user_stocks", [])

        # Убеждаемся, что это списки
        if not isinstance(user_currencies, list):
            user_currencies = []
        if not isinstance(user_stocks, list):
            user_stocks = []

        # Получаем курсы валют
        currency_rates = get_currency_rates(user_currencies)

        # Получаем цены акций
        stock_prices = get_stock_prices(user_stocks)

        # Формируем итоговый JSON
        result = {
            "expenses": expenses_data,
            "income": income_data,
            "currency_rates": currency_rates,
            "stock_prices": stock_prices,
        }

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps({"error": f"Произошла ошибка при обработке данных: {str(e)}"}, ensure_ascii=False, indent=2)


# Пример использования функции
if __name__ == "__main__":

    transactions = load_operation_xlsx()
    # Пример 1: Месячный отчет за декабрь 2021
    report1 = post_events(transactions, "31.12.2025", "M")
    print("Месячный отчет за декабрь 2021:")
    print(report1)

    # Пример 2: Годовой отчет за 2021
    report2 = post_events(transactions, "31.12.2025", "Y")
    print("\n\nГодовой отчет за 2021:")
    print(report2[:500] + "...")  # Показать только начало

    # Пример 3: Недельный отчет
    report3 = post_events(transactions, "24.12.2025", "W")
    print("\n\nНедельный отчет на неделю 24.12.2021:")
    print(report3[:500] + "...")

    # Пример 4: Все данные до указанной даты
    report4 = post_events(transactions, "31.12.2025", "ALL")
    print("\n\nВсе данные до 31.12.2021:")
    print(report4[:500] + "...")

    # Сохранение отчета в файл
    with open("financial_report.json", "a", encoding="utf-8") as f:
        f.write(report1)
