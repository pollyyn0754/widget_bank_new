import logging
import os
from datetime import datetime
from typing import Optional

import pandas as pd

from src.decorators import report_writer

logger = logging.getLogger("reports")
logger.setLevel(logging.DEBUG)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE_DIR, "logs")

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

LOG_FILE_PATH = os.path.join(LOG_DIR, "reports.log")


file_handler = logging.FileHandler(LOG_FILE_PATH, mode="w", encoding="utf-8")
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)


@report_writer()
def spending_by_category(transactions: pd.DataFrame, category: str, date: Optional[str] = None) -> str:
    """Возвращает отчет о тратах по заданной категории за последние три месяца от указанной даты."""
    logger.info(f"Начало формирования отчета по категории: {category}")

    if transactions.empty:
        logger.warning("Входной DataFrame пустой. Возвращаем пустой результат.")
        return "Входной DataFrame пустой. Возвращаем пустой результат."

    # Определяем целевую дату
    if date:
        try:
            end_date_obj = datetime.strptime(date, "%d.%m.%Y")
            logger.debug(f"Используется переданная дата: {date}")
        except ValueError:
            logger.error(f"Ошибка формата даты: '{date}'. Ожидается DD.MM.YYYY")
            return f"Ошибка формата даты: {date}. Ожидается DD.MM.YYYY"
    else:
        end_date_obj = datetime.now()
        logger.debug(f"Используется текущая дата: {end_date_obj.strftime('%d.%m.%Y')}")

    # Вычисляем дату 3 месяца назад
    end_date = datetime(end_date_obj.year, end_date_obj.month, end_date_obj.day)

    if end_date.month > 4:
        start_date = datetime(end_date_obj.year, end_date_obj.month - 2, 1)
    else:
        start_date = datetime(end_date_obj.year - 1, 12 + (end_date.month - 2), 1)
    logger.debug(f"Начальная дата для отчета: {start_date.strftime('%d.%m.%Y')}")

    # Конвертируем даты в DataFrame
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"], format="%d.%m.%Y %H:%M:%S", errors="coerce"
    )

    # Фильтруем по категории и дате
    logger.debug(f"Фильтрация данных по категории '{category}' и датам...")
    filtered_transactions = transactions[
        (transactions["Категория"] == category) &
        (transactions["Дата операции"] >= start_date) &
        (transactions["Дата операции"] <= end_date) &
        (transactions["Сумма операции"] < 0)  # Только траты (отрицательные значения)
    ].copy()
    logger.info(f"Найдено {len(filtered_transactions)} транзакций по категории '{category}'")

    if filtered_transactions.empty:
        logger.warning(f"Нет данных по категории '{category}' за указанный период")
        return (
            f"Нет данных по категории '{category}' за период с "
            f"{start_date.strftime('%d.%m.%Y')} по {end_date.strftime('%d.%m.%Y')}"
        )

    # Сортируем по дате
    filtered_transactions = filtered_transactions.sort_values("Дата операции", ascending=False)

    logger.debug(
        f"Статистика по категории '{category}': "
        f"всего транзакций: {len(filtered_transactions)}"
        f"всего потрачено {abs(filtered_transactions['Сумма операции'].sum()):.2f} RUB"
    )

    # Создаем сводную информацию
    report_str = f"""
    ============================================
    ОТЧЕТ ПО КАТЕГОРИИ: {category}
    Период: {start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}
    ============================================

    Всего транзакций: {len(filtered_transactions)}
    Общая сумма трат: {abs(filtered_transactions['Сумма операции'].sum()):.2f} RUB

    {filtered_transactions[['Дата операции', 'Номер карты', 'Сумма операции', 'Валюта операции', 'Описание']]}
    """

    logger.info(f"Отчет по категории '{category}' успешно сформирован")

    return report_str


# if __name__ == "__main__":
#     # Загружаем данные из файла (предполагается, что файл уже загружен как df)
#     # В вашем случае данные уже передаются как аргумент
#
#     # Пример вызова функции
#     try:
#         # Предположим, что df уже загружен
#         df = load_operation_xlsx()  # Здесь должен быть ваш DataFrame
#
#         # Получаем отчет по категории "Супермаркеты"
#         report = spending_by_category(df, "Супермаркеты", "31.01.2025")
#
#         print(report)
#
#     except Exception as e:
#         print(f"Ошибка при выполнении отчета: {e}")
