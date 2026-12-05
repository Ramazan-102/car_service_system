from datetime import datetime, timezone

from beanie import Document
from pydantic import BaseModel, Field


class Refueling(Document):
    """Запись о заправке автомобиля."""

    vehicle_id: str

    date: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    mileage: int = Field(ge=0)
    liters: float = Field(gt=0)
    price_per_liter: float = Field(gt=0)
    total_cost: float = Field(ge=0)
    is_full_tank: bool = False

    class Settings:
        name = "refuelings"


class RefuelingCreate(BaseModel):
    """Данные для создания заправки."""

    vehicle_id: str
    date: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    mileage: int = Field(ge=0)
    liters: float = Field(gt=0)
    price_per_liter: float = Field(gt=0)
    is_full_tank: bool = False


class RefuelingUpdate(BaseModel):
    """Данные для изменения заправки."""

    date: datetime | None = None
    mileage: int | None = Field(default=None, ge=0)
    liters: float | None = Field(default=None, gt=0)
    price_per_liter: float | None = Field(default=None, gt=0)
    is_full_tank: bool | None = None