import json
import logging
import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import pandas as pd
import requests
from dotenv import load_dotenv

logger = logging.getLogger("utils")
logger.setLevel(logging.DEBUG)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(os.path.dirname(BASE_DIR), "logs")

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

LOG_FILE_PATH = os.path.join(LOG_DIR, "utils.log")


file_handler = logging.FileHandler(LOG_FILE_PATH, mode="w", encoding="utf-8")
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# Константы для интервалов
INTERVALS = {"W": "week", "M": "month", "Y": "year", "ALL": "all"}


def load_user_settings(user_settings_json: str = "user_settings.json") -> Dict[str, Any]:
    """Загружает настройки пользователя из user_settings.json"""
    logger.info(f"Попытка чтения файла: {user_settings_json}")

    # Стандартные настройки по умолчанию
    default_settings: Dict[str, Any] = {
        "user_currencies": ["USD", "EUR"],
        "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"],
    }

    try:
        file_path = os.path.join("..", user_settings_json)
        with open(file_path, "r", encoding="utf-8") as f:
            settings = json.load(f)
            logger.debug(f"Успешно загружены записи из {user_settings_json}")

            # Убедимся, что обязательные ключи существуют
            result = default_settings.copy()
            result.update(settings)

            return result

    except FileNotFoundError:
        logger.warning(f"Файл {user_settings_json} не найден. Используются настройки по умолчанию.")
        return default_settings.copy()
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка парсинга JSON в файле {user_settings_json}: {e}")
        return default_settings.copy()
    except Exception as e:
        logger.error(f"Ошибка при чтении файла {user_settings_json}: {e}")
        return default_settings.copy()


def load_operation_xlsx(file_xlsx: str = "operations.xlsx") -> pd.DataFrame:
    """Загружает транзакции из файла operations.xlsx"""
    logger.info(f"Попытка чтения файла: {file_xlsx}")
    try:
        df = pd.read_excel(os.path.join("..", "data", file_xlsx), sheet_name="Отчет по операциям")
        logger.debug(f"Успешно загружено {len(df)} записей.")
        return df
    except FileNotFoundError:
        logger.error(f"Ошибка: Файл {file_xlsx} не найден")
        return pd.DataFrame()
    except Exception as e:
        logger.error(f"Ошибка при чтении файла: {file_xlsx}: {e}")
        return pd.DataFrame()


def filter_operation_by_date(df: pd.DataFrame, date: Optional[str] = None, interval: str = "M") -> pd.DataFrame:
    """Фильтрует данные по дате и интервалу"""
    if df.empty:
        logger.warning("Входной DataFrame пустой. Возвращаем пустой результат.")
        return pd.DataFrame()

    # Создаем копию для безопасной модификации
    df_copy = df.copy()

    # Преобразуем дату операции в datetime
    df_copy["Дата операции"] = pd.to_datetime(df_copy["Дата операции"], dayfirst=True, errors="coerce").copy()

    # Удаляем строки с некорректными датами
    df_copy = df_copy.dropna(subset=["Дата операции"])

    # Целевая дата
    if date:
        try:
            target_date = datetime.strptime(date, "%d.%m.%Y")
            logger.debug(f"Используется переданная дата: {date}")
        except ValueError:
            logger.error(f"Ошибка формата даты: '{date}'. Ожидается DD.MM.YYYY")
            return pd.DataFrame()
    else:
        target_date = datetime.now()
        logger.debug(f"Используется текущая дата: {target_date.strftime('%d.%m.%Y')}")

    filter_condition = None
    log_msg = ""

    if interval == "ALL":
        # Все данные до указанной даты включительно
        filter_condition = df_copy["Дата операции"] <= target_date
        log_msg = f"за все время до {target_date.date()}"

    elif interval == "Y":
        # Год, на который приходится дата
        start_date = datetime(target_date.year, 1, 1)
        end_date = target_date
        filter_condition = (df_copy["Дата операции"] >= start_date) & (df_copy["Дата операции"] <= end_date)
        log_msg = f"за {target_date.year} год"

    elif interval == "M":
        # Месяц, на который приходится дата
        start_date = datetime(target_date.year, target_date.month, 1)
        end_date = target_date
        filter_condition = (df_copy["Дата операции"] >= start_date) & (df_copy["Дата операции"] <= end_date)
        log_msg = f"за {target_date.strftime('%B %Y')}"

    elif interval == "W":
        # Неделя, на которую приходится дата
        start_date = target_date - timedelta(days=target_date.weekday())
        end_date = target_date
        filter_condition = (df_copy["Дата операции"] >= start_date) & (df_copy["Дата операции"] <= end_date)
        log_msg = f"за неделю с {start_date.date()} по {end_date.date()}"

    else:
        # Этот блок никогда не выполнится из-за Literal типа,
        # но оставляем для дополнительной безопасности
        logger.error(f"Неизвестный интервал: '{interval}'")
        return pd.DataFrame()

    filtered_df = df_copy[filter_condition].copy()

    logger.info(f"Фильтрация транзакций {log_msg}. Результат: {len(filtered_df)} строк.")

    return filtered_df


def filter_expenses(df: pd.DataFrame) -> dict:
    """Фильтр, группировка расходов по категориям и сортировка по убыванию"""
    if df.empty:
        logger.warning("Входной DataFrame пустой. Возвращаем пустой результат.")
        return {"total_amount": 0, "main": [], "transfers_and_cash": []}

    # Фильтруем расходы (отрицательные суммы)
    logger.info("Фильтрация расходов (отрицательные суммы операции)")
    expenses_df = df[df["Сумма операции"] < 0].copy()
    logger.debug(f"Найдено {len(expenses_df)} транзакций с расходами")

    if len(expenses_df) == 0:
        logger.info("Нет транзакций с расходами. Возвращаем пустой результат.")
        return {"total_amount": 0, "main": [], "transfers_and_cash": []}

    # Общая сумма расходов
    total_expenses = abs(expenses_df["Сумма операции"].sum())
    logger.debug(f"Общая сумма расходов: {total_expenses:.2f}")

    # Группируем по категориям для основных расходов (кроме категорий "Наличные" и "Переводы")
    if "Категория" not in expenses_df.columns:
        logger.error("В DataFrame отсутствует колонка 'Категория'. Возвращаем результат без категорий.")
        return {"total_amount": round(total_expenses), "main": [], "transfers_and_cash": []}

    logger.info("Фильтрация основных категорий (исключая 'Наличные', 'Переводы')")
    main_categories_df = expenses_df[~expenses_df["Категория"].isin(["Наличные", "Переводы"])].copy()
    logger.debug(f"Основных транзакций (без переводов/наличных): {len(main_categories_df)}")

    if len(main_categories_df) > 0:

        logger.info("Группировка основных категорий по сумме расходов")
        main_categories = main_categories_df.groupby("Категория")["Сумма операции"].sum()
        main_categories = abs(main_categories).sort_values(ascending=False)
        logger.debug(f"Сгруппировано {len(main_categories)} основных категорий:")

        # Выбираем 7 категорий с наибольшими тратами, остальные объединяем в "Остальное"
        top_categories = []
        other_amount = 0

        logger.info("Выбор топ-7 категорий, остальные - в 'Остальное'")
        for i, (category, amount) in enumerate(main_categories.items()):
            if i < 7:
                top_categories.append({"category": str(category), "amount": round(abs(amount))})
            else:
                other_amount += abs(amount)

        if other_amount > 0:
            top_categories.append({"category": "Остальное", "amount": round(other_amount)})
    else:
        top_categories = []
        logger.info("Нет основных категорий расходов")

    # Переводы и наличные
    logger.info("Обработка категорий 'Наличные' и 'Переводы'")
    transfers_cash_df = expenses_df[expenses_df["Категория"].isin(["Наличные", "Переводы"])].copy()
    logger.debug(f"Транзакций переводов/наличных: {len(transfers_cash_df)}")

    if len(transfers_cash_df) > 0:
        logger.info("Группировка переводов и наличных по сумме расходов")
        transfers_cash = transfers_cash_df.groupby("Категория")["Сумма операции"].sum()
        transfers_cash = abs(transfers_cash).sort_values(ascending=False)

        transfers_cash_list = [
            {"category": str(category), "amount": round(abs(amount))} for category, amount in transfers_cash.items()
        ]
    else:
        transfers_cash_list = []
        logger.debug("Нет транзакций в категориях 'Наличные' или 'Переводы'")

    logger.info("Фильтрация расходов завершена")

    return {"total_amount": round(total_expenses), "main": top_categories, "transfers_and_cash": transfers_cash_list}


def filter_income(df: pd.DataFrame) -> dict:
    """Фильтрует и сортирует поступления по убыванию"""
    logger.info("Начало фильтрации поступлений")

    if df.empty or "Категория" not in df.columns:
        logger.warning("Входной DataFrame пустой. Возвращаем пустой результат.")
        return {"total_amount": 0, "main": []}

    # Фильтруем поступления
    logger.info("Фильтрация поступлений (положительные суммы операции)")
    income_df = df[df["Сумма операции"] > 0].copy()

    if len(income_df) == 0:
        logger.info("Нет транзакций с поступлениями. Возвращаем пустой результат.")
        return {"total_amount": 0, "main": []}

    # Общая сумма поступлений
    total_income = income_df["Сумма операции"].sum()
    logger.debug(f"Общая сумма поступлений: {total_income:.2f}")

    # Группируем по категориям
    income_by_category = income_df.groupby("Категория")["Сумма операции"].sum()
    income_by_category = income_by_category.sort_values(ascending=False)
    logger.debug("Категории отсортированы по убыванию суммы")

    logger.info("Формирование списка категорий для результата")
    income_list = [
        {"category": str(category), "amount": round(amount)} for category, amount in income_by_category.items()
    ]

    logger.info("Фильтрация поступлений завершена успешно")

    return {"total_amount": round(total_income), "main": income_list}


def get_currency_rates(currencies: list) -> list:
    """Получает текущие курсы валют"""

    logger.info("Запуск получения курса валют")
    logger.debug(f"Получен запрос на курсы валют: {currencies}")

    if not currencies:
        logger.warning("Получен пустой список валют")

    logger.info("Подготовка запроса к API ЦБ РФ")
    url = "https://www.cbr-xml-daily.ru/daily_json.js"

    try:
        logger.info("Отправка HTTP-запроса к API Центробанка")
        response = requests.get(url, timeout=10)

    except requests.exceptions.Timeout:
        logger.error("Таймаут при запросе курсов валют (превышено время ожидания)")

    except requests.exceptions.ConnectionError:
        logger.error("Ошибка соединения при запросе курсов валют")

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка HTTP-запроса: {str(e)}")

    try:
        logger.info("Парсинг JSON-ответа")
        data = response.json()

    except ValueError as e:
        logger.error(f"Ошибка парсинга JSON: {str(e)}")

    rates = []
    logger.info(f"Извлечение курсов для {len(currencies)} валют")
    for currency in currencies:
        logger.debug(f"Обработка валюты: {currency}")
        currency_rate = data["Valute"].get(currency)
        rates.append({"currency": currency, "rate": round(currency_rate["Value"], 2)})

    logger.info(f"Возвращаем {len(rates)} записей о курсах валют")

    return rates


def get_stock_prices(stocks: list) -> list:
    """Получает текущие цены акций"""
    logger.info("Запуск получения цен акций")
    logger.info(f"Получен запрос на курсы акций: {stocks}")

    if not stocks:
        logger.warning("Получен пустой список акций")

    logger.debug("Загрузка переменных окружения")
    load_dotenv()
    api_key = os.getenv("API_KEY")
    prices = []

    for stock in stocks:
        try:
            logger.debug(f"Отправка HTTP-запроса об акциях {stock}")
            url = f"https://financialmodelingprep.com/stable/profile?symbol={stock}&apikey={api_key}"
            response = requests.get(url, timeout=10)

        except requests.exceptions.Timeout:
            logger.error("Таймаут при запросе цен акций (превышено время ожидания)")

        except requests.exceptions.ConnectionError:
            logger.error("Ошибка соединения при запросе цен акций")

        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка HTTP-запроса: {str(e)}")

        try:
            logger.info("Парсинг JSON-ответа")
            result = response.json()

        except ValueError as e:
            logger.error(f"Ошибка парсинга JSON: {str(e)}")

        prices.append({"stock": stock, "price": result[0].get("price")})

    logger.info(f"Возвращаем {len(prices)} записей о ценах акций")

    return prices


def filter_transactions(df: pd.DataFrame, search_query: str) -> pd.DataFrame:
    """Фильтрует транзакции по поисковому запросу в описании или категории."""
    if df.empty:
        logger.warning("DataFrame пустой, фильтрация невозможна")
        return pd.DataFrame()

    try:
        pattern = re.compile(re.escape(search_query), re.IGNORECASE)

        mask = df["Описание"].astype(str).apply(lambda x: bool(pattern.search(x))) | df["Категория"].astype(str).apply(
            lambda x: bool(pattern.search(x))
        )

        filtered_df = df[mask].copy()
        logger.info(f"Найдено {len(filtered_df)} транзакций по запросу '{search_query}'")

        return filtered_df

    except KeyError as e:
        logger.error(f"Отсутствует необходимый столбец в DataFrame: {e}")
        return pd.DataFrame()
    except Exception as e:
        logger.error(f"Ошибка при фильтрации транзакций: {e}")
        return pd.DataFrame()


def convert_to_json(df: pd.DataFrame) -> str:
    """Конвертирует DataFrame в JSON строку."""
    if df.empty:
        logger.info("DataFrame пустой, возвращаем пустой JSON")
        return json.dumps([])

    try:
        # Используем встроенный метод pandas
        json_str = df.to_json(orient="records", force_ascii=False, date_format="iso", default_handler=str)
        # Форматируем для красоты
        data = json.loads(json_str)
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        return json.dumps([], ensure_ascii=False)
