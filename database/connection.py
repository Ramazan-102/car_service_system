
import os

from dotenv import load_dotenv
from pymongo import AsyncMongoClient

# Загружаем настройки из .env
load_dotenv()

# Получаем параметры подключения
MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME")

# Создаём клиент MongoDB
client = AsyncMongoClient(MONGODB_URL)

# Выбираем базу данных
database = client[DATABASE_NAME]


async def connect_to_mongo():
    """Проверяет подключение к MongoDB."""
    await client.admin.command("ping")
    print("Успешное подключение к MongoDB!")


async def close_mongo_connection():
    """Закрывает подключение к MongoDB."""
    await client.close()
    print("Соединение с MongoDB закрыто.")
