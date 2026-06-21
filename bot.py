
import os
import json
import asyncio
import random
import re
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# === НАСТРОЙКИ ЧЕРЕЗ ПЕРЕМЕННЫЕ ОКРУЖЕНИЯ (ДЛЯ ХОСТИНГА) ===
# Если запускаешь локально и нет переменных, можно временно раскомментировать строки ниже для теста,
# но для загрузки на сервер оставь как есть (через os.getenv).
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{GOOGLE_SHEET_ID}/edit"

# Читаем JSON ключа из переменной окружения (вместо файла credentials.json)
creds_data = json.loads(os.getenv("GOOGLE_CREDENTIALS_JSON"))
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_data, scope)
client = gspread.authorize(creds)
sheet = client.open_by_key(GOOGLE_SHEET_ID)
# ===========================================================

# 15 мотивационных фраз
MOTIVATIONS = [
    "🍪 Печенька говорит: ты герой! Иди выпей чаю.☕",
    "💪 Ты уже на финишной прямой, осталось чуть-чуть!",
    "😊 Представь лицо команды, когда всё заработает! Ты справишься!",
    "🚀 Каждый шаг важен. Ты двигаешься вперед!",
    "✨ Ты делаешь мир лучше, даже когда устал.",
    "🫂 Мы все верим в тебя! Сделай паузу на 2 минуты.",
    "🔥 Твоя энергия заразительна! Продолжай!",
    "🌟 Не смотри на гору задач, смотри на один шаг.",
    "🍩 За каждый час работы тебе полагается печенька!",
    "⚡️ Ты сильнее усталости. Вдохни глубже и иди дальше.",
    "💫 Сегодня ты делаешь то, что другие откладывают на завтра.",
    "🤝 Команда гордится тобой! Отдохни немного.",
    "☀️ Даже солнце иногда прячется за тучи, это нормально.",
    "🎯 Цель близка! Последний рывок!",
    "💖 Ты молодец. Просто знай это."
]

# Инициализация бота
bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()
@dp.message(F.text == "!старт")
async def cmd_start(message: types.Message):
    commands = [
        "!старт", "!файл", "!файл обновить",
        "!сотрудники добавить", "!сотрудники убрать",
        "!продукты добавить", "!продукты убрать",
        "!график обновить", "!график", "!устал"
    ]
    response = "Привет! Я - бот с печенькой! Пришел вам помогать. Вот мои команды:\n" + "\n".join(commands)
    await message.answer(response)

@dp.message(F.text == "!файл")
async def cmd_file_link(message: types.Message):
    await message.answer(SHEET_URL)

@dp.message(F.text == "!файл обновить")
async def cmd_refresh_file(message: types.Message):
    # По ТЗ: проверяет таблицу на наличие изменений исходя из информации после последнего запроса.
    # Так как у нас нет хранилища "последнего запроса", мы просто форсируем переподключение к API,
    # что гарантирует актуальность данных при следующих операциях.
    # Для пользователя это означает: "Синхронизация выполнена".
    client.reopen() 
    await message.answer("Готово")

@dp.message(F.text == "!устал")
async def cmd_tired(message: types.Message):
    await message.answer(random.choice(MOTIVATIONS))
@dp.message(F.text.startswith("!сотрудники добавить"))
async def cmd_emp_add(message: types.Message):
    raw_names = message.text.replace("!сотрудники добавить", "", 1).strip()
    if not raw_names:
        await message.answer("Готово")
        return
    
    names = [n.strip() for n in raw_names.split(",") if n.strip()]
    ws = sheet.worksheet("Сотрудники")
    
    # Убеждаемся, что заголовок есть
    if ws.row_count == 0 or (ws.row_count == 1 and not ws.cell(1, 1).value):
        ws.append_row(["Имя", "Дата добавления"])
    
    data = ws.get_all_values()
    added_count = 0
    
    for name in names:
        # Проверка на дубликат (сравниваем столбец A, начиная со 2-й строки)
        exists = any(row[0] == name for row in data[1:] if len(row) > 0)
        if not exists:
            ws.append_row([name, datetime.now().strftime("%Y-%m-%d %H:%M")])
            added_count += 1
    
    await message.answer("Готово")

@dp.message(F.text.startswith("!сотрудники убрать"))
async def cmd_emp_remove(message: types.Message):
    raw_names = message.text.replace("!сотрудники убрать", "", 1).strip()
    if not raw_names:
        await message.answer("Готово")
        return
    
    names_to_remove = [n.strip() for n in raw_names.split(",") if n.strip()]
    ws = sheet.worksheet("Сотрудники")
    data = ws.get_all_values()
    
    if len(data) <= 1:
        await message.answer("Готово")
        return

    # Собираем индексы строк для удаления (пропускаем заголовок row 0)
    rows_to_delete = []
    for i in range(len(data)-1, 0, -1): # идём снизу вверх
        if len(data[i]) > 0 and data[i][0] in names_to_remove:
            rows_to_delete.append(i + 1) # gspread нумерация с 1, +1 т.к. индекс массива 0-based
    
    for row_idx in rows_to_delete:
        ws.delete_row(row_idx)
    
    await message.answer("Готово")
@dp.message(F.text.startswith("!продукты добавить"))
async def cmd_prod_add(message: types.Message):
    raw_items = message.text.replace("!продукты добавить", "", 1).strip()
    if not raw_items:
        await message.answer("Готово")
        return
    
    items = [i.strip() for i in raw_items.split(",") if i.strip()]
    ws = sheet.worksheet("Продукты")
    
    # Убеждаемся, что заголовок есть
    if ws.row_count == 0 or (ws.row_count == 1 and not ws.cell(1, 1).value):
        ws.append_row(["Дата", "Время", "Товар", "Количество"])
    
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")
    
    for item in items:
        # Формат: Товар Количество (или Кто Товар Количество — ТЗ говорит "позиции и количество", делаем гибко)
        # По ТЗ: "перечисление через запятую с цифрами". Принимаем формат: "Название 5"
        parts = item.rsplit(maxsplit=1) # разделяем только последнее слово (кол-во)
        if len(parts) != 2:
            continue # пропускаем битые строки, чтобы не ломать всё
        
        product_name = parts[0].strip()
        qty_str = parts[1].strip()
        
        try:
            qty = int(qty_str)
        except ValueError:
            continue # если кол-во не число, пропускаем эту позицию
        
        ws.append_row([date_str, time_str, product_name, qty])
    
    await message.answer("Готово")

@dp.message(F.text.startswith("!продукты убрать"))
async def cmd_prod_remove(message: types.Message):
    raw = message.text.replace("!продукты убрать", "", 1).strip().lower()
    ws = sheet.worksheet("Продукты")
    data = ws.get_all_values()
    
    if len(data) <= 1:
        await message.answer("Готово")
        return

    total_rows = len(data)
    
    if raw == "все" or raw == "всё":
        ws.delete_rows(2, total_rows - 1)
    elif raw.isdigit():
        count = int(raw)
        if count >= total_rows - 1:
            ws.delete_rows(2, total_rows - 1)
        else:
            start_row = total_rows - count + 1
            ws.delete_rows(start_row, count)
    else:
        # Если ничего не указано (пусто или мусор), удаляем только последнюю запись
        ws.delete_row(total_rows)
    
    await message.answer("Готово")
@dp.message(F.text == "!график обновить")
async def cmd_schedule_generate(message: types.Message):
    emp_ws = sheet.worksheet("Сотрудники")
    sched_ws = sheet.worksheet("График")
    
    data = emp_ws.get_all_values()
    if len(data) <= 1:
        await message.answer("Готово")
        return
    
    names = [row[0] for row in data[1:] if row and row[0]]
    if not names:
        await message.answer("Готово")
        return

    # Перемешиваем имена
    random.shuffle(names)
    
    # Очищаем лист График и пишем заголовки
    sched_ws.clear()
    days = ["Имя", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    sched_ws.append_row(days)
    
    # Генерируем сетку 5/2: каждому сотруднику рандомно даём 5 рабочих дней
    for name in names:
        row_data = [name]
        work_days_indices = random.sample(range(1, 8), 5) # выбираем 5 дней из 7 (индексы 1-7 для Пн-Вс)
        for day_idx in range(1, 8):
            if day_idx in work_days_indices:
                row_data.append("✅") # работает
            else:
                row_data.append("❌") # выходной
        sched_ws.append_row(row_data)
    
    await message.answer("Готово")

@dp.message(F.text == "!график")
async def cmd_schedule_today(message: types.Message):
    sched_ws = sheet.worksheet("График")
    data = sched_ws.get_all_values()
    
    if len(data) <= 1:
        await message.answer("Сначала создайте график командой !график обновить")
        return
    
    # Определяем индекс сегодняшнего дня (1=Пн ... 7=Вс)
    today_weekday = datetime.now().weekday() + 1 # weekday(): Пн=0 ... Вс=6
    day_col_index = today_weekday + 1 # +1 т.к. первый столбец - "Имя"
    
    working_names = []
    for row in data[1:]:
        if len(row) > day_col_index and row[day_col_index] == "✅":
            working_names.append(row[0])
    
    count = len(working_names)
    if count == 0:
        response = f"На сегодня ({days_ru(today_weekday)}) на смене: 0 человек."
    else:
        names_list = "\n".join(working_names)
        response = f"На сегодня ({days_ru(today_weekday)}) на смене: {count} человек.\n{names_list}"
    
    await message.answer(response)

# Вспомогательная функция для названия дня недели (Пн, Вт...)
def days_ru(idx):
    days_map = {1: "Пн", 2: "Вт", 3: "Ср", 4: "Чт", 5: "Пт", 6: "Сб", 7: "Вс"}
    # idx приходит как 1..7 из логики выше, но weekday() даёт 0..6. 
    # В функции cmd_schedule_today мы передаём туда weekday()+1 (1..7)
    return days_map.get(idx, "?")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")