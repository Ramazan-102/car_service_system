
const API = "";

// ==========================================
// 1. ДАННЫЕ, ПОЛУЧЕННЫЕ ОТ JINJA2
// ==========================================

let dashboardData = {};

try {
    const dataElement = document.getElementById("dashboard-data");
    dashboardData = JSON.parse(dataElement?.textContent || "{}");
} catch (error) {
    console.error("Ошибка чтения данных Jinja2:", error);
}

const vehiclesData = dashboardData.vehicles || [];
const refuelingData = dashboardData.refuelings || [];
const maintenanceData = dashboardData.maintenance || [];
const remindersData = dashboardData.reminders || [];

let selectedVehicleId =
    document.getElementById("vehicle-filter")?.value || "all";

let expenseChart = null;
let consumptionChart = null;


// ==========================================
// 2. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
// ==========================================

async function request(url, options = {}) {
    const response = await fetch(API + url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    if (response.status === 204) {
        return null;
    }

    const responseText = await response.text();

    let data = null;

    try {
        data = responseText ? JSON.parse(responseText) : null;
    } catch {
        throw new Error("Сервер вернул некорректный ответ");
    }

    if (!response.ok) {
        const message = data?.detail || "Ошибка выполнения запроса";

        throw new Error(
            typeof message === "string"
                ? message
                : JSON.stringify(message)
        );
    }

    return data;
}


function showError(error) {
    console.error(error);
    alert(error.message || "Произошла ошибка");
}


function formatMoney(value) {
    return Number(value || 0).toLocaleString("ru-RU") + " ₽";
}


function formatDate(value) {
    if (!value) return "Не указана";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "Не указана";
    }

    return date.toLocaleDateString("ru-RU");
}


function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}


function getRecordId(record) {
    return String(record?._id || record?.id || "");
}


function getVehicleName(vehicleId) {
    const vehicle = vehiclesData.find(
        item => getRecordId(item) === String(vehicleId)
    );

    return vehicle
        ? `${vehicle.brand} ${vehicle.model}`
        : "Автомобиль не найден";
}


function getFilteredRefuelings() {
    return refuelingData;
}


function getFilteredMaintenance() {
    return maintenanceData;
}


function getFilteredReminders() {
    return remindersData;
}


// После изменения данных просим FastAPI заново сформировать страницу.
// Благодаря этому Jinja2 выводит актуальные записи из MongoDB.

function reloadPage(anchor = "") {
    let url = "/";

    if (selectedVehicleId !== "all") {
        url += `?vehicle_id=${encodeURIComponent(selectedVehicleId)}`;
    }

    if (anchor) {
        url += `#${anchor}`;
    }

    window.location.href = url;
}


// ==========================================
// 3. ПРОГНОЗИРОВАНИЕ ТО
// ==========================================

let forecastData = [];


function getForecastStatusClass(status) {
    switch (status) {
        case "В норме":
            return "forecast-normal";

        case "Приближается":
            return "forecast-warning";

        case "Наступило":
            return "forecast-due";

        case "Просрочено":
            return "forecast-overdue";

        default:
            return "forecast-normal";
    }
}


function getForecastProgress(item) {
    const currentMileage = Number(item.current_mileage || 0);
    const lastMileage = Number(item.last_service_mileage || 0);
    const mileageInterval = Number(item.interval_km || 0);

    let mileageProgress = 0;

    if (mileageInterval > 0 && item.last_service_found) {
        const usedMileage = Math.max(
            0,
            currentMileage - lastMileage
        );

        mileageProgress =
            (usedMileage / mileageInterval) * 100;
    }

    let timeProgress = 0;

    const intervalDays = Number(item.interval_days || 0);

    if (intervalDays > 0 && item.last_service_date) {
        const lastServiceDate = new Date(item.last_service_date);

        if (!Number.isNaN(lastServiceDate.getTime())) {
            const daysPassed =
                (new Date() - lastServiceDate) /
                (1000 * 60 * 60 * 24);

            timeProgress =
                (daysPassed / intervalDays) * 100;
        }
    }

    const progress = Math.max(
        mileageProgress,
        timeProgress
    );

    return Math.min(
        100,
        Math.max(0, Math.round(progress))
    );
}


function getForecastDateText(item) {
    if (!item.predicted_date) {
        return "Недостаточно данных для прогноза даты";
    }

    return formatDate(item.predicted_date);
}


function getForecastRemainingText(item) {
    if (Number(item.overdue_km) > 0) {
        return `Превышение интервала: ${item.overdue_km} км`;
    }

    if (Number(item.remaining_km) === 0) {
        return "Пора проводить обслуживание";
    }

    return `Осталось ${Number(item.remaining_km).toLocaleString("ru-RU")} км`;
}


function renderForecast() {
    const list = document.getElementById("forecast-list");
    const title = document.getElementById("forecast-vehicle-title");

    if (!list) return;

    list.innerHTML = "";

    if (selectedVehicleId === "all") {
        if (title) {
            title.textContent = "Прогнозы для всех автомобилей";
        }
    } else {
        if (title) {
            title.textContent =
                `Автомобиль: ${getVehicleName(selectedVehicleId)}`;
        }
    }

    if (forecastData.length === 0) {
        list.innerHTML =
            "<p>Нет данных для построения прогноза.</p>";
        return;
    }

    forecastData.forEach(vehicle => {
        const heading = document.createElement("div");

        heading.className = "forecast-vehicle-heading";

        heading.innerHTML = `
            <h3>${escapeHtml(vehicle.vehicle)}</h3>

            <p>
                Текущий пробег:
                <strong>
                    ${Number(vehicle.current_mileage).toLocaleString("ru-RU")} км
                </strong>
            </p>

            <p>
                Средний суточный пробег:
                <strong>
                    ${vehicle.average_daily_mileage != null
                        ? Number(vehicle.average_daily_mileage).toLocaleString("ru-RU") + " км"
                        : "Недостаточно данных"}
                </strong>
            </p>
        `;

        list.appendChild(heading);

        (vehicle.forecast || []).forEach(item => {
            const progress = getForecastProgress(item);
            const statusClass = getForecastStatusClass(item.status);

            const lastServiceText = item.last_service_found
                ? `${formatDate(item.last_service_date)}, ${Number(item.last_service_mileage).toLocaleString("ru-RU")} км`
                : "История обслуживания отсутствует";

            const card = document.createElement("div");

            card.className =
                `data-item forecast-card ${statusClass}`;

            card.innerHTML = `
                <div class="forecast-card-header">
                    <strong>${escapeHtml(item.title)}</strong>

                    <span class="forecast-status ${statusClass}">
                        ${escapeHtml(item.status)}
                    </span>
                </div>

                <div class="forecast-main-value">
                    ${getForecastRemainingText(item)}
                </div>

                <p>
                    Последнее обслуживание:
                    <strong>${escapeHtml(lastServiceText)}</strong>
                </p>

                <p>
                    Следующее обслуживание:
                    <strong>
                        ${Number(item.next_service_mileage).toLocaleString("ru-RU")} км
                    </strong>
                </p>

                <p>
                    Примерная дата:
                    <strong>${escapeHtml(getForecastDateText(item))}</strong>
                </p>

                <div class="forecast-progress">
                    <div class="forecast-progress-label">
                        <span>Использовано интервала</span>
                        <strong>${progress}%</strong>
                    </div>

                    <div class="forecast-progress-track">
                        <div
                            class="forecast-progress-fill ${statusClass}"
                            style="width: ${progress}%">
                        </div>
                    </div>
                </div>

                <p>
                    Интервал:
                    ${Number(item.interval_km).toLocaleString("ru-RU")} км
                    /
                    ${Number(item.interval_days)} дней
                </p>
            `;

            list.appendChild(card);
        });
    });
}


async function loadForecast() {
    const list = document.getElementById("forecast-list");

    if (!list) return;

    try {
        let url = "/maintenance/forecast";

        if (selectedVehicleId !== "all") {
            url += `?vehicle_id=${encodeURIComponent(selectedVehicleId)}`;
        }

        const result = await request(url);

        if (result.vehicles) {
            forecastData = result.vehicles;
        } else if (result.vehicle_id) {
            forecastData = [result];
        } else {
            forecastData = [];
        }

        renderForecast();

    } catch (error) {
        console.error("Ошибка загрузки прогноза:", error);

        list.innerHTML = `
            <p>Не удалось загрузить прогнозы ТО.</p>
            <p>${escapeHtml(error.message)}</p>
        `;
    }
}


async function generateForecastReminders() {
    const message = document.getElementById("forecast-message");
    const button = document.getElementById(
        "generate-forecast-reminders"
    );

    try {
        if (button) button.disabled = true;

        let url = "/maintenance/forecast/reminders";

        if (selectedVehicleId !== "all") {
            url += `?vehicle_id=${encodeURIComponent(selectedVehicleId)}`;
        }

        const result = await request(url, {
            method: "POST"
        });

        if (message) {
            message.textContent =
                `${result.message}. Создано: ${result.created_count}. ` +
                `Пропущено: ${result.skipped_count}.`;
        }

        alert(
            `Обработка завершена!\n` +
            `Создано напоминаний: ${result.created_count}\n` +
            `Пропущено: ${result.skipped_count}`
        );

        reloadPage("reminders");

    } catch (error) {
        showError(error);

    } finally {
        if (button) button.disabled = false;
    }
}


// ==========================================
// 4. РЕДАКТИРОВАНИЕ ЗАПРАВОК
// ==========================================

async function editRefueling(id) {
    const item = refuelingData.find(
        record => getRecordId(record) === id
    );

    if (!item) {
        throw new Error("Заправка не найдена");
    }

    const mileage = prompt("Пробег автомобиля:", item.mileage);
    if (mileage === null) return;

    const liters = prompt("Количество литров:", item.liters);
    if (liters === null) return;

    const price = prompt("Цена за литр:", item.price_per_liter);
    if (price === null) return;

    const values = {
        mileage: Number(mileage),
        liters: Number(liters),
        price_per_liter: Number(price),
        is_full_tank: confirm("Заправка была до полного бака?")
    };

    if (
        !Number.isFinite(values.mileage) ||
        values.mileage < 0 ||
        !Number.isFinite(values.liters) ||
        values.liters <= 0 ||
        !Number.isFinite(values.price_per_liter) ||
        values.price_per_liter <= 0
    ) {
        throw new Error("Проверь введённые числовые значения");
    }

    await request(`/refuelings/${id}`, {
        method: "PUT",
        body: JSON.stringify(values)
    });

    alert("Заправка успешно обновлена");
    reloadPage("refuelings");
}


async function deleteRefueling(id) {
    if (!confirm("Удалить эту запись о заправке?")) return;

    await request(`/refuelings/${id}`, {
        method: "DELETE"
    });

    alert("Заправка удалена");
    reloadPage("refuelings");
}


// ==========================================
// 5. РЕДАКТИРОВАНИЕ ОБСЛУЖИВАНИЯ
// ==========================================

async function editMaintenance(id) {
    const item = maintenanceData.find(
        record => getRecordId(record) === id
    );

    if (!item) {
        throw new Error("Запись ТО не найдена");
    }

    const serviceType = prompt(
        "Вид обслуживания:",
        item.service_type
    );

    if (serviceType === null) return;

    const mileage = prompt(
        "Пробег:",
        item.mileage
    );

    if (mileage === null) return;

    const description = prompt(
        "Описание выполненных работ:",
        item.description || ""
    );

    if (description === null) return;

    const laborCost = prompt(
        "Стоимость работ:",
        item.labor_cost
    );

    if (laborCost === null) return;

    const partsText = prompt(
        "Заменённые детали в формате JSON:",
        JSON.stringify(item.replaced_parts || [], null, 2)
    );

    if (partsText === null) return;

    let parts;

    try {
        parts = JSON.parse(partsText);
    } catch {
        throw new Error(
            "Неверный формат JSON заменённых деталей"
        );
    }

    if (!Array.isArray(parts)) {
        throw new Error(
            "Список деталей должен быть массивом"
        );
    }

    const values = {
        service_type: serviceType.trim(),
        mileage: Number(mileage),
        description,
        labor_cost: Number(laborCost),
        replaced_parts: parts
    };

    if (
        !values.service_type ||
        !Number.isFinite(values.mileage) ||
        values.mileage < 0 ||
        !Number.isFinite(values.labor_cost) ||
        values.labor_cost < 0
    ) {
        throw new Error("Проверь введённые данные");
    }

    await request(`/maintenance/${id}`, {
        method: "PUT",
        body: JSON.stringify(values)
    });

    alert("Запись ТО успешно обновлена");
    reloadPage("maintenance");
}


async function deleteMaintenance(id) {
    if (!confirm("Удалить запись об обслуживании?")) return;

    await request(`/maintenance/${id}`, {
        method: "DELETE"
    });

    alert("Запись ТО удалена");
    reloadPage("maintenance");
}


// ==========================================
// 6. РЕДАКТИРОВАНИЕ НАПОМИНАНИЙ
// ==========================================

async function editReminder(id) {
    const item = remindersData.find(
        reminder => getRecordId(reminder) === id
    );

    if (!item) {
        throw new Error("Напоминание не найдено");
    }

    const title = prompt(
        "Название напоминания:",
        item.title
    );

    if (title === null) return;

    const description = prompt(
        "Описание:",
        item.description || ""
    );

    if (description === null) return;

    const dueMileage = prompt(
        "Плановый пробег:",
        item.due_mileage ?? ""
    );

    if (dueMileage === null) return;

    const dueDate = prompt(
        "Дата выполнения (ГГГГ-ММ-ДД):",
        item.due_date ? item.due_date.slice(0, 10) : ""
    );

    if (dueDate === null) return;

    const values = {
        title: title.trim(),
        description,
        due_mileage: dueMileage.trim()
            ? Number(dueMileage)
            : null,
        due_date: dueDate.trim()
            ? new Date(dueDate + "T00:00:00").toISOString()
            : null
    };

    if (!values.title) {
        throw new Error(
            "Название напоминания не может быть пустым"
        );
    }

    if (
        values.due_mileage !== null &&
        (
            !Number.isFinite(values.due_mileage) ||
            values.due_mileage < 0
        )
    ) {
        throw new Error("Проверь плановый пробег");
    }

    if (
        values.due_date !== null &&
        Number.isNaN(new Date(values.due_date).getTime())
    ) {
        throw new Error("Проверь дату напоминания");
    }

    if (
        values.due_date === null &&
        values.due_mileage === null
    ) {
        throw new Error(
            "Укажи дату или плановый пробег"
        );
    }

    await request(`/reminders/${id}`, {
        method: "PUT",
        body: JSON.stringify(values)
    });

    alert("Напоминание обновлено");
    reloadPage("reminders");
}


async function completeReminder(id) {
    await request(`/reminders/${id}`, {
        method: "PUT",
        body: JSON.stringify({
            is_completed: true
        })
    });

    alert("Напоминание отмечено как выполненное");
    reloadPage("reminders");
}


async function deleteReminder(id) {
    if (!confirm("Удалить напоминание?")) return;

    await request(`/reminders/${id}`, {
        method: "DELETE"
    });

    alert("Напоминание удалено");
    reloadPage("reminders");
}


// ==========================================
// 7. ГРАФИК РАСХОДОВ
// ==========================================

function renderExpenseChart() {
    const canvas = document.getElementById("expense-chart");

    if (!canvas || typeof Chart === "undefined") return;

    const fuelExpenses = refuelingData.reduce(
        (sum, item) => sum + Number(item.total_cost || 0),
        0
    );

    const maintenanceExpenses = maintenanceData.reduce(
        (sum, item) => sum + Number(item.total_cost || 0),
        0
    );

    if (expenseChart) {
        expenseChart.destroy();
    }

    expenseChart = new Chart(canvas, {
        type: "doughnut",

        data: {
            labels: ["Топливо", "ТО и ремонт"],

            datasets: [{
                data: [
                    fuelExpenses,
                    maintenanceExpenses
                ],
                backgroundColor: [
                    "#2563eb",
                    "#16a34a"
                ],
                borderWidth: 2
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    position: "bottom"
                },

                tooltip: {
                    callbacks: {
                        label: context =>
                            context.label + ": " +
                            formatMoney(context.raw)
                    }
                }
            }
        }
    });
}


// ==========================================
// 8. РАСЧЁТ РАСХОДА ТОПЛИВА
// ==========================================

function calculateConsumption(records) {
    const sortedRecords = [...records].sort(
        (a, b) => Number(a.mileage) - Number(b.mileage)
    );

    const points = [];
    let previousFullTankIndex = -1;

    sortedRecords.forEach((record, index) => {
        if (!record.is_full_tank) return;

        if (previousFullTankIndex !== -1) {
            const previousRecord =
                sortedRecords[previousFullTankIndex];

            const distance =
                Number(record.mileage) -
                Number(previousRecord.mileage);

            let liters = 0;

            for (
                let i = previousFullTankIndex + 1;
                i <= index;
                i++
            ) {
                liters += Number(
                    sortedRecords[i].liters || 0
                );
            }

            if (distance > 0) {
                points.push({
                    mileage: Number(record.mileage),

                    consumption: Number(
                        (liters / distance * 100).toFixed(2)
                    )
                });
            }
        }

        previousFullTankIndex = index;
    });

    return points;
}


// ==========================================
// 9. ГРАФИК РАСХОДА ТОПЛИВА
// ==========================================

function renderConsumptionChart() {
    const canvas = document.getElementById("consumption-chart");

    if (!canvas || typeof Chart === "undefined") return;

    let datasets = [];
    let labels = [];

    if (selectedVehicleId === "all") {
        vehiclesData.forEach(vehicle => {
            const vehicleId = getRecordId(vehicle);

            const records = refuelingData.filter(
                item => String(item.vehicle_id) === vehicleId
            );

            const points = calculateConsumption(records);

            points.forEach(point => {
                if (!labels.includes(point.mileage)) {
                    labels.push(point.mileage);
                }
            });

            datasets.push({
                label: `${vehicle.brand} ${vehicle.model}`,
                data: points,
                borderWidth: 2,
                tension: 0.3,
                pointRadius: 4,
                fill: false
            });
        });

        labels.sort((a, b) => a - b);

        datasets = datasets.map(dataset => {
            const valuesByMileage = new Map(
                dataset.data.map(point => [
                    point.mileage,
                    point.consumption
                ])
            );

            return {
                ...dataset,

                data: labels.map(mileage =>
                    valuesByMileage.has(mileage)
                        ? valuesByMileage.get(mileage)
                        : null
                )
            };
        });

    } else {
        const points = calculateConsumption(refuelingData);

        labels = points.map(point => point.mileage);

        datasets = [{
            label: "Расход топлива, л/100 км",

            data: points.map(point => point.consumption),

            borderColor: "#2563eb",
            backgroundColor: "rgba(37, 99, 235, 0.12)",

            pointRadius: 5,
            tension: 0.3,
            fill: true
        }];
    }

    if (consumptionChart) {
        consumptionChart.destroy();
    }

    consumptionChart = new Chart(canvas, {
        type: "line",

        data: {
            labels: labels.map(value => `${value} км`),
            datasets
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,
            spanGaps: false,

            plugins: {
                legend: {
                    display: true
                }
            },

            scales: {
                y: {
                    beginAtZero: true,

                    title: {
                        display: true,
                        text: "Литров на 100 км"
                    }
                },

                x: {
                    title: {
                        display: true,
                        text: "Пробег автомобиля"
                    }
                }
            }
        }
    });
}


// ==========================================
// 10. ФОРМЫ ДОБАВЛЕНИЯ
// ==========================================

document
    .getElementById("vehicle-form")
    ?.addEventListener("submit", async event => {
        event.preventDefault();

        const form = event.target;
        const values = Object.fromEntries(
            new FormData(form)
        );

        values.year = Number(values.year);
        values.mileage = Number(values.mileage);

        try {
            await request("/vehicles/", {
                method: "POST",
                body: JSON.stringify(values)
            });

            alert("Автомобиль добавлен");
            reloadPage("vehicles");

        } catch (error) {
            showError(error);
        }
    });


document
    .getElementById("refueling-form")
    ?.addEventListener("submit", async event => {
        event.preventDefault();

        const form = event.target;
        const values = Object.fromEntries(
            new FormData(form)
        );

        values.mileage = Number(values.mileage);
        values.liters = Number(values.liters);
        values.price_per_liter = Number(
            values.price_per_liter
        );

        values.is_full_tank =
            form.elements.is_full_tank.checked;

        try {
            await request("/refuelings/", {
                method: "POST",
                body: JSON.stringify(values)
            });

            alert("Заправка добавлена");
            reloadPage("refuelings");

        } catch (error) {
            showError(error);
        }
    });


document
    .getElementById("maintenance-form")
    ?.addEventListener("submit", async event => {
        event.preventDefault();

        const form = event.target;
        const values = Object.fromEntries(
            new FormData(form)
        );

        values.mileage = Number(values.mileage);
        values.labor_cost = Number(values.labor_cost);

        // На форме пока нет отдельного ввода деталей.
        values.replaced_parts = [];

        try {
            await request("/maintenance/", {
                method: "POST",
                body: JSON.stringify(values)
            });

            alert("Запись об обслуживании добавлена");
            reloadPage("maintenance");

        } catch (error) {
            showError(error);
        }
    });


document
    .getElementById("reminder-form")
    ?.addEventListener("submit", async event => {
        event.preventDefault();

        const form = event.target;
        const values = Object.fromEntries(
            new FormData(form)
        );

        if (values.due_mileage) {
            values.due_mileage = Number(
                values.due_mileage
            );
        } else {
            values.due_mileage = null;
        }

        if (values.due_date) {
            values.due_date = new Date(
                values.due_date
            ).toISOString();
        } else {
            values.due_date = null;
        }

        if (
            values.due_date === null &&
            values.due_mileage === null
        ) {
            alert("Укажи дату или плановый пробег напоминания");
            return;
        }

        try {
            await request("/reminders/", {
                method: "POST",
                body: JSON.stringify(values)
            });

            alert("Напоминание создано");
            reloadPage("reminders");

        } catch (error) {
            showError(error);
        }
    });


// ==========================================
// 11. ПЕРЕКЛЮЧЕНИЕ АВТОМОБИЛЯ
// ==========================================

document
    .getElementById("vehicle-filter")
    ?.addEventListener("change", event => {
        const value = event.target.value || "all";

        let url = "/";

        if (value !== "all") {
            url += `?vehicle_id=${encodeURIComponent(value)}`;
        }

        window.location.href = url;
    });


// ==========================================
// 12. КНОПКИ РЕДАКТИРОВАНИЯ И УДАЛЕНИЯ
// ==========================================

document.addEventListener("click", async event => {
    const target = event.target;

    if (!(target instanceof Element)) return;

    const button = target.closest("[data-action]");

    if (!button) return;

    const action = button.dataset.action;
    const id = button.dataset.id;

    try {
        switch (action) {
            case "delete-vehicle": {
                if (!confirm("Удалить автомобиль?")) return;

                await request(`/vehicles/${id}`, {
                    method: "DELETE"
                });

                if (selectedVehicleId === id) {
                    selectedVehicleId = "all";
                }

                alert("Автомобиль удалён");
                reloadPage("vehicles");
                break;
            }

            case "edit-refueling":
                await editRefueling(id);
                break;

            case "delete-refueling":
                await deleteRefueling(id);
                break;

            case "edit-maintenance":
                await editMaintenance(id);
                break;

            case "delete-maintenance":
                await deleteMaintenance(id);
                break;

            case "edit-reminder":
                await editReminder(id);
                break;

            case "complete-reminder":
                await completeReminder(id);
                break;

            case "delete-reminder":
                await deleteReminder(id);
                break;
        }

    } catch (error) {
        showError(error);
    }
});


// ==========================================
// 13. ЗАПУСК ГРАФИКОВ И ПРОГНОЗА
// ==========================================

document.addEventListener("DOMContentLoaded", async () => {
    renderExpenseChart();
    renderConsumptionChart();

    await loadForecast();
});


// ==========================================
// 14. СОЗДАНИЕ АВТОМАТИЧЕСКИХ НАПОМИНАНИЙ
// ==========================================

document
    .getElementById("generate-forecast-reminders")
    ?.addEventListener("click", generateForecastReminders);
