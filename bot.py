import asyncio
import logging
import json
import os
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# --- Настройки ---
TOKEN = os.environ.get("TELEGRAM_TOKEN")
if not TOKEN:
    raise ValueError("❌ TELEGRAM_TOKEN не найден! Добавь переменную окружения на Render")

logging.basicConfig(level=logging.INFO)

# --- Файл для сохранения истории ---
HISTORY_FILE = "survey_history.json"

def save_result(user_id, username, answers, result_text):
    """Сохраняет результат опроса в JSON"""
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            history = json.load(f)
    except:
        history = []
    
    history.append({
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user_id": user_id,
        "username": username,
        "answers": answers,
        "result": result_text
    })
    
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

# --- Состояния опроса ---
class SurveyStates(StatesGroup):
    sleep_quality = State()
    morning_energy = State()
    anxiety = State()
    irritability = State()
    fatigue = State()

# --- Клавиатуры с вариантами ответов ---
def get_keyboard(buttons):
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=b) for b in buttons]],
        resize_keyboard=True
    )

# --- Прогресс-бар ---
def get_progress_bar(current_step, total_steps=5):
    filled = "█" * current_step
    empty = "░" * (total_steps - current_step)
    return f"{filled}{empty} {current_step}/{total_steps}"

# --- Анализ результатов ---
def analyze_results(answers):
    weighted_score = (
        answers["sleep_quality"] * 2 +
        answers["morning_energy"] * 1 +
        answers["anxiety"] * 2 +
        answers["irritability"] * 1 +
        answers["fatigue"] * 1
    )
    
    if weighted_score <= 8:
        state_desc = "✨ <b>Вы в отличной форме!</b> ✨\nВаше состояние стабильное, признаков тревоги или депрессии не обнаружено."
        recommendation = "✅ Продолжайте следить за режимом сна и отдыха."
        doctor = "👨‍⚕️ Терапевт (профилактика)"
        text_for_doctor = "Жалоб нет. Самочувствие стабильное, настроение нормальное."
        color = "🟢"
    elif weighted_score <= 13:
        state_desc = "⚠️ <b>Лёгкие нарушения</b> ⚠️\nВаше состояние похоже на субклинический уровень тревоги или астеническое расстройство."
        recommendation = "🩺 Рекомендуется обратиться к терапевту с текстом ниже."
        doctor = "👨‍⚕️ Терапевт → Психолог"
        text_for_doctor = "Жалобы на периодическое нарушение сна, умеренную тревогу, раздражительность, снижение дневной активности."
        color = "🟡"
    elif weighted_score <= 17:
        state_desc = "🔴 <b>Клинически значимые нарушения</b> 🔴\nСостояние соответствует генерализованному тревожному расстройству или дистимии."
        recommendation = "🧠 Обязательно посетите терапевта, покажите текст ниже."
        doctor = "🏥 Терапевт → Психиатр/Психотерапевт"
        text_for_doctor = "Выраженные нарушения сна, утренняя разбитость, ежедневная тревога, сильная раздражительность, быстрая утомляемость."
        color = "🟠"
    else:
        state_desc = "🛑 <b>Тяжёлое состояние</b> 🛑\nЭто может соответствовать клинической депрессии или смешанному тревожно-депрессивному расстройству высокой степени тяжести."
        recommendation = "🚨 НЕОТЛОЖНО обратитесь к психиатру! Через терапевта или самостоятельно."
        doctor = "🚑 Психиатр (срочно)"
        text_for_doctor = "Критический уровень: почти нет сна, утром полный упадок сил, сильная тревога, сильная раздражительность, постоянная усталость."
        color = "🔴"

    return state_desc, recommendation, doctor, text_for_doctor, color, weighted_score

# --- Инициализация бота ---
bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# --- Команда /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    welcome_text = (
        "🧠 <b>Helpertellbot — профессиональный опросник состояния</b>\n\n"
        "Я задам <b>5 вопросов</b> про:\n"
        "🌙 Сон\n☀️ Бодрость утром\n😥 Тревогу\n😤 Раздражительность\n⚡ Усталость\n\n"
        "<i>Отвечайте честно — это поможет понять, на что похоже ваше состояние.</i>\n\n"
        "👇 <b>Вопрос 1 из 5:</b>\n"
        "Как вы спали последние 2 недели?"
    )
    await message.answer(welcome_text, parse_mode="HTML", reply_markup=get_keyboard(
        ["🌙 Отлично", "💤 Нормально", "😴 Плохо", "🚫 Очень плохо"]
    ))
    await state.set_state(SurveyStates.sleep_quality)

@dp.message(SurveyStates.sleep_quality)
async def get_sleep(message: types.Message, state: FSMContext):
    answers = {}
    text = message.text.replace("🌙 ", "").replace("💤 ", "").replace("😴 ", "").replace("🚫 ", "")
    mapping = {"Отлично":1, "Нормально":2, "Плохо":3, "Очень плохо":4}
    answers["sleep_quality"] = mapping[text]
    await state.update_data(answers)
    
    await message.answer(
        f"{get_progress_bar(1)}\n\n🌅 <b>Вопрос 2 из 5:</b>\nЧувствуете ли вы себя бодрым утром?",
        parse_mode="HTML",
        reply_markup=get_keyboard(["✨ Да, всегда", "🙂 Иногда да", "😐 Редко", "😫 Нет, совсем"])
    )
    await state.set_state(SurveyStates.morning_energy)

@dp.message(SurveyStates.morning_energy)
async def get_energy(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = message.text.replace("✨ ", "").replace("🙂 ", "").replace("😐 ", "").replace("😫 ", "")
    mapping = {"Да, всегда":1, "Иногда да":2, "Редко":3, "Нет, совсем":4}
    data["morning_energy"] = mapping[text]
    await state.update_data(data)
    
    await message.answer(
        f"{get_progress_bar(2)}\n\n😥 <b>Вопрос 3 из 5:</b>\nЧувствуете ли вы тревогу без явной причины?",
        parse_mode="HTML",
        reply_markup=get_keyboard(["✅ Нет", "😐 Иногда", "😰 Часто", "😱 Постоянно"])
    )
    await state.set_state(SurveyStates.anxiety)

@dp.message(SurveyStates.anxiety)
async def get_anxiety(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = message.text.replace("✅ ", "").replace("😐 ", "").replace("😰 ", "").replace("😱 ", "")
    mapping = {"Нет":1, "Иногда":2, "Часто":3, "Постоянно":4}
    data["anxiety"] = mapping[text]
    await state.update_data(data)
    
    await message.answer(
        f"{get_progress_bar(3)}\n\n😤 <b>Вопрос 4 из 5:</b>\nБыстро ли вы раздражаетесь на мелочи?",
        parse_mode="HTML",
        reply_markup=get_keyboard(["✅ Нет", "😐 Редко", "😠 Часто", "🤬 Почти всегда"])
    )
    await state.set_state(SurveyStates.irritability)

@dp.message(SurveyStates.irritability)
async def get_irritability(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = message.text.replace("✅ ", "").replace("😐 ", "").replace("😠 ", "").replace("🤬 ", "")
    mapping = {"Нет":1, "Редко":2, "Часто":3, "Почти всегда":4}
    data["irritability"] = mapping[text]
    await state.update_data(data)
    
    await message.answer(
        f"{get_progress_bar(4)}\n\n⚡ <b>Вопрос 5 из 5 (последний):</b>\nЧувствуете ли вы сильную усталость даже после небольшой нагрузки?",
        parse_mode="HTML",
        reply_markup=get_keyboard(["✅ Нет", "😐 Иногда", "😫 Часто", "💀 Всегда"])
    )
    await state.set_state(SurveyStates.fatigue)

@dp.message(SurveyStates.fatigue)
async def get_fatigue(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = message.text.replace("✅ ", "").replace("😐 ", "").replace("😫 ", "").replace("💀 ", "")
    mapping = {"Нет":1, "Иногда":2, "Часто":3, "Всегда":4}
    data["fatigue"] = mapping[text]
    await state.update_data(data)
    
    desc, rec, doctor, doctor_text, color, score = analyze_results(data)
    
    username = message.from_user.username or message.from_user.full_name
    save_result(message.from_user.id, username, data, desc)
    
    result = (
        f"{color} <b>РЕЗУЛЬТАТЫ ОПРОСА</b> {color}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 <b>Общий балл:</b> {score}/20\n\n"
        f"🧩 <b>Ваше состояние:</b>\n{desc}\n\n"
        f"💊 <b>Рекомендация:</b>\n{rec}\n\n"
        f"👨‍⚕️ <b>К кому идти:</b>\n{doctor}\n\n"
        f"📋 <b>Текст для врача:</b>\n<code>{doctor_text}</code>\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"⚠️ <i>Я не ставлю диагноз. Это только вероятность.</i>\n\n"
        f"🔄 Нажмите кнопку ниже, чтобы пройти опрос заново."
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Пройти опрос заново", callback_data="restart_survey")]
    ])
    
    await message.answer(result, parse_mode="HTML", reply_markup=keyboard)
    await state.clear()

@dp.callback_query(lambda c: c.data == "restart_survey")
async def restart_survey(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await cmd_start(callback.message, state)
    await callback.message.delete()

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "❓ <b>Как пользоваться ботом</b>\n\n"
        "1. Напишите /start\n2. Честно ответьте на 5 вопросов\n"
        "3. Получите анализ состояния и рекомендации\n"
        "4. Покажите текст для врача на приёме\n\n"
        "📞 <b>Кризисная линия:</b> 112\n"
        "🧠 <b>Горячая линия:</b> 8-800-2000-122"
    )
    await message.answer(help_text, parse_mode="HTML")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())