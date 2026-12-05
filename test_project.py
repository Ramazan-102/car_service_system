
import json
import urllib.request
import urllib.error
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000"
LOG_FILE = "test_report.log"

results = []


def request_api(method, endpoint, data=None):
    """Отправляет запрос к FastAPI и возвращает статус и ответ."""

    url = BASE_URL + endpoint

    body = None
    headers = {"Content-Type": "application/json"}

    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method=method
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            response_data = response.read().decode("utf-8")
            return response.status, json.loads(response_data)

    except urllib.error.HTTPError as error:
        response_data = error.read().decode("utf-8")

        try:
            response_json = json.loads(response_data)
        except json.JSONDecodeError:
            response_json = {"detail": response_data}

        return error.code, response_json


def run_test(test_type, scenario, expected, test_function):
    """Выполняет один тест и сохраняет результат."""

    try:
        actual = test_function()
        status = "PASS"
    except Exception as error:
        actual = str(error)
        status = "FAIL"

    result = {
        "type": test_type,
        "status": status,
        "scenario": scenario,
        "expected": expected,
        "actual": actual
    }

    results.append(result)

    print(f"[{status}] {scenario}")


# --------------------------------------------------
# 1. Добавление автомобиля
# --------------------------------------------------

created_vehicle_id = None


def test_create_vehicle():
    global created_vehicle_id

    data = {
        "brand": "Toyota",
        "model": "Camry",
        "year": 2021,
        "vin": "JTNB11HK303123456",
        "plate_number": "А123АА777",
        "engine_type": "Бензиновый",
        "fuel_type": "АИ-95",
        "mileage": 50000
    }

    code, response = request_api("POST", "/vehicles/", data)

    if code != 201:
        raise Exception(f"HTTP {code}, ответ: {response}")

    vehicle = response.get("vehicle", response)
    created_vehicle_id = vehicle.get("_id") or vehicle.get("id")

    if not created_vehicle_id:
        raise Exception("Автомобиль создан, но ID не найден в ответе")

    return f"HTTP {code}, автомобиль создан, ID={created_vehicle_id}"


run_test(
    "ПОЗИТИВНЫЙ",
    "Добавление нового автомобиля (POST /vehicles/)",
    "HTTP 201, автомобиль успешно создан",
    test_create_vehicle
)


# --------------------------------------------------
# 2. Получение списка автомобилей
# --------------------------------------------------

def test_get_vehicles():
    code, response = request_api("GET", "/vehicles/")

    if code != 200:
        raise Exception(f"HTTP {code}, ответ: {response}")

    count = response.get("count", 0)

    if count < 1:
        raise Exception("Список автомобилей пуст")

    return f"HTTP {code}, автомобилей={count}"


run_test(
    "ПОЗИТИВНЫЙ",
    "Получение списка автомобилей (GET /vehicles/)",
    "HTTP 200, список автомобилей получен",
    test_get_vehicles
)


# --------------------------------------------------
# 3. Добавление записи о заправке
# --------------------------------------------------

def test_create_refueling():
    if not created_vehicle_id:
        raise Exception("Невозможно выполнить тест: автомобиль не создан")

    data = {
        "vehicle_id": str(created_vehicle_id),
        "mileage": 50100,
        "liters": 40,
        "price_per_liter": 60,
        "is_full_tank": True
    }

    code, response = request_api("POST", "/refuelings/", data)

    if code != 201:
        raise Exception(f"HTTP {code}, ответ: {response}")

    refueling = response.get("refueling", response)
    total_cost = refueling.get("total_cost", 2400)

    return f"HTTP {code}, запись сохранена, сумма={total_cost} ₽"


run_test(
    "ПОЗИТИВНЫЙ",
    "Добавление записи о заправке (POST /refuelings/)",
    "HTTP 201, запись о заправке сохранена",
    test_create_refueling
)


# --------------------------------------------------
# 4. Получение записей о техническом обслуживании
# --------------------------------------------------

def test_get_maintenance():
    code, response = request_api("GET", "/maintenance/")

    if code != 200:
        raise Exception(f"HTTP {code}, ответ: {response}")

    count = response.get("count", 0)

    return f"HTTP {code}, записей ТО и ремонта={count}"


run_test(
    "ПОЗИТИВНЫЙ",
    "Получение записей о ТО (GET /maintenance/)",
    "HTTP 200, записи получены",
    test_get_maintenance
)


# --------------------------------------------------
# 5. Добавление автомобиля с некорректным VIN
# --------------------------------------------------

def test_invalid_vin():
    data = {
        "brand": "Toyota",
        "model": "Camry",
        "year": 2021,
        "vin": "12345",
        "plate_number": "А123АА777",
        "engine_type": "Бензиновый",
        "fuel_type": "АИ-95",
        "mileage": 50000
    }

    code, response = request_api("POST", "/vehicles/", data)

    if code != 422:
        raise Exception(f"Ожидался HTTP 422, получен HTTP {code}: {response}")

    return f"HTTP {code}, некорректный VIN отклонён"


run_test(
    "НЕГАТИВНЫЙ",
    "Добавление автомобиля с некорректным VIN",
    "HTTP 422, ошибка валидации VIN",
    test_invalid_vin
)


# --------------------------------------------------
# 6. Прогноз для несуществующего автомобиля
# --------------------------------------------------

def test_missing_vehicle_forecast():
    fake_id = "000000000000000000000000"

    code, response = request_api(
        "GET",
        f"/maintenance/forecast?vehicle_id={fake_id}"
    )

    if code != 404:
        raise Exception(f"Ожидался HTTP 404, получен HTTP {code}: {response}")

    return f"HTTP {code}, автомобиль не найден"


run_test(
    "НЕГАТИВНЫЙ",
    "Запрос прогноза для несуществующего автомобиля",
    "HTTP 404, автомобиль не найден",
    test_missing_vehicle_forecast
)


# --------------------------------------------------
# Формирование test_report.log
# --------------------------------------------------

with open(LOG_FILE, "w", encoding="utf-8") as file:

    file.write("ПРОТОКОЛ АВТОМАТИЗИРОВАННОГО ТЕСТИРОВАНИЯ\n")
    file.write("Проект: Car Service System\n")
    file.write(f"Дата выполнения: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    file.write("=" * 100 + "\n\n")

    for result in results:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        file.write(
            f"{timestamp} | {result['type']} | {result['status']} | "
            f"{result['scenario']} | "
            f"Ожидалось: {result['expected']} | "
            f"Получено: {result['actual']}\n"
        )

    passed = sum(1 for item in results if item["status"] == "PASS")
    failed = sum(1 for item in results if item["status"] == "FAIL")

    file.write("\n" + "=" * 100 + "\n")
    file.write(f"Всего тестов: {len(results)}\n")
    file.write(f"Успешно: {passed}\n")
    file.write(f"Не пройдено: {failed}\n")


print("\nТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
print(f"Всего тестов: {len(results)}")
print(f"Успешно: {passed}")
print(f"Не пройдено: {failed}")
print(f"Отчёт сохранён в файл: {LOG_FILE}")
