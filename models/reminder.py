
from datetime import datetime, timezone
from typing import Literal

from beanie import Document
from pydantic import BaseModel, Field


ReminderType = Literal[
    "maintenance",
    "oil_change",
    "insurance",
    "inspection",
    "other"
]


class Reminder(Document):
    vehicle_id: str

    title: str = Field(min_length=1, max_length=150)
    description: str = ""

    reminder_type: ReminderType

    due_date: datetime | None = None
    due_mileage: int | None = Field(default=None, ge=0)

    is_completed: bool = False

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    class Settings:
        name = "reminders"


class ReminderCreate(BaseModel):
    vehicle_id: str

    title: str = Field(min_length=1, max_length=150)
    description: str = ""

    reminder_type: ReminderType

    due_date: datetime | None = None
    due_mileage: int | None = Field(default=None, ge=0)


class ReminderUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None

    reminder_type: ReminderType | None = None

    due_date: datetime | None = None
    due_mileage: int | None = Field(default=None, ge=0)

    is_completed: bool | None = None
