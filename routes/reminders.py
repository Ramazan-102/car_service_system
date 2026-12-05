
from datetime import datetime, timezone, timedelta

from beanie import PydanticObjectId
from fastapi import APIRouter, HTTPException, Query

from models.reminder import (
    Reminder,
    ReminderCreate,
    ReminderUpdate
)
from models.vehicle import Vehicle


router = APIRouter(
    prefix="/reminders",
    tags=["Напоминания и прогнозирование"]
)


# --------------------------------------------------
# 1. Преобразование напоминания в обычный словарь
# --------------------------------------------------

def reminder_to_dict(reminder):
    """Преобразует напоминание и корректно отображает его ID."""

    data = reminder.model_dump()

    data["id"] = str(reminder.id)

    return data


# --------------------------------------------------
# 2. Определение статуса напоминания
# --------------------------------------------------

def get_reminder_status(reminder, vehicle):
    """Определяет состояние напоминания."""

    now = datetime.now(timezone.utc)

    date_due = False
    mileage_due = False

    if reminder.due_date is not None:
        due_date = reminder.due_date

        if due_date.tzinfo is None:
            due_date = due_date.replace(
                tzinfo=timezone.utc
            )

        date_due = due_date <= now

    if reminder.due_mileage is not None:
        mileage_due = (
            vehicle.mileage >= reminder.due_mileage
        )

    if reminder.is_completed:
        return "Выполнено"

    if date_due or mileage_due:
        return "Срок наступил"

    return "Ожидает выполнения"


# --------------------------------------------------
# 3. Поиск напоминания по ID
# --------------------------------------------------

async def find_reminder_or_404(reminder_id: str):
    """Проверяет ID и ищет напоминание в MongoDB."""

    try:
        object_id = PydanticObjectId(reminder_id)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Некорректный ID напоминания"
        )

    reminder = await Reminder.get(object_id)

    if not reminder:
        raise HTTPException(
            status_code=404,
            detail="Напоминание не найдено"
        )

    return reminder


# --------------------------------------------------
# 4. Создание напоминания
# --------------------------------------------------

@router.post("/")
async def create_reminder(data: ReminderCreate):

    vehicle = await Vehicle.get(data.vehicle_id)

    if not vehicle:
        raise HTTPException(
            status_code=404,
            detail="Автомобиль не найден"
        )

    if (
        data.due_date is None
        and data.due_mileage is None
    ):
        raise HTTPException(
            status_code=400,
            detail="Укажите дату или пробег для напоминания"
        )

    reminder = Reminder(
        **data.model_dump()
    )

    await reminder.insert()

    return {
        "message": "Напоминание создано",
        "reminder": reminder_to_dict(reminder)
    }


# --------------------------------------------------
# 5. Получение всех напоминаний
# --------------------------------------------------

@router.get("/")
async def get_reminders(
    vehicle_id: str | None = None
):

    if vehicle_id:
        reminders = await Reminder.find(
            Reminder.vehicle_id == vehicle_id
        ).to_list()
    else:
        reminders = await Reminder.find_all().to_list()

    result = []

    for reminder in reminders:

        vehicle = await Vehicle.get(
            reminder.vehicle_id
        )

        item = reminder_to_dict(reminder)

        if vehicle:
            item["status"] = get_reminder_status(
                reminder,
                vehicle
            )
        else:
            item["status"] = "Автомобиль не найден"

        result.append(item)

    return result


# --------------------------------------------------
# 6. Получение ближайших напоминаний
# --------------------------------------------------

@router.get("/upcoming")
async def get_upcoming_reminders(
    days: int = Query(default=30, ge=1, le=365),
    mileage_margin: int = Query(default=1000, ge=0)
):

    now = datetime.now(timezone.utc)

    date_limit = now + timedelta(days=days)

    reminders = await Reminder.find(
        Reminder.is_completed == False
    ).to_list()

    result = []

    for reminder in reminders:

        vehicle = await Vehicle.get(
            reminder.vehicle_id
        )

        if not vehicle:
            continue

        date_soon = False
        mileage_soon = False

        if reminder.due_date is not None:

            due_date = reminder.due_date

            if due_date.tzinfo is None:
                due_date = due_date.replace(
                    tzinfo=timezone.utc
                )

            date_soon = due_date <= date_limit

        if reminder.due_mileage is not None:

            mileage_soon = (
                reminder.due_mileage
                <= vehicle.mileage + mileage_margin
            )

        if date_soon or mileage_soon:

            item = reminder_to_dict(reminder)

            item["status"] = get_reminder_status(
                reminder,
                vehicle
            )

            item["vehicle_mileage"] = vehicle.mileage

            result.append(item)

    return result


# --------------------------------------------------
# 7. Статистика напоминаний
# --------------------------------------------------

@router.get("/statistics")
async def reminder_statistics(
    vehicle_id: str | None = None
):

    if vehicle_id:
        reminders = await Reminder.find(
            Reminder.vehicle_id == vehicle_id
        ).to_list()
    else:
        reminders = await Reminder.find_all().to_list()

    completed = sum(
        1 for reminder in reminders
        if reminder.is_completed
    )

    pending = len(reminders) - completed

    return {
        "total_reminders": len(reminders),
        "completed": completed,
        "pending": pending
    }


# --------------------------------------------------
# 8. Получение одного напоминания
# --------------------------------------------------

@router.get("/{reminder_id}")
async def get_reminder(reminder_id: str):

    reminder = await find_reminder_or_404(
        reminder_id
    )

    return reminder_to_dict(reminder)


# --------------------------------------------------
# 9. Обновление напоминания
# --------------------------------------------------

@router.put("/{reminder_id}")
async def update_reminder(
    reminder_id: str,
    data: ReminderUpdate
):

    reminder = await find_reminder_or_404(
        reminder_id
    )

    update_data = data.model_dump(
        exclude_unset=True
    )

    for key, value in update_data.items():
        setattr(reminder, key, value)

    if (
        reminder.due_date is None
        and reminder.due_mileage is None
    ):
        raise HTTPException(
            status_code=400,
            detail="У напоминания должна быть указана дата или пробег"
        )

    await reminder.save()

    return {
        "message": "Напоминание обновлено",
        "reminder": reminder_to_dict(reminder)
    }


# --------------------------------------------------
# 10. Удаление напоминания
# --------------------------------------------------

@router.delete("/{reminder_id}")
async def delete_reminder(reminder_id: str):

    reminder = await find_reminder_or_404(
        reminder_id
    )

    await reminder.delete()

    return {
        "message": "Напоминание удалено"
    }
