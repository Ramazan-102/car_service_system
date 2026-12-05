
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database.connection import (
    connect_to_mongo,
    close_mongo_connection,
    client
)

from models.vehicle import Vehicle
from models.refueling import Refueling
from models.maintenance import Maintenance
from models.reminder import Reminder

from routes.vehicles import router as vehicles_router
from routes.refuelings import router as refuelings_router
from routes.maintenance import router as maintenance_router
from routes.reminders import router as reminders_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(
    title="Car Service System",
    description="Информационная система учёта и обслуживания личного автомобиля",
    version="1.0.0",
    lifespan=lifespan
)


app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

templates = Jinja2Templates(directory="templates")


app.include_router(vehicles_router)
app.include_router(refuelings_router)
app.include_router(maintenance_router)
app.include_router(reminders_router)


def serialize_vehicle(vehicle):
    return {
        "id": str(vehicle.id),
        "brand": vehicle.brand,
        "model": vehicle.model,
        "year": vehicle.year,
        "vin": vehicle.vin,
        "plate_number": vehicle.plate_number,
        "engine_type": vehicle.engine_type,
        "fuel_type": vehicle.fuel_type,
        "mileage": vehicle.mileage
    }


def serialize_refueling(record):
    return {
        "id": str(record.id),
        "vehicle_id": record.vehicle_id,
        "date": record.date.isoformat() if record.date else None,
        "mileage": record.mileage,
        "liters": record.liters,
        "price_per_liter": record.price_per_liter,
        "total_cost": record.total_cost,
        "is_full_tank": record.is_full_tank
    }


def serialize_maintenance(record):
    return {
        "id": str(record.id),
        "vehicle_id": record.vehicle_id,
        "date": record.date.isoformat() if record.date else None,
        "mileage": record.mileage,
        "service_type": record.service_type,
        "description": record.description,
        "labor_cost": record.labor_cost,
        "replaced_parts": [
            {
                "name": part.name,
                "quantity": part.quantity,
                "unit_price": part.unit_price
            }
            for part in record.replaced_parts
        ],
        "total_cost": record.total_cost
    }


def serialize_reminder(record):
    if record.is_completed:
        status = "Выполнено"
    else:
        status = "Ожидает выполнения"

    return {
        "id": str(record.id),
        "vehicle_id": record.vehicle_id,
        "title": record.title,
        "description": record.description,
        "reminder_type": record.reminder_type,
        "due_date": (
            record.due_date.isoformat()
            if record.due_date else None
        ),
        "due_mileage": record.due_mileage,
        "is_completed": record.is_completed,
        "created_at": (
            record.created_at.isoformat()
            if record.created_at else None
        ),
        "status": status
    }


@app.get("/")
async def home(
    request: Request,
    vehicle_id: str | None = None
):
    # Получаем данные из MongoDB
    vehicles_db = await Vehicle.find_all().to_list()
    refuelings_db = await Refueling.find_all().to_list()
    maintenance_db = await Maintenance.find_all().to_list()
    reminders_db = await Reminder.find_all().to_list()

    # Преобразуем объекты MongoDB в обычные словари
    vehicles = [
        serialize_vehicle(vehicle)
        for vehicle in vehicles_db
    ]

    refuelings = [
        serialize_refueling(record)
        for record in refuelings_db
    ]

    maintenance_records = [
        serialize_maintenance(record)
        for record in maintenance_db
    ]

    reminders = [
        serialize_reminder(record)
        for record in reminders_db
    ]

    # Проверяем выбранный автомобиль
    vehicle_ids = {
        vehicle["id"]
        for vehicle in vehicles
    }

    if vehicle_id not in vehicle_ids:
        vehicle_id = "all"

    selected_vehicle = None

    if vehicle_id != "all":
        selected_vehicle = next(
            (
                vehicle
                for vehicle in vehicles
                if vehicle["id"] == vehicle_id
            ),
            None
        )

    # Фильтруем данные по выбранному автомобилю
    if vehicle_id == "all":
        filtered_refuelings = refuelings
        filtered_maintenance = maintenance_records
        filtered_reminders = reminders
    else:
        filtered_refuelings = [
            record for record in refuelings
            if record["vehicle_id"] == vehicle_id
        ]

        filtered_maintenance = [
            record for record in maintenance_records
            if record["vehicle_id"] == vehicle_id
        ]

        filtered_reminders = [
            record for record in reminders
            if record["vehicle_id"] == vehicle_id
        ]

    # Рассчитываем показатели для карточек статистики
    total_refueling_cost = sum(
        record["total_cost"]
        for record in filtered_refuelings
    )

    total_maintenance_cost = sum(
        record["total_cost"]
        for record in filtered_maintenance
    )

    completed_reminders = sum(
        1
        for record in filtered_reminders
        if record["is_completed"]
    )

    stats = {
        "vehicle_count": (
            len(vehicles)
            if vehicle_id == "all"
            else 1
        ),
        "refueling_count": len(filtered_refuelings),
        "maintenance_cost": total_maintenance_cost,
        "refueling_cost": total_refueling_cost,
        "reminder_count": len(filtered_reminders),
        "completed_reminders": completed_reminders
    }

    # Данные для JavaScript и графиков
    dashboard_data = {
        "vehicles": vehicles,
        "refuelings": filtered_refuelings,
        "maintenance": filtered_maintenance,
        "reminders": filtered_reminders
    }

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "vehicles": vehicles,
            "refuelings": filtered_refuelings,
            "maintenance_records": filtered_maintenance,
            "reminders": filtered_reminders,
            "selected_vehicle_id": vehicle_id,
            "selected_vehicle": selected_vehicle,
            "stats": stats,
            "dashboard_data": dashboard_data
        }
    )


@app.get("/health")
async def health():
    try:
        await client.admin.command("ping")

        return {
            "status": "healthy",
            "application": "Car Service System",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected"
            }
        )
