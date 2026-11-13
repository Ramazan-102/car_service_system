
from contextlib import asynccontextmanager

from fastapi import FastAPI

from database.connection import (
    connect_to_mongo,
    close_mongo_connection
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Выполняется при запуске приложения
    await connect_to_mongo()

    yield

    # Выполняется при остановке приложения
    await close_mongo_connection()


app = FastAPI(
    title="Car Service System",
    description="Информационная система учёта и обслуживания личного автомобиля",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
async def home():
    return {
        "message": "Car Service System работает!",
        "database": "MongoDB",
        "status": "success"
    }


@app.get("/health")
async def health():
    return {
        "status": "Приложение работает"
    }
