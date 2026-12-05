from beanie import Document
from pydantic import BaseModel, Field, field_validator
from pymongo import ASCENDING, IndexModel


def validate_vin_value(value: str) -> str:
    """Проверяет и нормализует VIN автомобиля."""
    value = value.strip().upper()

    if len(value) != 17:
        raise ValueError("VIN должен содержать ровно 17 символов")

    if any(char in value for char in "IOQ"):
        raise ValueError("VIN не должен содержать буквы I, O и Q")

    if not value.isalnum():
        raise ValueError("VIN должен содержать только буквы и цифры")

    return value


class Vehicle(Document):
    """Модель автомобиля для хранения в MongoDB."""

    brand: str = Field(min_length=1, max_length=50)
    model: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1886, le=2100)
    vin: str = Field(min_length=17, max_length=17)
    plate_number: str = Field(min_length=1, max_length=20)
    engine_type: str = Field(min_length=1, max_length=50)
    fuel_type: str = Field(min_length=1, max_length=50)
    mileage: int = Field(ge=0)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value):
        return validate_vin_value(value)

    class Settings:
        name = "vehicles"
        indexes = [
            IndexModel([("vin", ASCENDING)], unique=True)
        ]


class VehicleCreate(BaseModel):
    """Данные для добавления автомобиля."""

    brand: str = Field(min_length=1, max_length=50)
    model: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1886, le=2100)
    vin: str = Field(min_length=17, max_length=17)
    plate_number: str = Field(min_length=1, max_length=20)
    engine_type: str = Field(min_length=1, max_length=50)
    fuel_type: str = Field(min_length=1, max_length=50)
    mileage: int = Field(ge=0)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value):
        return validate_vin_value(value)


class VehicleUpdate(BaseModel):
    """Данные для изменения автомобиля."""

    brand: str | None = Field(default=None, min_length=1, max_length=50)
    model: str | None = Field(default=None, min_length=1, max_length=50)
    year: int | None = Field(default=None, ge=1886, le=2100)
    vin: str | None = Field(default=None, min_length=17, max_length=17)
    plate_number: str | None = Field(default=None, min_length=1, max_length=20)
    engine_type: str | None = Field(default=None, min_length=1, max_length=50)
    fuel_type: str | None = Field(default=None, min_length=1, max_length=50)
    mileage: int | None = Field(default=None, ge=0)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value):
        if value is None:
            return value
        return validate_vin_value(value)