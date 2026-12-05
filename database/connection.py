
import os

from dotenv import load_dotenv
from pymongo import AsyncMongoClient
from beanie import init_beanie

from models.vehicle import Vehicle
from models.refueling import Refueling
from models.maintenance import Maintenance
from models.reminder import Reminder


# Загружаем настройки из .env
load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME")

# Проверяем наличие настроек
if not MONGODB_URL:
    raise ValueError("Не задан MONGODB_URL в файле .env")

if not DATABASE_NAME:
    raise ValueError("Не задан DATABASE_NAME в файле .env")


# Создаём асинхронный клиент MongoDB
client = AsyncMongoClient(MONGODB_URL)

# Выбираем базу данных
database = client[DATABASE_NAME]


async def connect_to_mongo():
    """Подключается к MongoDB и регистрирует модели Beanie."""

    # Проверяем соединение
    await client.admin.command("ping")

    # Инициализируем Beanie
    await init_beanie(
        database=database,
        document_models=[
            Vehicle,
            Refueling,
            Maintenance,
            Reminder
        ]
    )

    print("Успешное подключение к MongoDB!")
    print("Модель Vehicle зарегистрирована в Beanie.")


async def close_mongo_connection():
    """Закрывает соединение с MongoDB."""

    await client.close()
    print("Соединение с MongoDB закрыто.")
