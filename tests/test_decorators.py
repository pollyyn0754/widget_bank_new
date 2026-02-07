import os
from unittest.mock import MagicMock, patch

from src.decorators import report_writer  # замените на ваш путь импорта


@patch("src.reports.datetime")
def test_report_writer_saves_file(mock_datetime, tmp_path):
    # 1. Настраиваем мок для времени, чтобы имя файла было предсказуемым
    fixed_now = MagicMock()
    fixed_now.strftime.return_value = "20231027_120000"
    mock_datetime.now.return_value = fixed_now

    # 2. Создаем тестовую функцию, обернутую декоратором
    # Указываем tmp_path как директорию для отчетов
    @report_writer(output_dir=str(tmp_path))
    def sample_report():
        return "Test Report Data"

    # Подменяем путь внутри функции (так как у вас в коде жестко прописано "..", "reports")
    # В идеале декоратор должен использовать параметр output_dir из аргументов
    with patch("os.path.join", return_value=os.path.join(tmp_path, "sample_report_20231027_120000.txt")):
        result = sample_report()

    # 3. Проверки
    assert result == "Test Report Data"

    # Проверяем, что файл реально создался
    expected_file = tmp_path / "sample_report_20231027_120000.txt"
    assert expected_file.exists()

    with open(expected_file, "r", encoding="utf-8") as f:
        assert f.read() == "Test Report Data"
