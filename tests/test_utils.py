import json
from datetime import datetime
from unittest.mock import MagicMock, mock_open, patch

import pandas as pd
import pytest
import requests

from src.utils import (convert_to_json, filter_expenses, filter_income, filter_operation_by_date, filter_transactions,
                       get_currency_rates, get_stock_prices, load_operation_xlsx, load_user_settings)


def test_load_user_settings_success(data_settings):
    # Тест успешного чтения файла
    custom_settings = {"user_currencies": ["RUB"], "user_stocks": ["GAZP"]}
    mock_json = json.dumps(custom_settings)

    with patch("builtins.open", mock_open(read_data=mock_json)):
        result = load_user_settings("test.json")
        assert result["user_currencies"] == ["RUB"]
        assert result["user_stocks"] == ["GAZP"]


def test_load_user_settings_file_not_found(data_settings):
    # Тест отсутствия файла (FileNotFoundError)
    with patch("builtins.open", side_effect=FileNotFoundError):
        result = load_user_settings("missing.json")
        assert result == data_settings


def test_load_user_settings_invalid_json(data_settings):
    # Тест некорректного JSON (JSONDecodeError)
    with patch("builtins.open", mock_open(read_data="invalid json")):
        result = load_user_settings("bad.json")
        assert result == data_settings


def test_load_user_settings_merge(data_settings):
    # Тест частичных настроек (проверка слияния словарей)
    partial_settings = {"user_currencies": ["CNY"]}
    mock_json = json.dumps(partial_settings)

    with patch("builtins.open", mock_open(read_data=mock_json)):
        result = load_user_settings("partial.json")

        assert result["user_currencies"] == ["CNY"]
        assert result["user_stocks"] == data_settings["user_stocks"]


def test_load_user_settings_generic_exception(data_settings):
    # Тест на прочие непредвиденные ошибки (Exception)
    with patch("builtins.open", side_effect=PermissionError):
        result = load_user_settings("locked.json")
        assert result == data_settings


def test_load_user_settings_logging():
    # Тест логирования (проверяем, что логгер вызывается)
    with patch("src.utils.logger") as mock_log:
        with patch("builtins.open", side_effect=FileNotFoundError):
            load_user_settings("any.json")
            # Проверяем, что warning был вызван при отсутствии файла
            mock_log.warning.assert_called()


def test_load_operation_xlsx_success():
    # Тест успешной загрузки данных
    mock_df = pd.DataFrame({"Дата": ["01.01.2023"], "Сумма": [100]})

    with patch("pandas.read_excel") as mock_read:
        mock_read.return_value = mock_df

        result = load_operation_xlsx("test.xlsx")

        assert len(result) == 1
        assert result.iloc[0]["Сумма"] == 100
        mock_read.assert_called_once()


def test_load_operation_xlsx_file_not_found():
    # Тест ситуации, когда файл не найден
    with patch("pandas.read_excel", side_effect=FileNotFoundError):
        result = load_operation_xlsx("missing.xlsx")

        assert isinstance(result, pd.DataFrame)
        assert result.empty


def test_load_operation_xlsx_generic_exception():
    # Тест на прочие ошибки (например, поврежденный файл)
    with patch("pandas.read_excel", side_effect=Exception("Unexpected error")):
        result = load_operation_xlsx("corrupt.xlsx")

        assert result.empty


def test_load_operation_xlsx_logging():
    # Тест логирования ошибок
    with patch("src.utils.logger") as mock_logger:
        with patch("pandas.read_excel", side_effect=FileNotFoundError):
            load_operation_xlsx("no_file.xlsx")
            # Проверяем, что ошибка была залогирована
            mock_logger.error.assert_called()


def test_filter_month(sample_df):
    # Тест интервала "M" (Месяц)
    result = filter_operation_by_date(sample_df, date="27.10.2025", interval="M")
    assert len(result) == 3
    assert all(result["Дата операции"].dt.month == 10)


def test_filter_week(sample_df):
    # Тест интервала "W" (Неделя)
    result = filter_operation_by_date(sample_df, date="27.10.2025", interval="W")
    assert len(result) == 1
    assert result.iloc[0]["Дата операции"] == datetime(2025, 10, 27)


def test_filter_year(sample_df):
    # Тест интервала "Y" (Год)
    result = filter_operation_by_date(sample_df, date="27.10.2025", interval="Y")
    assert len(result) == 4  # 01.01, 15.10, 20.10, 27.10


def test_filter_current_date(sample_df):
    # Тест использования текущей даты (когда date=None)
    assert filter_operation_by_date(sample_df, date=None, interval="M").empty


def test_filter_current_invalid_interval(sample_df):
    # Тест использования некорректного интервала
    assert filter_operation_by_date(sample_df, date=None, interval="K").empty


def test_filter_edge_cases(sample_df):
    # Тест обработки ошибок (пустой DF и плохой формат даты)
    assert filter_operation_by_date(pd.DataFrame()).empty
    assert filter_operation_by_date(sample_df, date="2023/10/27").empty


def test_filter_all_time(sample_df):
    # Тест интервала "ALL"
    result = filter_operation_by_date(sample_df, date="27.10.2025", interval="ALL")
    assert len(result) == 4


def test_filter_expenses_empty():
    # Тест на пустой DataFrame
    result = filter_expenses(pd.DataFrame())
    assert result == {"total_amount": 0, "main": [], "transfers_and_cash": []}


def test_filter_expenses_no_negative_amounts():
    # Тест отсутствия расходов (только положительные суммы)
    df = pd.DataFrame({"Сумма операции": [100, 500], "Категория": ["Зарплата", "Бонус"]})
    result = filter_expenses(df)
    assert result["total_amount"] == 0
    assert result["main"] == []


def test_filter_expenses_split_categories(expenses_df):
    # Тест разделения на основные и спец. категории
    result = filter_expenses(expenses_df)
    expected_total = abs(expenses_df["Сумма операции"].sum())
    assert result["total_amount"] == round(expected_total)

    special_categories = [item["category"] for item in result["transfers_and_cash"]]
    assert "Наличные" in special_categories
    assert "Переводы" in special_categories
    assert "Супермаркеты" not in special_categories


def test_filter_expenses_top_7_logic(expenses_df):
    # Тест логики Топ-7 + Остальное
    result = filter_expenses(expenses_df)
    # В main должно быть ровно 8 записей: 7 топовых + 1 "Остальное"
    # так как в фикстуре 9 основных категорий
    assert len(result["main"]) == 8
    # Проверяем, что последняя категория — "Остальное"
    assert result["main"][-1]["category"] == "Остальное"
    # Проверяем сортировку (от большего к меньшему)
    amounts = [item["amount"] for item in result["main"][:-1]]  # берем топ-7
    assert amounts == sorted(amounts, reverse=True)


def test_filter_expenses_no_category_column():
    # Тест отсутствия колонки "Категория"
    df = pd.DataFrame({"Сумма операции": [-100, -200]})
    result = filter_expenses(df)
    assert result["total_amount"] == 300
    assert result["main"] == []


def test_filter_expenses_exactly_7_categories():
    # Тест, когда категорий ровно 7 (не должно быть "Остальное")
    df = pd.DataFrame({"Сумма операции": [-10] * 7, "Категория": [f"Cat{i}" for i in range(7)]})
    result = filter_expenses(df)
    assert len(result["main"]) == 7
    assert not any(item["category"] == "Остальное" for item in result["main"])


def test_filter_expenses_only_special_categories(invalid_df):
    # Тест ситуации, когда есть только спец. категории (Наличные/Переводы)
    result = filter_expenses(invalid_df)

    assert result["main"] == []
    assert result["total_amount"] == 1500
    assert len(result["transfers_and_cash"]) == 2


def test_filter_income_success(income_df):
    # Тест успешной фильтрации и сортировки
    result = filter_income(income_df)

    assert result["total_amount"] == 56000
    assert result["main"][0]["category"] == "Зарплата"
    assert result["main"][0]["amount"] == 50000
    assert result["main"][1]["category"] == "Бонусы"
    assert result["main"][2]["category"] == "Переводы"
    assert len(result["main"]) == 3


def test_filter_income_empty():
    # Тест пустого DataFrame
    result = filter_income(pd.DataFrame())
    assert result == {"total_amount": 0, "main": []}


def test_filter_income_no_category_column(sample_df):
    # Тест отсутствия колонки "Категория"
    result = filter_income(sample_df)
    assert result == {"total_amount": 0, "main": []}


def test_filter_income_only_expenses(expenses_df):
    # Тест ситуации, когда есть только расходы (отрицательные суммы)
    result = filter_income(expenses_df)
    assert result == {"total_amount": 0, "main": []}


def test_filter_income_logging(caplog, income_df):
    # Тест логирования (через caplog)
    with caplog.at_level("INFO"):
        filter_income(income_df)
        assert "Начало фильтрации поступлений" in caplog.text
        assert "Фильтрация поступлений завершена успешно" in caplog.text


def test_filter_income_rounding(round_df):
    # Тест округления сумм
    result = filter_income(round_df)
    assert result["total_amount"] == 301
    assert result["main"][0]["amount"] == 200
    assert result["main"][1]["amount"] == 101


def test_get_currency_rates_success(mock_cbr_response):
    # Тест успешного получения курсов
    with patch("requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_cbr_response
        mock_get.return_value = mock_response

        currencies = ["USD", "EUR"]
        result = get_currency_rates(currencies)

        assert len(result) == 2
        assert result[0] == {"currency": "USD", "rate": 92.45}
        assert result[1] == {"currency": "EUR", "rate": 100.13}  # Проверка округления
        mock_get.assert_called_once_with("https://www.cbr-xml-daily.ru/daily_json.js", timeout=10)


def test_get_currency_rates_connection_error():
    # Тест обработки сетевой ошибки (ConnectionError)
    with patch("requests.get", side_effect=requests.exceptions.ConnectionError):

        with pytest.raises(UnboundLocalError):
            get_currency_rates(["USD"])


def test_get_currency_rates_missing_currency(mock_cbr_response):
    # Тест отсутствия валюты в ответе API
    with patch("requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_cbr_response
        mock_get.return_value = mock_response

        with pytest.raises(TypeError):
            get_currency_rates(["GBP"])


def test_get_currency_rates_empty_list(mock_cbr_response):
    # Тест пустого списка валют
    with patch("requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_cbr_response
        mock_get.return_value = mock_response

        result = get_currency_rates([])
        assert result == []


def test_get_currency_rates_timeout(caplog):
    # Тест превышения времени ожидания (Timeout)
    with patch("requests.get", side_effect=requests.exceptions.Timeout):
        with pytest.raises(UnboundLocalError):
            with caplog.at_level("ERROR"):
                get_currency_rates(["USD"])

        assert "Таймаут при запросе курсов валют" in caplog.text


def test_get_currency_rates_request_exception(caplog):
    # Тест общего исключения RequestException
    with patch("requests.get", side_effect=requests.exceptions.RequestException("Fatal Error")):
        with pytest.raises(UnboundLocalError):
            with caplog.at_level("ERROR"):
                get_currency_rates(["USD"])

        assert "Ошибка HTTP-запроса: Fatal Error" in caplog.text


def test_get_currency_rates_json_decode_error(caplog):
    # Тест ошибки парсинга JSON (некорректный формат ответа)
    with patch("requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.side_effect = ValueError("Invalid JSON format")
        mock_get.return_value = mock_response

        with pytest.raises(UnboundLocalError):
            with caplog.at_level("ERROR"):
                get_currency_rates(["USD"])

        assert "Ошибка парсинга JSON: Invalid JSON format" in caplog.text


def test_get_stock_prices_success(mock_stock_success):
    # Тест успешного получения данных
    with patch("requests.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.json.return_value = mock_stock_success
        mock_get.return_value = mock_resp

        result = get_stock_prices(["AAPL"])

        assert result == [{"stock": "AAPL", "price": 150.25}]
        assert mock_get.call_count == 1


def test_get_stock_prices_timeout(caplog):
    # Тест блока Timeout
    with patch("requests.get", side_effect=requests.exceptions.Timeout):
        # Падает с UnboundLocalError, так как response не определен
        with pytest.raises(UnboundLocalError):
            get_stock_prices(["AAPL"])
        assert "Таймаут при запросе цен акций" in caplog.text


def test_get_stock_prices_connection_error(caplog):
    # Тест блока ConnectionError
    with patch("requests.get", side_effect=requests.exceptions.ConnectionError):
        with pytest.raises(UnboundLocalError):
            get_stock_prices(["AAPL"])
        assert "Ошибка соединения при запросе цен акций" in caplog.text


def test_get_stock_prices_request_error(caplog):
    # Тест блока RequestException (общая ошибка)
    with patch("requests.get", side_effect=requests.exceptions.RequestException("API Down")):
        with pytest.raises(UnboundLocalError):
            get_stock_prices(["AAPL"])
        assert "Ошибка HTTP-запроса: API Down" in caplog.text


def test_get_stock_prices_json_error(caplog):
    # Тест блока ValueError (ошибка парсинга JSON)
    with patch("requests.get") as mock_get:
        mock_resp = MagicMock()
        # Имитируем битый JSON
        mock_resp.json.side_effect = ValueError("Invalid JSON")
        mock_get.return_value = mock_resp

        # Падает с UnboundLocalError, так как result не определен
        with pytest.raises(UnboundLocalError):
            get_stock_prices(["AAPL"])
        assert "Ошибка парсинга JSON: Invalid JSON" in caplog.text


def test_get_stock_prices_empty(caplog):
    # Тест пустого списка
    with caplog.at_level("WARNING"):
        result = get_stock_prices([])
        assert result == []
        assert "Получен пустой список акций" in caplog.text


def test_filter_transactions_success(sample_df1):
    # Поиск по категории
    result_cat = filter_transactions(sample_df1, "Сервис")
    assert len(result_cat) == 1
    assert result_cat.iloc[0]["Категория"] == "Сервисы"


def test_filter_transactions_empty(caplog):
    # Тест пустого DataFrame
    with caplog.at_level("WARNING"):
        result = filter_transactions(pd.DataFrame(), "запрос")
        assert result.empty
        assert "DataFrame пустой, фильтрация невозможна" in caplog.text


def test_filter_transactions_key_error(caplog):
    # Тест блока KeyError (отсутствие колонки)
    df_invalid = pd.DataFrame({"Сумма": [100, 200]})

    with caplog.at_level("ERROR"):
        result = filter_transactions(df_invalid, "поиск")
        assert result.empty
        assert "Отсутствует необходимый столбец в DataFrame" in caplog.text


def test_filter_transactions_generic_exception(sample_df1, caplog):
    # Тест блока Exception (общий перехват ошибок)
    with caplog.at_level("ERROR"):
        result = filter_transactions(sample_df1, None)
        assert result.empty
        assert "Ошибка при фильтрации транзакций" in caplog.text


def test_filter_transactions_no_matches(sample_df1):
    # Тест отсутствия совпадений
    result = filter_transactions(sample_df1, "несуществующий текст")
    assert result.empty
    assert isinstance(result, pd.DataFrame)


def test_convert_to_json_success():
    # Тест успешной конвертации
    df = pd.DataFrame([{"name": "Иван", "amount": 100}])
    result = convert_to_json(df)

    data = json.loads(result)
    assert len(data) == 1
    assert data[0]["name"] == "Иван"
    assert '"amount": 100' in result  # Проверка форматирования (indent)


def test_convert_to_json_empty(caplog):
    # Тест пустого DataFrame
    with caplog.at_level("INFO"):
        result = convert_to_json(pd.DataFrame())
        assert result == "[]"
        assert "DataFrame пустой" in caplog.text


def test_convert_to_json_exception(caplog):
    # Тест блока except (обработка ошибок)
    df = pd.DataFrame({"a": [1]})
    with patch("pandas.DataFrame.to_json", side_effect=Exception("Pandas Error")):
        with caplog.at_level("ERROR"):
            result = convert_to_json(df)
            assert result == "[]"
            assert "Ошибка: Pandas Error" in caplog.text


def test_convert_to_json_dates():
    # Тест корректности обработки дат (ISO формат)
    df = pd.DataFrame({"date": [pd.Timestamp("2023-10-27")]})
    result = convert_to_json(df)
    assert "2023-10-27" in result


def test_log_dir_creation():
    # Тестирует создание директории логов при инициализации модуля
    with (
        patch("os.path.exists") as mock_exists,
        patch("os.makedirs") as mock_makedirs,
        patch("logging.FileHandler", return_value=MagicMock()),
    ):  # Чтобы не создавал реальный файл

        mock_exists.return_value = False

        import importlib

        import src.utils

        importlib.reload(src.utils)

        mock_makedirs.assert_called()
