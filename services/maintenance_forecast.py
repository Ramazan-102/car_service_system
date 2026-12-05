
from datetime import datetime, timezone, timedelta
from math import ceil
import re

from models.vehicle import Vehicle
from models.maintenance import Maintenance
from models.refueling import Refueling


# Интервалы обслуживания.
# При необходимости их можно изменить.

SERVICE_INTERVALS = {
    "maintenance": {
        "title": "Плановое ТО",
        "interval_km": 10000,
        "interval_days": 365,
        "keywords": ["план", "обслуж", "техническ"],
    },
    "oil_change": {
        "title": "Замена моторного масла",
        "interval_km": 7500,
        "interval_days": 180,
        "keywords": ["масл", "oil"],
    },
    "filters": {
        "title": "Замена фильтров",
        "interval_km": 10000,
        "interval_days": 365,
        "keywords": ["фильтр", "filter"],
    },
}


def normalize_datetime(value):
    """Приводит дату к часовому поясу UTC."""

    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def get_record_text(record):
    """Объединяет название и описание обслуживания."""

    return (
        f"{record.service_type} {record.description}"
    ).lower()


def find_last_service(records, service_key):
    """Находит последнюю запись нужного вида обслуживания."""

    settings = SERVICE_INTERVALS[service_key]
    matching_records = []

    for record in records:
        text = get_record_text(record)

        if service_key == "maintenance":
            # Плановое ТО ищем по соответствующим словам.
            if (
                "план" in text
                or "обслуж" in text
                or "техническ" in text
                or re.search(r"\bто\b", text)
            ):
                matching_records.append(record)

        else:
            if any(
                keyword in text
                for keyword in settings["keywords"]
            ):
                matching_records.append(record)

    if not matching_records:
        return None

    matching_records.sort(
        key=lambda item: normalize_datetime(item.date),
        reverse=True
    )

    return matching_records[0]


def calculate_average_daily_mileage(
    refuelings,
    maintenance_records,
    current_mileage
):
    """Рассчитывает средний суточный пробег по истории автомобиля."""

    points = []

    for record in refuelings:
        points.append({
            "date": normalize_datetime(record.date),
            "mileage": record.mileage
        })

    for record in maintenance_records:
        points.append({
            "date": normalize_datetime(record.date),
            "mileage": record.mileage
        })

    points = [
        point for point in points
        if point["date"] is not None
    ]

    if len(points) < 2:
        return None

    points.sort(key=lambda item: item["date"])

    first_point = points[0]
    last_point = points[-1]

    now = datetime.now(timezone.utc)

    # Если текущий пробег выше последней записи,
    # добавляем актуальное значение на текущую дату.
    if current_mileage > last_point["mileage"]:
        last_point = {
            "date": now,
            "mileage": current_mileage
        }

    distance = last_point["mileage"] - first_point["mileage"]

    days = (
        last_point["date"] - first_point["date"]
    ).total_seconds() / 86400

    if distance <= 0 or days <= 0:
        return None

    return round(distance / days, 2)


def calculate_service_forecast(
    vehicle,
    records,
    refuelings,
    service_key,
    average_daily_mileage
):
    """Рассчитывает прогноз для одного вида обслуживания."""

    settings = SERVICE_INTERVALS[service_key]

    last_service = find_last_service(
        records,
        service_key
    )

    now = datetime.now(timezone.utc)

    if last_service:
        last_mileage = last_service.mileage
        last_date = normalize_datetime(last_service.date)
        history_available = True
    else:
        # Если история такого обслуживания отсутствует,
        # используем текущий пробег как начальную точку.
        last_mileage = vehicle.mileage
        last_date = None
        history_available = False

    next_mileage = (
        last_mileage + settings["interval_km"]
    )

    remaining_km = next_mileage - vehicle.mileage

    overdue_km = max(0, -remaining_km)

    remaining_km = max(0, remaining_km)

    calendar_due_date = None

    if last_date:
        calendar_due_date = (
            last_date
            + timedelta(days=settings["interval_days"])
        )

    estimated_date = None

    if (
        average_daily_mileage is not None
        and average_daily_mileage > 0
    ):
        days_until = ceil(
            remaining_km / average_daily_mileage
        )

        estimated_date = now + timedelta(days=days_until)

    # Определяем наиболее раннюю ожидаемую дату.
    possible_dates = [
        date for date in [
            calendar_due_date,
            estimated_date
        ]
        if date is not None
    ]

    predicted_date = (
        min(possible_dates)
        if possible_dates
        else None
    )

    # Проверяем наступление сроков.
    mileage_reached = vehicle.mileage >= next_mileage

    calendar_reached = (
        calendar_due_date is not None
        and now >= calendar_due_date
    )

    mileage_overdue = vehicle.mileage > next_mileage

    calendar_overdue = (
        calendar_due_date is not None
        and now > calendar_due_date
    )

    if mileage_overdue or calendar_overdue:
        status = "Просрочено"

    elif mileage_reached or calendar_reached:
        status = "Наступило"

    elif (
        remaining_km <= 1000
        or (
            predicted_date is not None
            and predicted_date <= now + timedelta(days=30)
        )
    ):
        status = "Приближается"

    else:
        status = "В норме"

    return {
        "service_key": service_key,
        "title": settings["title"],
        "last_service_found": history_available,
        "last_service_date": last_date,
        "last_service_mileage": last_mileage,
        "interval_km": settings["interval_km"],
        "interval_days": settings["interval_days"],
        "next_service_mileage": next_mileage,
        "current_mileage": vehicle.mileage,
        "remaining_km": remaining_km,
        "overdue_km": overdue_km,
        "calendar_due_date": calendar_due_date,
        "estimated_date": estimated_date,
        "predicted_date": predicted_date,
        "average_daily_mileage": average_daily_mileage,
        "status": status
    }


async def get_vehicle_maintenance_forecast(vehicle_id):
    """Формирует прогноз ТО для выбранного автомобиля."""

    try:
        vehicle = await Vehicle.get(vehicle_id)
    except (ValueError, TypeError):
        return None

    if vehicle is None:
        return None

    records = await Maintenance.find(
        Maintenance.vehicle_id == vehicle_id
    ).to_list()

    refuelings = await Refueling.find(
        Refueling.vehicle_id == vehicle_id
    ).to_list()

    average_daily_mileage = calculate_average_daily_mileage(
        refuelings,
        records,
        vehicle.mileage
    )

    forecasts = []

    for service_key in SERVICE_INTERVALS:
        forecast = calculate_service_forecast(
            vehicle=vehicle,
            records=records,
            refuelings=refuelings,
            service_key=service_key,
            average_daily_mileage=average_daily_mileage
        )

        forecasts.append(forecast)

    return {
        "vehicle_id": str(vehicle.id),
        "vehicle": f"{vehicle.brand} {vehicle.model}",
        "current_mileage": vehicle.mileage,
        "average_daily_mileage": average_daily_mileage,
        "forecast": forecasts
    }
