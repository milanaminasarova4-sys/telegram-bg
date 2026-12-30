import asyncio
import logging
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# 1. Вставьте сюда свои ключи и ссылки
TELEGRAM_TOKEN = "8887827299:AAF4aGlFLAbP2wu33T8Xvy3BRWu3Nh8Enmc"
YANDEX_FOLDER_ID = "ВАШ_ID_КАТАЛОГА_ЯНДЕКС"
YANDEX_API_KEY = "ВАШ_API_КЛЮЧ_ЯНДЕКС"
ADMIN_CHAT_ID = 8903414442  # Ваш числовой Telegram ID (узнать в @userinfobot)
GOOGLE_SHEETS_URL = "https://script.google.com/macros/s/AKfycbwc-T2-UyQxGuJCbipkf-EA21n_upPmyvX0jYts0wa49mpH7tTJXzYmU1FbirA5AnRFMQ/exec"

# 2. База знаний клиники для ИИ
CLINIC_PROMPT = """
Ты — вежливый ИИ-администратор стоматологической клиники «ДентаПлюс».
Отвечай кратко, дружелюбно и по делу, опираясь только на данные ниже.
Если вопрос сложный или медицинский, предложи нажать кнопку «Позвать администратора».

ИНФОРМАЦИЯ О КЛИНИКЕ:
- Адрес: г. Москва, ул. Садовая, д. 15, корп. 2 (3 минуты от метро «Маяковская»).
- График работы: Ежедневно с 09:00 до 21:00, без выходных.
- Телефон: +7 (495) 123-45-67.

УСЛУГИ И ЦЕНЫ:
1. Первичный осмотр и консультация — Бесплатно (при дальнейшем лечении) или 1 000 ₽.
2. Профессиональная гигиена полости рта (ультразвук + AirFlow) — 4 500 ₽.
3. Лечение кариеса (световая пломба) — от 5 200 ₽.
4. Отбеливание зубов Zoom 4 — 22 000 ₽.
5. Удаление зуба простое / сложное — 3 500 ₽ / 7 500 ₽.
6. Установка импланта «под ключ» (Южная Корея) — 35 000 ₽.

НАШИ СПЕЦИАЛИСТЫ:
- Смирнов Алексей Викторович — главный врач, стоматолог-ортопед и имплантолог. Стаж 14 лет. Специализируется на сложном протезировании и имплантации.
- Ковалева Елена Сергеевна — стоматолог-терапевт, эндодонтист. Стаж 9 лет. Лечит кариес и каналы под микроскопом без боли.
- Морозов Дмитрий Андреевич — стоматолог-хирург. Стаж 7 лет. Проводит бережное удаление зубов мудрости любой сложности.
- Волкова Анна Игоревна — врач-гигиенист и пародонтолог. Стаж 5 лет. Проводит профгигиену и отбеливание.
"""

bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()


# Состояния для пошаговой записи
class BookingState(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_service = State()


# Главное меню с кнопками
main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="💰 Услуги и цены"), KeyboardButton(text="👨‍⚕️ Наши врачи")],
        [KeyboardButton(text="📍 Адрес и график"), KeyboardButton(text="📝 Записаться на прием")],
        [KeyboardButton(text="👤 Позвать администратора")]
    ],
    resize_keyboard=True
)


# Функция отправки заявки в Google Таблицу
async def save_to_google_sheets(data: dict):
    if not GOOGLE_SHEETS_URL.startswith("https://script.google.com/macros/s/AKfycbwc-T2-UyQxGuJCbipkf-EA21n_upPmyvX0jYts0wa49mpH7tTJXzYmU1FbirA5AnRFMQ/exec"):
        return
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(GOOGLE_SHEETS_URL, json=data) as response:
                if response.status != 200:
                    logging.error(f"Ошибка записи в Google Таблицу: {response.status}")
    except Exception as e:
        logging.error(f"Не удалось подключиться к Google Таблице: {e}")


# Функция запроса к YandexGPT
async def ask_yandex_gpt(user_text: str) -> str:
    url = "https://yandex.net"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Api-Key {YANDEX_API_KEY}"
    }
    payload = {
        "modelUri": f"gpt://{YANDEX_FOLDER_ID}/yandexgpt-lite",
        "completionOptions": {"stream": False, "temperature": 0.4, "maxTokens": 1000},
        "messages": [
            {"role": "system", "text": CLINIC_PROMPT},
            {"role": "user", "text": user_text}
        ]
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers, json=payload) as response:
            if response.status == 200:
                data = await response.json()
                return data["result"]["alternatives"][0]["message"]["text"]
            return "Извините, возникла техническая заминка. Нажмите кнопку «Позвать администратора», и вам ответит оператор."


# Команда /start
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Здравствуйте! Я виртуальный ассистент клиники «ДентаПлюс» 🦷\n\n"
        "Выберите нужный раздел в меню ниже или просто напишите свой вопрос — я отвечу с помощью искусственного интеллекта.",
        reply_markup=main_kb
    )


# Обработка кнопок меню
@dp.message(F.text == "💰 Услуги и цены")
async def show_prices(message: types.Message):
    text = (
        "<b>Наши основные услуги и цены:</b>\n\n"
        "• Первичный осмотр и консультация — <b>Бесплатно</b> (при лечении) / 1 000 ₽\n"
        "• Профгигиена (ультразвук + AirFlow) — <b>4 500 ₽</b>\n"
        "• Лечение кариеса — <b>от 5 200 ₽</b>\n"
        "• Отбеливание зубов Zoom 4 — <b>22 000 ₽</b>\n"
        "• Удаление зуба — <b>от 3 500 ₽</b>\n"
        "• Имплантация «под ключ» (Корея) — <b>35 000 ₽</b>\n\n"
        "Если не нашли нужную услугу, просто напишите вопрос в чат!"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "👨‍⚕️ Наши врачи")
async def show_doctors(message: types.Message):
    text = (
        "<b>Специалисты клиники «ДентаПлюс»:</b>\n\n"
        "👨‍⚕️ <b>Смирнов Алексей Викторович</b>\nГлавный врач, ортопед-имплантолог (стаж 14 лет).\n\n"
        "👩‍⚕️ <b>Ковалева Елена Сергеевна</b>\nСтоматолог-терапевт, лечение под микроскопом (стаж 9 лет).\n\n"
        "👨‍⚕️ <b>Морозов Дмитрий Андреевич</b>\nСтоматолог-хирург, удаление зубов любой сложности (стаж 7 лет).\n\n"
        "👩‍⚕️ <b>Волкова Анна Игоревна</b>\nВрач-гигиенист и пародонтолог (стаж 5 лет)."
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "📍 Адрес и график")
async def show_address(message: types.Message):
    text = (
        "📍 <b>Адрес:</b> г. Москва, ул. Садовая, д. 15, корп. 2 (3 минуты пешком от м. «Маяковская»).\n"
        "🕒 <b>График работы:</b> Ежедневно с 09:00 до 21:00, без выходных.\n"
        "📞 <b>Телефон:</b> +7 (495) 123-45-67"
    )
    await message.answer(text, parse_mode="HTML")


# Вызов живого оператора
@dp.message(F.text == "👤 Позвать администратора")
async def call_human(message: types.Message):
    user_link = f"@{message.from_user.username}" if message.from_user.username else f"ID: {message.from_user.id}"
    await message.answer(
        "✅ Я передал ваш запрос старшему администратору.\n"
        "Живой оператор свяжется с вами в ближайшее время прямо здесь или по телефону!"
    )
    try:
        await bot.send_message(
            ADMIN_CHAT_ID,
            f"🚨 <b>Клиент просит позвать человека!</b>\n"
            f"Имя: {message.from_user.full_name}\n"
            f"Контакт: {user_link}",
            parse_mode="HTML"
        )
    except Exception as e:
        logging.error(f"Не удалось отправить уведомление админу: {e}")


# Пошаговая запись на прием
@dp.message(F.text == "📝 Записаться на прием")
async def start_booking(message: types.Message, state: FSMContext):
    await state.set_state(BookingState.waiting_for_name)
    await message.answer("Как к вам можно обращаться? Напишите ваше имя:")


@dp.message(BookingState.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(BookingState.waiting_for_phone)
    await message.answer("Укажите ваш номер телефона для связи:")


@dp.message(BookingState.waiting_for_phone)
async def process_phone(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await state.set_state(BookingState.waiting_for_service)
    await message.answer("Какая услуга вас интересует и в какое время удобнее прийти?")


@dp.message(BookingState.waiting_for_service)
async def process_service(message: types.Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    user_link = f"@{message.from_user.username}" if message.from_user.username else f"ID: {message.from_user.id}"

    # Отправляем данные в Google Таблицу
    await save_to_google_sheets({
        "name": data["name"],
        "phone": data["phone"],
        "service": message.text,
        "username": user_link
    })

    await message.answer(
        f"Спасибо, {data['name']}! Ваша заявка принята и занесена в расписание.\n"
        f"Администратор свяжется с вами по номеру <b>{data['phone']}</b> для подтверждения времени.",
        parse_mode="HTML",
        reply_markup=main_kb
    )

    try:
        await bot.send_message(
            ADMIN_CHAT_ID,
            f"📅 <b>Новая заявка на прием (сохранена в таблицу)!</b>\n"
            f"Имя: {data['name']}\n"
            f"Телефон: {data['phone']}\n"
            f"Пожелания: {message.text}\n"
            f"Клиент: {user_link}",
            parse_mode="HTML"
        )
    except Exception as e:
        logging.error(f"Ошибка отправки заявки админу: {e}")


# Обработка любых свободных вопросов через YandexGPT
@dp.message()
async def handle_free_text(message: types.Message):
    if not message.text:
        return
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")
    reply = await ask_yandex_gpt(message.text)
    await message.answer(reply)


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
