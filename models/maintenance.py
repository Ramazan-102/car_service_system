
from datetime import datetime, timezone

from beanie import Document
from pydantic import BaseModel, Field


class PartReplacement(BaseModel):
    """Информация о заменённой детали."""

    name: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0)


class Maintenance(Document):
    """Запись о техническом обслуживании автомобиля."""

    vehicle_id: str

    date: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    mileage: int = Field(ge=0)

    service_type: str = Field(
        min_length=1,
        max_length=100
    )

    description: str = ""

    labor_cost: float = Field(ge=0)

    replaced_parts: list[PartReplacement] = Field(
        default_factory=list
    )

    total_cost: float = Field(ge=0)

    class Settings:
        name = "maintenance"


class MaintenanceCreate(BaseModel):
    """Данные для создания записи об обслуживании."""

    vehicle_id: str

    date: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    mileage: int = Field(ge=0)

    service_type: str = Field(
        min_length=1,
        max_length=100
    )

    description: str = ""

    labor_cost: float = Field(ge=0)

    replaced_parts: list[PartReplacement] = Field(
        default_factory=list
    )


class MaintenanceUpdate(BaseModel):
    """Данные для изменения записи об обслуживании."""

    date: datetime | None = None

    mileage: int | None = Field(
        default=None,
        ge=0
    )

    service_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    description: str | None = None

    labor_cost: float | None = Field(
        default=None,
        ge=0
    )

    replaced_parts: list[PartReplacement] | None = None
