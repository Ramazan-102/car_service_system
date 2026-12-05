
from fastapi import APIRouter, HTTPException
from beanie import PydanticObjectId

from models.vehicle import Vehicle
from models.refueling import (
    Refueling,
    RefuelingCreate,
    RefuelingUpdate
)


router = APIRouter(
    prefix="/refuelings",
    tags=["Заправки"]
)


# 1. Добавление заправки
@router.post("/", status_code=201)
async def create_refueling(data: RefuelingCreate):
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



    total_cost = round(data.liters * data.price_per_liter, 2)

    refueling = Refueling(
        **data.model_dump(),
        total_cost=total_cost
    )

    await refueling.insert()

    if data.mileage > vehicle.mileage:
        vehicle.mileage = data.mileage
        await vehicle.save()

    return {
        "message": "Заправка успешно добавлена",
        "refueling": refueling
    }


# 2. Получение списка заправок
@router.get("/")
async def get_refuelings(vehicle_id: str | None = None):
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

        refuelings = await Refueling.find(
            Refueling.vehicle_id == vehicle_id
        ).to_list()
    else:
        refuelings = await Refueling.find_all().to_list()

    refuelings.sort(key=lambda item: item.date)

    return {
        "count": len(refuelings),
        "refuelings": refuelings
    }


# 3. Статистика и средний расход топлива
@router.get("/statistics")
async def get_refueling_statistics(vehicle_id: str):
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

    refuelings = await Refueling.find(
        Refueling.vehicle_id == vehicle_id
    ).to_list()

    refuelings.sort(key=lambda item: item.mileage)

    total_spent = sum(item.total_cost for item in refuelings)
    total_liters = sum(item.liters for item in refuelings)

    # Ищем заправки с полным баком
    full_tank_indexes = [
        index
        for index, item in enumerate(refuelings)
        if item.is_full_tank
    ]

    consumed_liters = 0
    total_distance = 0
    consumption_intervals = []

    # Расход можно рассчитать между двумя заполнениями полного бака
    for i in range(1, len(full_tank_indexes)):
        previous_index = full_tank_indexes[i - 1]
        current_index = full_tank_indexes[i]

        previous_mileage = refuelings[previous_index].mileage
        current_mileage = refuelings[current_index].mileage

        distance = current_mileage - previous_mileage

        if distance <= 0:
            continue

        liters_used = sum(
            item.liters
            for item in refuelings[previous_index + 1:current_index + 1]
        )

        consumption = liters_used / distance * 100

        consumed_liters += liters_used
        total_distance += distance

        consumption_intervals.append({
            "distance_km": distance,
            "liters_used": round(liters_used, 2),
            "consumption_per_100_km": round(consumption, 2)
        })

    average_consumption = (
        round(consumed_liters / total_distance * 100, 2)
        if total_distance > 0
        else None
    )

    return {
        "vehicle": f"{vehicle.brand} {vehicle.model}",
        "number_of_refuelings": len(refuelings),
        "total_liters": round(total_liters, 2),
        "total_spent": round(total_spent, 2),
        "average_consumption_per_100_km": average_consumption,
        "calculated_intervals": consumption_intervals
    }


# 4. Получение одной записи
@router.get("/{refueling_id}")
async def get_refueling(refueling_id: str):
    try:
        refueling = await Refueling.get(refueling_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор заправки"
        )

    if refueling is None:
        raise HTTPException(
            status_code=404,
            detail="Заправка не найдена"
        )

    return refueling


# 5. Изменение записи
@router.put("/{refueling_id}")
async def update_refueling(
    refueling_id: str,
    data: RefuelingUpdate
):
    try:
        refueling = await Refueling.get(refueling_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор заправки"
        )

    if refueling is None:
        raise HTTPException(
            status_code=404,
            detail="Заправка не найдена"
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
        setattr(refueling, field, value)

    # Пересчитываем стоимость после изменения литров или цены
    refueling.total_cost = round(
        refueling.liters * refueling.price_per_liter,
        2
    )

    await refueling.save()

    return {
        "message": "Заправка успешно обновлена",
        "refueling": refueling
    }


# 6. Удаление записи
@router.delete("/{refueling_id}")
async def delete_refueling(refueling_id: str):
    try:
        refueling = await Refueling.get(refueling_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Некорректный идентификатор заправки"
        )

    if refueling is None:
        raise HTTPException(
            status_code=404,
            detail="Заправка не найдена"
        )

    await refueling.delete()

    return {
        "message": "Заправка успешно удалена"
    }
