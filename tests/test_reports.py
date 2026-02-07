from unittest.mock import MagicMock, patch

import pandas as pd

from src.reports import spending_by_category


def test_spending_by_category_success(sample_transactions):
    result = spending_by_category(sample_transactions, "Супермаркеты")
    assert "01.12.2025" in result


def test_spending_by_category_year_transition(sample_transactions):
    # Тест логики "3 месяца назад" для начала года (переход через год)
    result = spending_by_category(sample_transactions, "Супермаркеты", "01.02.2025")
    assert "01.12.2024" in result


def test_spending_by_category_invalid_date(sample_transactions):
    # Тест ошибки формата даты
    result = spending_by_category(sample_transactions, "Супермаркеты", "2025-10-27")
    assert "Ошибка формата даты" in result


def test_spending_by_category_empty_df():
    # Тест пустого DataFrame
    result = spending_by_category(pd.DataFrame(), "Еда")
    assert "Входной DataFrame пустой" in result


def test_spending_by_category_no_data(sample_transactions):
    # Тест отсутствия данных за период
    result = spending_by_category(sample_transactions, "Аптеки", "27.10.2025")
    assert "Нет данных по категории 'Аптеки'" in result


def test_log_dir_reports_creation():
    # Тестирует создание директории логов при инициализации модуля
    with (
        patch("os.path.exists") as mock_exists,
        patch("os.makedirs") as mock_makedirs,
        patch("logging.FileHandler", return_value=MagicMock()),
    ):  # Чтобы не создавал реальный файл

        mock_exists.return_value = False

        import importlib

        import src.reports

        importlib.reload(src.reports)

        mock_makedirs.assert_called()
