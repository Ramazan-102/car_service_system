
from fastapi import APIRouter, HTTPException

from models.vehicle import Vehicle
from models.maintenance import (
    Maintenance,
    MaintenanceCreate,
    MaintenanceUpdate
)
from models.reminder import Reminder

from services.maintenance_forecast import (
    get_vehicle_maintenance_forecast
)


router = APIRouter(
    prefix="/maintenance",
    tags=["Техническое обслуживание и ремонт"]
)


def calculate_total_cost(labor_cost, replaced_parts):
    """Рассчитывает стоимость работ и запчастей."""

    parts_cost = sum(
        part.quantity * part.unit_price
        for part in replaced_parts
    )

    return round(labor_cost + parts_cost, 2)


# --------------------------------------------------
# 1. Добавление записи об обслуживании
# --------------------------------------------------

@router.post("/", status_code=201)
async def create_maintenance(data: MaintenanceCreate):

    try:
        vehicle = await Vehicle.get(data.vehicle_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор автомобиля"
        )

    if vehicle is None:
        raise HTTPException(
            status_code=404,
            detail="Автомобиль не найден"
        )

    total_cost = calculate_total_cost(
        data.labor_cost,
        data.replaced_parts
    )

    maintenance = Maintenance(
        **data.model_dump(),
        total_cost=total_cost
    )

    await maintenance.insert()

    if data.mileage > vehicle.mileage:
        vehicle.mileage = data.mileage
        await vehicle.save()

    return {
        "message": "Запись об обслуживании успешно добавлена",
        "maintenance": maintenance
    }


# --------------------------------------------------
# 2. Получение истории обслуживания
# --------------------------------------------------

@router.get("/")
async def get_maintenance(vehicle_id: str | None = None):

    if vehicle_id:
        try:
            vehicle = await Vehicle.get(vehicle_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="Некорректный идентификатор автомобиля"
            )

        if vehicle is None:
            raise HTTPException(
                status_code=404,
                detail="Автомобиль не найден"
            )

        records = await Maintenance.find(
            Maintenance.vehicle_id == vehicle_id
        ).to_list()

    else:
        records = await Maintenance.find_all().to_list()

    records.sort(
        key=lambda item: item.date,
        reverse=True
    )

    return {
        "count": len(records),
        "maintenance_records": records
    }


# --------------------------------------------------
# 3. Статистика расходов на обслуживание
# --------------------------------------------------

@router.get("/statistics")
async def get_maintenance_statistics(vehicle_id: str):

    try:
        vehicle = await Vehicle.get(vehicle_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор автомобиля"
        )

    if vehicle is None:
        raise HTTPException(
            status_code=404,
            detail="Автомобиль не найден"
        )

    records = await Maintenance.find(
        Maintenance.vehicle_id == vehicle_id
    ).to_list()

    total_spent = sum(
        record.total_cost for record in records
    )

    labor_spent = sum(
        record.labor_cost for record in records
    )

    parts_spent = sum(
        sum(
            part.quantity * part.unit_price
            for part in record.replaced_parts
        )
        for record in records
    )

    return {
        "vehicle": f"{vehicle.brand} {vehicle.model}",
        "number_of_records": len(records),
        "total_spent": round(total_spent, 2),
        "labor_spent": round(labor_spent, 2),
        "parts_spent": round(parts_spent, 2)
    }


# --------------------------------------------------
# 4. ПРОГНОЗИРОВАНИЕ ТО
# --------------------------------------------------

@router.get("/forecast")
async def get_maintenance_forecast(
    vehicle_id: str | None = None
):
    """
    Возвращает прогноз обслуживания.
    Если vehicle_id не указан, прогноз строится для всех автомобилей.
    """

    if vehicle_id:
        result = await get_vehicle_maintenance_forecast(
            vehicle_id
        )

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Автомобиль не найден"
            )

        return result

    vehicles = await Vehicle.find_all().to_list()

    results = []

    for vehicle in vehicles:
        result = await get_vehicle_maintenance_forecast(
            str(vehicle.id)
        )

        if result is not None:
            results.append(result)

    return {
        "count": len(results),
        "vehicles": results
    }


# --------------------------------------------------
# 5. АВТОМАТИЧЕСКОЕ СОЗДАНИЕ НАПОМИНАНИЙ
# --------------------------------------------------

@router.post("/forecast/reminders")
async def generate_forecast_reminders(
    vehicle_id: str | None = None
):
    """
    Создаёт напоминания по приближающемуся,
    наступившему или просроченному обслуживанию.
    """

    if vehicle_id:
        forecast_data = await get_vehicle_maintenance_forecast(
            vehicle_id
        )

        if forecast_data is None:
            raise HTTPException(
                status_code=404,
                detail="Автомобиль не найден"
            )

        forecasts = [forecast_data]

    else:
        vehicles = await Vehicle.find_all().to_list()

        forecasts = []

        for vehicle in vehicles:
            result = await get_vehicle_maintenance_forecast(
                str(vehicle.id)
            )

            if result is not None:
                forecasts.append(result)

    created_count = 0
    skipped_count = 0
    created_reminders = []

    for vehicle_forecast in forecasts:

        current_vehicle_id = vehicle_forecast["vehicle_id"]

        active_reminders = await Reminder.find(
            Reminder.vehicle_id == current_vehicle_id,
            Reminder.is_completed == False
        ).to_list()

        for item in vehicle_forecast["forecast"]:

            if item["status"] not in [
                "Приближается",
                "Наступило",
                "Просрочено"
            ]:
                continue

            title = item["title"]

            # Проверяем, есть ли уже незавершённое
            # напоминание с таким названием.
            existing = next(
                (
                    reminder
                    for reminder in active_reminders
                    if reminder.title == title
                ),
                None
            )

            if existing is not None:
                skipped_count += 1
                continue

            reminder_type = (
                "oil_change"
                if item["service_key"] == "oil_change"
                else "maintenance"
            )

            reminder = Reminder(
                vehicle_id=current_vehicle_id,
                title=title,
                description=(
                    f"Автоматическое напоминание. "
                    f"Статус обслуживания: {item['status']}. "
                    f"Текущий пробег: {item['current_mileage']} км. "
                    f"Плановый пробег: "
                    f"{item['next_service_mileage']} км."
                ),
                reminder_type=reminder_type,
                due_date=item["predicted_date"],
                due_mileage=item["next_service_mileage"]
            )

            await reminder.insert()

            active_reminders.append(reminder)

            created_count += 1

            created_reminders.append({
                "vehicle": vehicle_forecast["vehicle"],
                "title": title,
                "due_mileage": item["next_service_mileage"],
                "status": item["status"]
            })

    return {
        "message": "Обработка прогнозных напоминаний завершена",
        "created_count": created_count,
        "skipped_count": skipped_count,
        "created_reminders": created_reminders
    }


# --------------------------------------------------
# 6. Получение одной записи
# --------------------------------------------------

@router.get("/{maintenance_id}")
async def get_maintenance_record(maintenance_id: str):

    try:
        record = await Maintenance.get(maintenance_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор записи"
        )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Запись не найдена"
        )

    return record


# --------------------------------------------------
# 7. Изменение записи
# --------------------------------------------------

@router.put("/{maintenance_id}")
async def update_maintenance(
    maintenance_id: str,
    data: MaintenanceUpdate
):

    try:
        record = await Maintenance.get(maintenance_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор записи"
        )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Запись не найдена"
        )

    update_data = data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Не переданы данные для изменения"
        )

    for field, value in update_data.items():
        setattr(record, field, value)

    record.total_cost = calculate_total_cost(
        record.labor_cost,
        record.replaced_parts
    )

    await record.save()

    vehicle = await Vehicle.get(record.vehicle_id)

    if vehicle is not None and record.mileage > vehicle.mileage:
        vehicle.mileage = record.mileage
        await vehicle.save()

    return {
        "message": "Запись успешно обновлена",
        "maintenance": record
    }


# --------------------------------------------------
# 8. Удаление записи
# --------------------------------------------------

@router.delete("/{maintenance_id}")
async def delete_maintenance(maintenance_id: str):

    try:
        record = await Maintenance.get(maintenance_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор записи"
        )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Запись не найдена"
        )

    await record.delete()

    return {
        "message": "Запись об обслуживании успешно удалена"
    }
