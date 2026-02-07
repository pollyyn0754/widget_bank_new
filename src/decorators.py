import logging
import os
from datetime import datetime
from functools import wraps
from typing import Any, Callable

logger = logging.getLogger("decorators")
logger.setLevel(logging.DEBUG)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(os.path.dirname(BASE_DIR), "logs")

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

LOG_FILE_PATH = os.path.join(LOG_DIR, "decorators.log")


file_handler = logging.FileHandler(LOG_FILE_PATH, mode="w", encoding="utf-8")
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)


def report_writer(output_dir: str = "./reports") -> Callable:
    """Декоратор для записи результатов функций-отчетов в файл."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Выполняем функцию и получаем результат
            logger.info(f"Выполнение функции {func.__name__} с аргументами: args={args}, kwargs={kwargs}")
            result = func(*args, **kwargs)

            # Создаем имя файла на основе имени функции и текущей даты
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{func.__name__}_{timestamp}.txt"

            # Полный путь к файлу
            filepath = os.path.join("..", "reports", filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)

            try:
                # Записываем результат в файл
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(str(result))
                logger.info(f"Отчет успешно сохранен в файл: {filepath}")

            except Exception as e:
                logger.error(f"Ошибка при записи отчета в файл {filepath}: {e}")

            return result

        return wrapper

    return decorator
