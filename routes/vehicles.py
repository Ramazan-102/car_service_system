
from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError

from models.vehicle import Vehicle, VehicleCreate, VehicleUpdate


router = APIRouter(
    prefix="/vehicles",
    tags=["Автомобили"]
)


# 1. Добавление автомобиля
@router.post("/", status_code=201)
async def create_vehicle(vehicle_data: VehicleCreate):
    try:
        vehicle = Vehicle(**vehicle_data.model_dump())

        await vehicle.insert()

        return {
            "message": "Автомобиль успешно добавлен",
            "vehicle": vehicle
        }

    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Автомобиль с таким VIN уже существует"
        )


# 2. Получение списка автомобилей
@router.get("/")
async def get_vehicles():
    vehicles = await Vehicle.find_all().to_list()

    return {
        "count": len(vehicles),
        "vehicles": vehicles
    }


# 3. Получение одного автомобиля
@router.get("/{vehicle_id}")
async def get_vehicle(vehicle_id: str):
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

    return vehicle


# 4. Изменение данных автомобиля
@router.put("/{vehicle_id}")
async def update_vehicle(
    vehicle_id: str,
    vehicle_data: VehicleUpdate
):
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

    # Исключаем не переданные и null-поля
    update_data = vehicle_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Не переданы данные для изменения"
        )

    for field, value in update_data.items():
        setattr(vehicle, field, value)

    try:
        await vehicle.save()
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Автомобиль с таким VIN уже существует"
        )

    return {
        "message": "Данные автомобиля успешно обновлены",
        "vehicle": vehicle
    }


# 5. Удаление автомобиля
@router.delete("/{vehicle_id}")
async def delete_vehicle(vehicle_id: str):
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

    await vehicle.delete()

    return {
        "message": "Автомобиль успешно удалён"
    }
