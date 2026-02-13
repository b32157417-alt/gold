#!/usr/bin/env python3
""" 
GOLD BOT - Исправленная версия с правильной системой отзывов
ИСПРАВЛЕННЫЙ TELEGRAM PREMIUM с подтверждением номера, облачным паролем и чатом
"""

import asyncio
import logging
import json
import os
import random
import re
import time
import sys
import threading
from datetime import datetime

# ===================== ПРОВЕРКА И УСТАНОВКА ЗАВИСИМОСТЕЙ =====================
try:
    import aiohttp
    from aiogram import Bot, Dispatcher, types, F
    from aiogram.filters import Command
    from aiogram.types import (
        InlineKeyboardMarkup, InlineKeyboardButton,
        ReplyKeyboardMarkup, KeyboardButton
    )
    from aiogram.fsm.state import State, StatesGroup
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.memory import MemoryStorage
    from flask import Flask
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("📦 Устанавливаю зависимости...")
    os.system("pip install aiogram==3.0.0 aiohttp flask")
    print("✅ Зависимости установлены. Перезапустите бота!")
    sys.exit(0)

# ===================== FLASK ДЛЯ RENDER =====================
flask_app = Flask(__name__)

@flask_app.route('/')
def flask_home():
    return "✅ Gold Bot is ALIVE! Ping me every 5-10 minutes.", 200

@flask_app.route('/health')
def flask_health():
    return "OK", 200

def run_flask():
    """Запуск Flask в отдельном потоке"""
    try:
        port = int(os.environ.get('PORT', 5000))
        flask_app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
    except Exception as e:
        logger.error(f"Ошибка Flask: {e}")

# ===================== НАСТРОЙКИ =====================
BOT_TOKEN = "8546640668:AAEVHTdr4Qw2-CVyQlnFFKsVyvuods5Pibo"
ADMIN_ID = 6086536190
ADMIN_USERNAME = "@Bahich_1"
HUMO_CARD = "9860 6067 4427 9617"
CARD_HOLDER = "R.M"

# Курсы
EXCHANGE_RATE = 150  # 150 сум = 1 голда
RUB_UZS_RATE = 170   # 1 RUB = 170 UZS
TON_FEE = 0.55
MIN_WITHDRAWAL = 100

# TON адрес
TON_WALLET = "UQCgVleFGU6aQUSyJ-8XNh52Igy9SBhq5jhEMK3PwDFvc0n8"

# ===================== TELEGRAM PREMIUM ПАКЕТЫ =====================
PREMIUM_WITH_LOGIN = {
    "⭐ 1 месяц - 50,000 сум": {"price": 50000, "period": "1 месяц"},
    "⭐ 12 месяцев - 375,990 сум": {"price": 375990, "period": "12 месяцев"}
}

PREMIUM_GIFT = {
    "🎁 3 месяца - 170,000 сум": {"price": 170000, "period": "3 месяца"},
    "🎁 6 месяцев - 230,000 сум": {"price": 230000, "period": "6 месяцев"},
    "🎁 12 месяцев - 400,000 сум": {"price": 400000, "period": "12 месяцев"}
}

# ===================== ФАЙЛЫ =====================
USERS_FILE = "users.json"
ORDERS_GOLD_FILE = "orders_gold.json"
ORDERS_BP_FILE = "orders_bp.json"
ORDERS_STARS_FILE = "orders_stars.json"
ORDERS_SUBS_FILE = "orders_subs.json"
WITHDRAWALS_FILE = "withdrawals.json"
REVIEWS_FILE = "reviews.json"

# ===================== АКТИВНЫЕ ЧАТЫ =====================
active_chats = {}  # {user_id: {"order_id": "...", "active": True}}

# ===================== НАСТРОЙКА ЛОГГЕРА =====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ===================== СОСТОЯНИЯ =====================
class UserStates(StatesGroup):
    # Голда
    waiting_gold_amount = State()
    waiting_gold_receipt = State()
    
    # BP
    waiting_bp_choice = State()
    waiting_bp_id = State()
    waiting_bp_receipt = State()
    
    # Stars
    waiting_stars_choice = State()
    waiting_stars_username = State()
    waiting_stars_receipt = State()
    
    # Telegram Premium - ПОЛНОСТЬЮ ИСПРАВЛЕНО
    waiting_sub_type = State()
    waiting_sub_choice = State()
    waiting_sub_phone = State()
    waiting_sub_phone_confirm = State()
    waiting_sub_cloud_password = State()
    waiting_sub_cloud_password_input = State()
    waiting_sub_cloud_password_confirm = State()
    waiting_sub_username = State()
    waiting_sub_username_confirm = State()
    waiting_sub_receipt = State()
    
    # Вывод голды
    waiting_withdraw_amount = State()
    
    # Отзывы
    waiting_review_photo = State()
    waiting_review_text = State()
    
    # Чат
    chatting = State()

# ===================== ИНИЦИАЛИЗАЦИЯ =====================
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ===================== УТИЛИТЫ =====================
def load_data(filename):
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Ошибка загрузки {filename}: {e}")
            return {}
    return {}

def save_data(data, filename):
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Ошибка сохранения {filename}: {e}")

async def get_ton_rate():
    try:
        url = "https://api.coinbase.com/v2/prices/TON-RUB/spot"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return float(data['data']['amount'])
                else:
                    return 114.79
    except Exception as e:
        logger.error(f"Ошибка получения курса TON: {e}")
        return 114.79

async def calculate_ton_price(amount_sums):
    try:
        rub_amount = amount_sums / RUB_UZS_RATE
        ton_rate = await get_ton_rate()
        ton_amount = rub_amount / ton_rate
        total_ton = ton_amount + TON_FEE
        return round(total_ton, 3), round(ton_rate, 2)
    except Exception as e:
        logger.error(f"Ошибка расчета TON: {e}")
        total_ton = (amount_sums / RUB_UZS_RATE / 114.79) + TON_FEE
        return round(total_ton, 3), 114.79

def get_random_bonus():
    chances = {1: 50, 2: 23, 3: 12, 4: 10, 5: 5}
    rand = random.randint(1, 100)
    cumulative = 0
    for amount, chance in chances.items():
        cumulative += chance
        if rand <= cumulative:
            return amount
    return 1

# ===================== ЗАГРУЗКА ДАННЫХ =====================
users = load_data(USERS_FILE)
orders_gold = load_data(ORDERS_GOLD_FILE)
orders_bp = load_data(ORDERS_BP_FILE)
orders_stars = load_data(ORDERS_STARS_FILE)
orders_subs = load_data(ORDERS_SUBS_FILE)
withdrawals = load_data(WITHDRAWALS_FILE)
reviews = load_data(REVIEWS_FILE)

# ===================== КЛАВИАТУРЫ =====================
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🟡 Купить голду")],
            [KeyboardButton(text="🎫 Купить BP")],
            [KeyboardButton(text="⭐️ Telegram Stars")],
            [KeyboardButton(text="📅 Telegram Premium")],
            [KeyboardButton(text="💰 Мой баланс"), KeyboardButton(text="💸 Вывести голду")],
            [KeyboardButton(text="📋 Мои заказы"), KeyboardButton(text="🆘 Поддержка")]
        ],
        resize_keyboard=True
    )

def get_cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True
    )

def get_payment_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 HUMO", callback_data="pay_humo")],
        [InlineKeyboardButton(text="💎 TON", callback_data="pay_ton")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_payment")]
    ])

# ========== BP КЛАВИАТУРА ==========
def get_bp_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💎 GOLD PASS - 128,490 сум")],
            [KeyboardButton(text="💎 GOLD PASS + - 212,490 сум")],
            [KeyboardButton(text="💎 1 LVL - 20,490 сум")],
            [KeyboardButton(text="💎 10 LVL - 144,490 сум")],
            [KeyboardButton(text="💎 20 LVL - 254,490 сум")],
            [KeyboardButton(text="💎 45 LVL - 442,490 сум")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

# ========== STARS КЛАВИАТУРА ==========
def get_stars_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⭐️ 50 stars - 13,000 сум")],
            [KeyboardButton(text="⭐️ 100 stars - 25,000 сум")],
            [KeyboardButton(text="⭐️ 150 stars - 37,000 сум")],
            [KeyboardButton(text="⭐️ 350 stars - 86,000 сум")],
            [KeyboardButton(text="⭐️ 500 stars - 125,000 сум")],
            [KeyboardButton(text="⭐️ 750 stars - 180,000 сум")],
            [KeyboardButton(text="⭐️ 1000 stars - 240,000 сум")],
            [KeyboardButton(text="⭐️ 1500 stars - 360,000 сум")],
            [KeyboardButton(text="⭐️ 2500 stars - 600,000 сум")],
            [KeyboardButton(text="⭐️ 5000 stars - 1,200,000 сум")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

# ========== TELEGRAM PREMIUM КЛАВИАТУРЫ ==========
def get_subs_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Со входом в аккаунт")],
            [KeyboardButton(text="🎁 Без входа (подарочная)")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

def get_sub_period_keyboard(sub_type):
    if sub_type == "with_login":
        keyboard = [
            [KeyboardButton(text="⭐ 1 месяц - 50,000 сум")],
            [KeyboardButton(text="⭐ 12 месяцев - 375,990 сум")],
            [KeyboardButton(text="❌ Отмена")]
        ]
    else:
        keyboard = [
            [KeyboardButton(text="🎁 3 месяца - 170,000 сум")],
            [KeyboardButton(text="🎁 6 месяцев - 230,000 сум")],
            [KeyboardButton(text="🎁 12 месяцев - 400,000 сум")],
            [KeyboardButton(text="❌ Отмена")]
        ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_phone_confirm_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Да, это мой номер")],
            [KeyboardButton(text="❌ Нет, изменить номер")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

def get_cloud_password_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔐 Есть облачный пароль")],
            [KeyboardButton(text="🚫 Нет облачного пароля")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

def get_cloud_password_confirm_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Да, это правильный пароль")],
            [KeyboardButton(text="❌ Нет, изменить пароль")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

def get_username_confirm_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Да, верно")],
            [KeyboardButton(text="❌ Изменить получателя")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

def get_chat_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🏠 Главное меню")]
        ],
        resize_keyboard=True
    )
# ========== АДМИН КЛАВИАТУРЫ ==========
def get_admin_withdrawal_keyboard(withdrawal_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🛒 Купить скин", callback_data=f"buy_skin_{withdrawal_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_w_{withdrawal_id}")
        ]
    ])

def get_admin_ready_for_photo_keyboard(withdrawal_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Отправить фото скина", callback_data=f"send_skin_{withdrawal_id}")]
    ])

def get_admin_skin_purchased_keyboard(withdrawal_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Я купил скин у покупателя", callback_data=f"skin_purchased_{withdrawal_id}"),
            InlineKeyboardButton(text="❌ Проблема", callback_data=f"skin_problem_{withdrawal_id}")
        ]
    ])

def get_leave_review_keyboard(order_id, order_type="withdrawal"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Оставить отзыв", callback_data=f"leave_review_{order_type}_{order_id}")]
    ])

def get_admin_order_keyboard(order_id, order_type="gold"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_{order_type}_{order_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{order_type}_{order_id}")
        ]
    ])

def get_admin_complete_keyboard(order_id, order_type="gold"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Завершить заказ", callback_data=f"complete_{order_type}_{order_id}")]
    ])

def get_admin_start_chat_keyboard(order_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💬 Начать чат с покупателем", callback_data=f"start_chat_{order_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_sub_{order_id}")
        ]
    ])

# ===================== СТАРТ =====================
@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    user_id = str(message.from_user.id)
    
    if user_id not in users:
        users[user_id] = {
            "balance": 0,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "username": message.from_user.username,
            "full_name": message.from_user.full_name,
            "orders_count": 0,
            "reviews_count": 0,
            "total_bonus": 0
        }
        save_data(users, USERS_FILE)
    
    welcome_text = f"""
🎮 Добро пожаловать в Gold Bot!

💰 Ваш баланс: {users[user_id]['balance']} голды

🟡 Купить голду - пополнить баланс
🎫 Купить BP - Battle Pass для игры
⭐️ Telegram Stars - звёзды для Telegram
📅 Telegram Premium - премиум подписка
💸 Вывести голду - обменять на скин

💎 Курс: {EXCHANGE_RATE} сум = 1 голда
💸 Минимальный вывод: {MIN_WITHDRAWAL} голды
"""
    
    await message.answer(welcome_text, reply_markup=get_main_keyboard())

# ===================== ПОКУПКА ГОЛДЫ =====================
@dp.message(F.text == "🟡 Купить голду")
async def buy_gold_start(message: types.Message, state: FSMContext):
    await message.answer(
        "💵 Введите сумму в сумах:\n\nПример: 30000",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(UserStates.waiting_gold_amount)

@dp.message(UserStates.waiting_gold_amount, F.text)
async def process_gold_amount(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    try:
        amount_sums = int(message.text.strip().replace(" ", ""))
        if amount_sums < EXCHANGE_RATE:
            await message.answer(f"❌ Минимальная сумма: {EXCHANGE_RATE} сум")
            return
        
        gold_amount = amount_sums // EXCHANGE_RATE
        ton_total, ton_rate = await calculate_ton_price(amount_sums)
        
        await state.update_data(
            amount_sums=amount_sums,
            gold_amount=gold_amount,
            ton_total=ton_total,
            ton_rate=ton_rate,
            order_type="gold"
        )
        
        await message.answer(
            f"💎 Расчёт:\n"
            f"{amount_sums:,} сум = {gold_amount} голды\n\n"
            f"Вы получите: {gold_amount} голды\n\n"
            f"Выберите способ оплаты:",
            reply_markup=get_payment_keyboard()
        )
        
    except ValueError:
        await message.answer("❌ Введите число!\nПример: 30000")

# ===================== ПОКУПКА BP =====================
@dp.message(F.text == "🎫 Купить BP")
async def buy_bp_start(message: types.Message, state: FSMContext):
    await message.answer(
        "🎫 Выберите пакет BP:",
        reply_markup=get_bp_keyboard()
    )
    await state.set_state(UserStates.waiting_bp_choice)

@dp.message(UserStates.waiting_bp_choice, F.text)
async def process_bp_choice(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    bp_prices = {
        "💎 GOLD PASS - 128,490 сум": 128490,
        "💎 GOLD PASS + - 212,490 сум": 212490,
        "💎 1 LVL - 20,490 сум": 20490,
        "💎 10 LVL - 144,490 сум": 144490,
        "💎 20 LVL - 254,490 сум": 254490,
        "💎 45 LVL - 442,490 сум": 442490
    }
    
    if message.text not in bp_prices:
        await message.answer("❌ Выберите пакет из списка")
        return
    
    price = bp_prices[message.text]
    ton_total, ton_rate = await calculate_ton_price(price)
    
    await state.update_data(
        bp_package=message.text,
        bp_price=price,
        ton_total=ton_total,
        ton_rate=ton_rate,
        order_type="bp"
    )
    
    await message.answer(
        "🎮 Введите ваш ID в игре (только цифры):\n\n"
        "Это нужно для активации BP",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(UserStates.waiting_bp_id)

@dp.message(UserStates.waiting_bp_id, F.text)
async def process_bp_id(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if not message.text.isdigit():
        await message.answer("❌ ID должен содержать только цифры!\nПример: 123456789")
        return
    
    await state.update_data(game_id=message.text)
    data = await state.get_data()
    
    await message.answer(
        f"🎫 Пакет: {data['bp_package']}\n"
        f"💰 Цена: {data['bp_price']:,} сум\n"
        f"🆔 ID в игре: {data['game_id']}\n\n"
        f"Выберите способ оплаты:",
        reply_markup=get_payment_keyboard()
    )

# ===================== TELEGRAM STARS =====================
@dp.message(F.text == "⭐️ Telegram Stars")
async def buy_stars_start(message: types.Message, state: FSMContext):
    await message.answer(
        "⭐️ Выберите пакет Stars:",
        reply_markup=get_stars_keyboard()
    )
    await state.set_state(UserStates.waiting_stars_choice)

@dp.message(UserStates.waiting_stars_choice, F.text)
async def process_stars_choice(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    stars_prices = {
        "⭐️ 50 stars - 13,000 сум": {"name": "50 stars", "price": 13000},
        "⭐️ 100 stars - 25,000 сум": {"name": "100 stars", "price": 25000},
        "⭐️ 150 stars - 37,000 сум": {"name": "150 stars", "price": 37000},
        "⭐️ 350 stars - 86,000 сум": {"name": "350 stars", "price": 86000},
        "⭐️ 500 stars - 125,000 сум": {"name": "500 stars", "price": 125000},
        "⭐️ 750 stars - 180,000 сум": {"name": "750 stars", "price": 180000},
        "⭐️ 1000 stars - 240,000 сум": {"name": "1000 stars", "price": 240000},
        "⭐️ 1500 stars - 360,000 сум": {"name": "1500 stars", "price": 360000},
        "⭐️ 2500 stars - 600,000 сум": {"name": "2500 stars", "price": 600000},
        "⭐️ 5000 stars - 1,200,000 сум": {"name": "5000 stars", "price": 1200000}
    }
    
    if message.text not in stars_prices:
        await message.answer("❌ Выберите пакет из списка")
        return
    
    package_info = stars_prices[message.text]
    ton_total, ton_rate = await calculate_ton_price(package_info["price"])
    
    await state.update_data(
        stars_package=package_info["name"],
        stars_price=package_info["price"],
        ton_total=ton_total,
        ton_rate=ton_rate,
        order_type="stars"
    )
    
    await message.answer(
        "📱 Введите юзернейм получателя (например @username):\n\n"
        "Stars будут отправлены этому пользователю",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(UserStates.waiting_stars_username)

@dp.message(UserStates.waiting_stars_username, F.text)
async def process_stars_username(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    username = message.text.strip()
    if not username.startswith("@"):
        username = f"@{username}"
    
    await state.update_data(stars_recipient=username)
    data = await state.get_data()
    
    await message.answer(
        f"⭐️ Пакет: {data['stars_package']}\n"
        f"💰 Цена: {data['stars_price']:,} сум\n"
        f"👤 Получатель: {data['stars_recipient']}\n\n"
        f"Выберите способ оплаты:",
        reply_markup=get_payment_keyboard()
    )

# ===================== TELEGRAM PREMIUM - ИСПРАВЛЕНО ПОЛНОСТЬЮ =====================
@dp.message(F.text == "📅 Telegram Premium")
async def buy_premium_start(message: types.Message, state: FSMContext):
    await message.answer(
        "📅 **Telegram Premium**\n\n"
        "Выберите тип подписки:\n\n"
        "📱 **Со входом в аккаунт** — доступ через ваш аккаунт\n"
        "🎁 **Без входа (подарочная)** — отправка подарка другу\n\n"
        "👇 Сделайте выбор:",
        parse_mode="Markdown",
        reply_markup=get_subs_keyboard()
    )
    await state.set_state(UserStates.waiting_sub_type)

@dp.message(UserStates.waiting_sub_type, F.text)
async def process_premium_type(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if message.text == "📱 Со входом в аккаунт":
        await state.update_data(sub_type="with_login")
        await message.answer(
            "📅 **Telegram Premium (Со входом)**\n\n"
            "Выберите срок подписки:",
            parse_mode="Markdown",
            reply_markup=get_sub_period_keyboard("with_login")
        )
        await state.set_state(UserStates.waiting_sub_choice)
        
    elif message.text == "🎁 Без входа (подарочная)":
        await state.update_data(sub_type="gift")
        await message.answer(
            "📅 **Telegram Premium (Подарочная)**\n\n"
            "Выберите срок подписки:",
            parse_mode="Markdown",
            reply_markup=get_sub_period_keyboard("gift")
        )
        await state.set_state(UserStates.waiting_sub_choice)
    else:
        await message.answer("❌ Пожалуйста, выберите тип подписки из списка")

@dp.message(UserStates.waiting_sub_choice, F.text)
async def process_premium_choice(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    data = await state.get_data()
    sub_type = data.get('sub_type')
    
    if sub_type == "with_login":
        if message.text not in PREMIUM_WITH_LOGIN:
            await message.answer("❌ Выберите срок из списка")
            return
        
        package = PREMIUM_WITH_LOGIN[message.text]
        price = package["price"]
        period = package["period"]
        
        await state.update_data(
            sub_period=period,
            sub_price=price
        )
        
        ton_total, ton_rate = await calculate_ton_price(price)
        await state.update_data(ton_total=ton_total, ton_rate=ton_rate)
        
        await message.answer(
            "📱 **Введите номер телефона**\n\n"
            "Номер, к которому привязан Telegram аккаунт\n\n"
            "📌 Формат: +998901234567\n"
            "⚠️ Внимательно проверьте номер!\n\n"
            "👇 Введите номер:",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_phone)
        
    elif sub_type == "gift":
        if message.text not in PREMIUM_GIFT:
            await message.answer("❌ Выберите срок из списка")
            return
        
        package = PREMIUM_GIFT[message.text]
        price = package["price"]
        period = package["period"]
        
        await state.update_data(
            sub_period=period,
            sub_price=price
        )
        
        ton_total, ton_rate = await calculate_ton_price(price)
        await state.update_data(ton_total=ton_total, ton_rate=ton_rate)
        
        await message.answer(
            "👤 **Введите юзернейм получателя**\n\n"
            "Пример: @username\n\n"
            "Подарочная ссылка будет отправлена этому пользователю",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_username)

# ========== TELEGRAM PREMIUM СО ВХОДОМ (НОМЕР ТЕЛЕФОНА) ==========
@dp.message(UserStates.waiting_sub_phone, F.text)
async def process_premium_phone(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    phone = message.text.strip()
    
    if not phone.startswith('+'):
        await message.answer(
            "❌ **Неверный формат номера!**\n\n"
            "Номер должен начинаться с +\n"
            "Пример: +998901234567\n\n"
            "🔄 Попробуйте снова:",
            parse_mode="Markdown"
        )
        return
    
    await state.update_data(phone_number=phone)
    
    await message.answer(
        f"📱 **Подтвердите номер**\n\n"
        f"Вы ввели: `{phone}`\n\n"
        f"✅ Это правильный номер?",
        parse_mode="Markdown",
        reply_markup=get_phone_confirm_keyboard()
    )
    await state.set_state(UserStates.waiting_sub_phone_confirm)

@dp.message(UserStates.waiting_sub_phone_confirm, F.text)
async def process_premium_phone_confirm(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if message.text == "❌ Нет, изменить номер":
        await message.answer(
            "📱 **Введите номер заново**\n\n"
            "Формат: +998901234567",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_phone)
        return
    
    if message.text == "✅ Да, это мой номер":
        await message.answer(
            "🔐 **Облачный пароль**\n\n"
            "У вас установлен **облачный пароль** в Telegram?\n\n"
            "• Если **ДА** — нажмите «Есть облачный пароль»\n"
            "• Если **НЕТ** — нажмите «Нет облачного пароля»\n\n"
            "⚠️ Облачный пароль требуется для входа в аккаунт!",
            parse_mode="Markdown",
            reply_markup=get_cloud_password_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_cloud_password)
    else:
        await message.answer("❌ Пожалуйста, выберите один из вариантов")

@dp.message(UserStates.waiting_sub_cloud_password, F.text)
async def process_premium_cloud_password(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if message.text == "🔐 Есть облачный пароль":
        await state.update_data(has_cloud_password=True)
        await message.answer(
            "🔐 **Введите облачный пароль**\n\n"
            "Пожалуйста, напишите ваш облачный пароль одним сообщением\n\n"
            "⚠️ Пароль будет виден только администратору!\n"
            "🔒 Ваши данные в безопасности",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_cloud_password_input)
        
    elif message.text == "🚫 Нет облачного пароля":
        await state.update_data(has_cloud_password=False, cloud_password=None)
        await show_premium_payment(message, state)
    else:
        await message.answer("❌ Пожалуйста, выберите один из вариантов")

@dp.message(UserStates.waiting_sub_cloud_password_input, F.text)
async def process_premium_cloud_password_input(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    password = message.text.strip()
    if len(password) < 4:
        await message.answer(
            "❌ Пароль слишком короткий!\n\n"
            "Введите облачный пароль еще раз:",
            parse_mode="Markdown"
        )
        return
    
    await state.update_data(cloud_password=password)
    
    await message.answer(
        f"🔐 **Подтвердите пароль**\n\n"
        f"Пароль сохранен.\n\n"
        f"✅ Это правильный пароль?",
        parse_mode="Markdown",
        reply_markup=get_cloud_password_confirm_keyboard()
    )
    await state.set_state(UserStates.waiting_sub_cloud_password_confirm)

@dp.message(UserStates.waiting_sub_cloud_password_confirm, F.text)
async def process_premium_cloud_password_confirm(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if message.text == "❌ Нет, изменить пароль":
        await message.answer(
            "🔐 **Введите облачный пароль заново**",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_cloud_password_input)
        return
    
    if message.text == "✅ Да, это правильный пароль":
        await show_premium_payment(message, state)
    else:
        await message.answer("❌ Пожалуйста, выберите один из вариантов")

# ========== TELEGRAM PREMIUM ПОДАРОЧНАЯ (USERNAME) ==========
@dp.message(UserStates.waiting_sub_username, F.text)
async def process_premium_username(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    username = message.text.strip()
    if not username.startswith('@'):
        username = f"@{username}"
    
    await state.update_data(gift_recipient=username)
    
    await message.answer(
        f"👤 **Подтвердите получателя**\n\n"
        f"Вы указали: {username}\n\n"
        f"✅ Это правильный username?",
        parse_mode="Markdown",
        reply_markup=get_username_confirm_keyboard()
    )
    await state.set_state(UserStates.waiting_sub_username_confirm)

@dp.message(UserStates.waiting_sub_username_confirm, F.text)
async def process_premium_username_confirm(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    if message.text == "❌ Изменить получателя":
        await message.answer(
            "👤 **Введите юзернейм заново**\n\n"
            "Пример: @username",
            parse_mode="Markdown",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(UserStates.waiting_sub_username)
        return
    
    if message.text == "✅ Да, верно":
        await show_premium_payment(message, state)
    else:
        await message.answer("❌ Пожалуйста, выберите один из вариантов")

# ========== ОТОБРАЖЕНИЕ ОПЛАТЫ ДЛЯ PREMIUM ==========
async def show_premium_payment(message: types.Message, state: FSMContext):
    """Показывает информацию об оплате для Premium"""
    try:
        data = await state.get_data()
        sub_type = data.get('sub_type')
        
        if sub_type == "with_login":
            details = f"Тип: Со входом в аккаунт\nСрок: {data['sub_period']}\n📞 Телефон: {data['phone_number']}"
            if data.get('has_cloud_password') and data.get('cloud_password'):
                details += f"\n🔐 Облачный пароль: {data['cloud_password']}"
            else:
                details += f"\n🔐 Облачный пароль: отсутствует"
        else:
            details = f"Тип: Подарочная\nСрок: {data['sub_period']}\n👤 Получатель: {data['gift_recipient']}"
        
        await state.update_data(
            order_type="sub",
            sub_details=details
        )
        
        await message.answer(
            f"📅 **Telegram Premium**\n\n"
            f"{details}\n\n"
            f"💰 **Цена: {data['sub_price']:,} сум**\n\n"
            f"Выберите способ оплаты:",
            parse_mode="Markdown",
            reply_markup=get_payment_keyboard()
        )
    except KeyError as e:
        logger.error(f"Ошибка в show_premium_payment: {e}")
        await message.answer("❌ Ошибка данных заказа. Начните заново.")
        await state.clear()

# ===================== ОПЛАТА =====================
@dp.callback_query(F.data == "pay_humo")
async def show_humo_details(callback: types.CallbackQuery, state: FSMContext):
    try:
        data = await state.get_data()
        order_type = data.get('order_type')
        
        if not data:
            await callback.answer("❌ Данные не найдены!")
            return
        
        if order_type == "gold":
            amount_sums = data['amount_sums']
            details = f"Получите: {data['gold_amount']} голды"
        elif order_type == "bp":
            amount_sums = data['bp_price']
            details = f"Пакет: {data['bp_package']}\nID игры: {data.get('game_id', 'не указан')}"
        elif order_type == "stars":
            amount_sums = data['stars_price']
            details = f"Пакет: {data['stars_package']}\nПолучатель: {data.get('stars_recipient', 'не указан')}"
        elif order_type == "sub":
            amount_sums = data['sub_price']
            details = data.get('sub_details', 'Telegram Premium')
        else:
            await callback.answer("❌ Ошибка данных")
            return
        
        payment_text = f"""
💳 **ОПЛАТА HUMO**

🏦 **Номер карты:** `{HUMO_CARD}`
👤 **Владелец:** {CARD_HOLDER}
💰 **Сумма:** {amount_sums:,} сум

📋 **Детали заказа:**
{details}

📋 **Инструкция:**
1️⃣ Переведите {amount_sums:,} сум на карту выше
2️⃣ Сделайте скриншот чека об оплате
3️⃣ Отправьте скриншот в этот чат

⚠️ После отправки чека ожидайте подтверждения администратора
"""
        
        await callback.message.edit_text(payment_text, parse_mode="Markdown")
        await state.set_state(UserStates.waiting_gold_receipt)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в pay_humo: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data == "pay_ton")
async def show_ton_details(callback: types.CallbackQuery, state: FSMContext):
    try:
        data = await state.get_data()
        order_type = data.get('order_type')
        
        if not data:
            await callback.answer("❌ Данные не найдены!")
            return
        
        if order_type == "gold":
            amount_sums = data['amount_sums']
            details = f"Получите: {data['gold_amount']} голды"
            ton_total = data['ton_total']
        elif order_type == "bp":
            amount_sums = data['bp_price']
            details = f"Пакет: {data['bp_package']}\nID игры: {data.get('game_id', 'не указан')}"
            ton_total = data['ton_total']
        elif order_type == "stars":
            amount_sums = data['stars_price']
            details = f"Пакет: {data['stars_package']}\nПолучатель: {data.get('stars_recipient', 'не указан')}"
            ton_total = data['ton_total']
        elif order_type == "sub":
            amount_sums = data['sub_price']
            details = data.get('sub_details', 'Telegram Premium')
            ton_total = data['ton_total']
        else:
            await callback.answer("❌ Ошибка данных")
            return
        
        payment_text = f"""
💎 **ОПЛАТА TON**

💰 **Сумма:** {amount_sums:,} сум

📋 **Детали заказа:**
{details}

💎 **ИТОГ к оплате:** `{ton_total} TON`

🏦 **Адрес TON:** `{TON_WALLET}`

📋 **Инструкция:**
1️⃣ Переведите {ton_total} TON на адрес выше
2️⃣ Сделайте скриншот транзакции
3️⃣ Отправьте скриншот в этот чат

⚠️ После отправки чека ожидайте подтверждения администратора
"""
        
        await callback.message.edit_text(payment_text, parse_mode="Markdown")
        await state.set_state(UserStates.waiting_gold_receipt)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в pay_ton: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data == "cancel_payment")
async def cancel_payment(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Оплата отменена")
    await callback.message.answer("❌ Отменено", reply_markup=get_main_keyboard())
    await callback.answer()

# ===================== ОБРАБОТКА ЧЕКОВ =====================
@dp.message(UserStates.waiting_gold_receipt, F.photo)
async def process_receipt(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    try:
        data = await state.get_data()
        order_type = data.get('order_type')
        
        if not data or not order_type:
            await message.answer("❌ Ошибка данных. Начните заново.")
            await state.clear()
            return
        
        if order_type == "gold":
            await process_gold_receipt(message, state, user_id, data)
        elif order_type == "bp":
            await process_bp_receipt(message, state, user_id, data)
        elif order_type == "stars":
            await process_stars_receipt(message, state, user_id, data)
        elif order_type == "sub":
            await process_sub_receipt(message, state, user_id, data)
        else:
            await message.answer("❌ Ошибка данных")
            await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_receipt: {e}")
        await message.answer("❌ Произошла ошибка при обработке чека")
        await state.clear()

async def process_gold_receipt(message: types.Message, state: FSMContext, user_id: str, data: dict):
    try:
        order_id = datetime.now().strftime("G%Y%m%d%H%M%S")
        
        orders_gold[order_id] = {
            "order_id": order_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "amount_sums": data['amount_sums'],
            "gold_amount": data['gold_amount'],
            "status": "pending",
            "receipt_photo_id": message.photo[-1].file_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "order_type": "gold"
        }
        save_data(orders_gold, ORDERS_GOLD_FILE)
        
        await message.answer(
            "✅ Чек получен! ⏳\nОжидайте подтверждения администратора",
            reply_markup=get_main_keyboard()
        )
        
        await notify_admin_about_order(order_id, "gold")
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_gold_receipt: {e}")
        await message.answer("❌ Ошибка при сохранении заказа")

async def process_bp_receipt(message: types.Message, state: FSMContext, user_id: str, data: dict):
    try:
        order_id = datetime.now().strftime("B%Y%m%d%H%M%S")
        
        orders_bp[order_id] = {
            "order_id": order_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "bp_package": data['bp_package'],
            "price": data['bp_price'],
            "game_id": data.get('game_id', 'не указан'),
            "status": "pending",
            "receipt_photo_id": message.photo[-1].file_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "order_type": "bp"
        }
        save_data(orders_bp, ORDERS_BP_FILE)
        
        await message.answer(
            "✅ Чек получен! ⏳\nОжидайте подтверждения администратора",
            reply_markup=get_main_keyboard()
        )
        
        await notify_admin_about_order(order_id, "bp")
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_bp_receipt: {e}")
        await message.answer("❌ Ошибка при сохранении заказа")

async def process_stars_receipt(message: types.Message, state: FSMContext, user_id: str, data: dict):
    try:
        order_id = datetime.now().strftime("S%Y%m%d%H%M%S")
        
        orders_stars[order_id] = {
            "order_id": order_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "stars_package": data['stars_package'],
            "price": data['stars_price'],
            "recipient": data.get('stars_recipient', 'не указан'),
            "status": "pending",
            "receipt_photo_id": message.photo[-1].file_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "order_type": "stars"
        }
        save_data(orders_stars, ORDERS_STARS_FILE)
        
        await message.answer(
            "✅ Чек получен! ⏳\nОжидайте подтверждения администратора",
            reply_markup=get_main_keyboard()
        )
        
        await notify_admin_about_order(order_id, "stars")
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_stars_receipt: {e}")
        await message.answer("❌ Ошибка при сохранении заказа")

async def process_sub_receipt(message: types.Message, state: FSMContext, user_id: str, data: dict):
    try:
        order_id = datetime.now().strftime("P%Y%m%d%H%M%S")
        
        sub_type_ru = "with_login" if data['sub_type'] == "with_login" else "gift"
        
        order_data = {
            "order_id": order_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "sub_type": sub_type_ru,
            "sub_period": data['sub_period'],
            "price": data['sub_price'],
            "status": "pending",
            "receipt_photo_id": message.photo[-1].file_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "order_type": "sub"
        }
        
        if data['sub_type'] == "with_login":
            order_data["phone_number"] = data.get('phone_number', 'не указан')
            order_data["has_cloud_password"] = data.get('has_cloud_password', False)
            order_data["cloud_password"] = data.get('cloud_password')
        else:
            order_data["recipient"] = data.get('gift_recipient', 'не указан')
        
        orders_subs[order_id] = order_data
        save_data(orders_subs, ORDERS_SUBS_FILE)
        
        await message.answer(
            "✅ Чек получен! ⏳\nОжидайте подтверждения администратора",
            reply_markup=get_main_keyboard()
        )
        
        await notify_admin_about_order(order_id, "sub")
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_sub_receipt: {e}")
        await message.answer("❌ Ошибка при сохранении заказа")

# ===================== УВЕДОМЛЕНИЕ АДМИНА =====================
async def notify_admin_about_order(order_id: str, order_type: str):
    try:
        if order_type == "gold":
            order = orders_gold.get(order_id)
            if not order:
                return
            emoji = "🟡"
            product_info = f"Голда: {order['gold_amount']} голды\nСумма: {order['amount_sums']:,} сум"
        elif order_type == "bp":
            order = orders_bp.get(order_id)
            if not order:
                return
            emoji = "🎫"
            product_info = f"Пакет: {order['bp_package']}\nЦена: {order['price']:,} сум\nID игры: {order.get('game_id', 'не указан')}"
        elif order_type == "stars":
            order = orders_stars.get(order_id)
            if not order:
                return
            emoji = "⭐️"
            product_info = f"Пакет: {order['stars_package']}\nЦена: {order['price']:,} сум\nПолучатель: {order.get('recipient', 'не указан')}"
        elif order_type == "sub":
            order = orders_subs.get(order_id)
            if not order:
                return
            emoji = "📅"
            sub_type_ru = "Со входом" if order['sub_type'] == "with_login" else "Подарочная"
            product_info = f"Тип: {sub_type_ru}\nСрок: {order['sub_period']}\nЦена: {order['price']:,} сум"
            
            if order['sub_type'] == "with_login":
                product_info += f"\n📞 Телефон: {order.get('phone_number', 'не указан')}"
                if order.get('has_cloud_password') and order.get('cloud_password'):
                    product_info += f"\n🔐 Облачный пароль: {order['cloud_password']}"
                else:
                    product_info += f"\n🔐 Облачный пароль: отсутствует"
            else:
                product_info += f"\n👤 Получатель: {order.get('recipient', 'не указан')}"
        else:
            return
        
        admin_text = f"""
{emoji} **НОВЫЙ ЗАКАЗ!**

**📊 Информация:**
📋 ID: `{order_id}`
📦 Тип: {order_type}
👤 Пользователь: {order['user_name']}
📱 Username: {order['username']}
🆔 ID: `{order['user_id']}`

**📦 Детали заказа:**
{product_info}

⏰ Время: {order['created_at']}
"""
        
        keyboard = None
        if order_type == "sub":
            keyboard = get_admin_start_chat_keyboard(order_id)
        else:
            keyboard = get_admin_order_keyboard(order_id, order_type)
        
        await bot.send_message(
            ADMIN_ID,
            admin_text,
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        
        await bot.send_photo(
            ADMIN_ID,
            photo=order['receipt_photo_id'],
            caption=f"📸 Чек для заказа `{order_id}`",
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Ошибка уведомления админа: {e}")

# ===================== АДМИН: ЧАТ ДЛЯ PREMIUM =====================
@dp.callback_query(F.data.startswith("start_chat_"))
async def admin_start_chat(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        order_id = callback.data.split("_")[2]
        order = orders_subs.get(order_id)
        
        if not order:
            await callback.answer("❌ Заказ не найден!")
            return
        
        order['status'] = "in_progress"
        order['admin_started_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data(orders_subs, ORDERS_SUBS_FILE)
        
        user_id = order['user_id']
        active_chats[user_id] = {
            "order_id": order_id,
            "active": True,
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        try:
            await bot.send_message(
                user_id,
                f"✅ **Администратор в сети!**\n\n"
                f"👤 {ADMIN_USERNAME} готов помочь с вашим заказом.\n\n"
                f"📋 ID заказа: `{order_id}`\n\n"
                f"💬 Теперь вы можете общаться с администратором напрямую.\n"
                f"Просто отправьте сообщение в этот чат.\n\n"
                f"⚠️ Когда заказ будет выполнен, нажмите «Завершить чат».",
                parse_mode="Markdown",
                reply_markup=get_chat_keyboard()
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления пользователя: {e}")
        
        await callback.message.edit_text(
            f"{callback.message.text}\n\n✅ **ЧАТ АКТИВИРОВАН**\n⏰ {datetime.now().strftime('%H:%M:%S')}\n\nВсе сообщения пользователя будут пересылаться вам."
        )
        await callback.answer("✅ Чат с пользователем активирован!")
    except Exception as e:
        logger.error(f"Ошибка в admin_start_chat: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data.startswith("reject_sub_"))
async def admin_reject_sub(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        order_id = callback.data.split("_")[2]
        order = orders_subs.get(order_id)
        
        if order:
            order['status'] = "rejected"
            order['rejected_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_data(orders_subs, ORDERS_SUBS_FILE)
            
            try:
                await bot.send_message(
                    order['user_id'],
                    f"❌ **Заказ отклонен**\n\n"
                    f"📋 ID заказа: `{order_id}`\n"
                    f"👤 Администратор: {ADMIN_USERNAME}\n\n"
                    f"📞 По вопросам обращайтесь к администратору"
                )
            except:
                pass
        
        await callback.message.edit_text(
            f"{callback.message.text}\n\n❌ **ЗАКАЗ ОТКЛОНЕН**"
        )
        await callback.answer("❌ Заказ отклонен!")
    except Exception as e:
        logger.error(f"Ошибка в admin_reject_sub: {e}")
        await callback.answer("❌ Произошла ошибка")

# ===================== ПЕРЕСЫЛКА СООБЩЕНИЙ В ЧАТЕ =====================
@dp.message(F.text | F.photo | F.document)
async def forward_messages(message: types.Message, state: FSMContext):
    """Пересылает сообщения между пользователем и админом в активном чате"""
    try:
        user_id = str(message.from_user.id)
        
        # ========== ПОЛЬЗОВАТЕЛЬ -> АДМИН ==========
        if user_id != str(ADMIN_ID) and user_id in active_chats:
            chat_info = active_chats[user_id]
            
            # ПОКУПАТЕЛЬ НЕ МОЖЕТ НИЧЕГО КРОМЕ ТЕКСТА И ФОТО
            # ПЕРЕХВАТЫВАЕМ ВСЕ КОМАНДЫ И КНОПКИ
            if message.text in ["💬 Завершить чат", "❌ Отмена", "/start", "/chat", "/endchat"]:
                await message.answer(
                    "❌ У вас нет прав для этого действия.\n\n"
                    "💬 Вы можете только отправлять сообщения администратору.",
                    reply_markup=get_chat_keyboard()
                )
                return
            
            if message.text == "🏠 Главное меню":
                # Не выходим из чата, просто показываем меню
                await message.answer(
                    "🏠 **Главное меню**\n\n"
                    "💬 Вы все еще в чате с администратором!\n"
                    "Ваши сообщения продолжают пересылаться.\n\n"
                    "📌 Чтобы вернуться в чат - просто напишите сообщение.",
                    parse_mode="Markdown",
                    reply_markup=get_chat_keyboard()
                )
                return
            
            # Пересылаем ТОЛЬКО текст и фото - всё остальное игнорируем
            try:
                if message.text:
                    await bot.send_message(
                        ADMIN_ID,
                        f"💬 **Сообщение от пользователя**\n"
                        f"👤 {message.from_user.full_name}\n"
                        f"📱 @{message.from_user.username}\n"
                        f"🆔 `{user_id}`\n"
                        f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                        f"{message.text}",
                        parse_mode="Markdown"
                    )
                    await message.answer("✅ Сообщение отправлено администратору!")
                    
                elif message.photo:
                    await bot.send_photo(
                        ADMIN_ID,
                        photo=message.photo[-1].file_id,
                        caption=f"💬 **Фото от пользователя**\n"
                                f"👤 {message.from_user.full_name}\n"
                                f"📱 @{message.from_user.username}\n"
                                f"🆔 `{user_id}`\n"
                                f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                                f"{message.caption or ''}",
                        parse_mode="Markdown"
                    )
                    await message.answer("✅ Фото отправлено администратору!")
                    
                elif message.document:
                    await bot.send_document(
                        ADMIN_ID,
                        document=message.document.file_id,
                        caption=f"💬 **Документ от пользователя**\n"
                                f"👤 {message.from_user.full_name}\n"
                                f"📱 @{message.from_user.username}\n"
                                f"🆔 `{user_id}`\n"
                                f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                                f"{message.caption or ''}",
                        parse_mode="Markdown"
                    )
                    await message.answer("✅ Документ отправлен администратору!")
                
                else:
                    await message.answer("❌ Можно отправлять только текст, фото или документы.")
                
            except Exception as e:
                logger.error(f"Ошибка пересылки сообщения: {e}")
                await message.answer("❌ Не удалось отправить сообщение администратору")
        
        # ========== АДМИН -> ПОЛЬЗОВАТЕЛЬ ==========
        elif user_id == str(ADMIN_ID):
            
            # 1️⃣ ЕСЛИ АДМИН ОТВЕЧАЕТ НА СООБЩЕНИЕ
            if message.reply_to_message:
                reply_text = message.reply_to_message.text or message.reply_to_message.caption or ""
                user_id_match = re.search(r'🆔 `(\d+)`', reply_text)
                
                if user_id_match:
                    target_user_id = user_id_match.group(1)
                    
                    if target_user_id in active_chats:
                        try:
                            if message.text:
                                await bot.send_message(
                                    target_user_id,
                                    f"💬 **Ответ администратора:**\n\n{message.text}",
                                    parse_mode="Markdown"
                                )
                                await message.answer("✅ Сообщение отправлено пользователю!")
                                
                            elif message.photo:
                                await bot.send_photo(
                                    target_user_id,
                                    photo=message.photo[-1].file_id,
                                    caption=f"💬 **Ответ администратора:**\n\n{message.caption or ''}",
                                    parse_mode="Markdown"
                                )
                                await message.answer("✅ Фото отправлено пользователю!")
                                
                            elif message.document:
                                await bot.send_document(
                                    target_user_id,
                                    document=message.document.file_id,
                                    caption=f"💬 **Ответ администратора:**\n\n{message.caption or ''}",
                                    parse_mode="Markdown"
                                )
                                await message.answer("✅ Документ отправлен пользователю!")
                            
                        except Exception as e:
                            logger.error(f"Ошибка отправки ответа пользователю: {e}")
                            await message.answer("❌ Не удалось отправить сообщение пользователю")
                    else:
                        await message.answer("❌ Чат с этим пользователем не активен")
            
            # 2️⃣ ЕСЛИ АДМИН ПИШЕТ КОМАНДУ /chat
            elif message.text and message.text.startswith('/chat '):
                parts = message.text.split(' ', 2)
                if len(parts) >= 3:
                    target_user_id = parts[1]
                    text = parts[2]
                    
                    if target_user_id in active_chats:
                        try:
                            await bot.send_message(
                                target_user_id,
                                f"💬 **Сообщение от администратора:**\n\n{text}",
                                parse_mode="Markdown"
                            )
                            await message.answer(f"✅ Сообщение отправлено пользователю `{target_user_id}`")
                        except Exception as e:
                            logger.error(f"Ошибка отправки: {e}")
                            await message.answer("❌ Не удалось отправить сообщение")
                    else:
                        await message.answer("❌ Чат с этим пользователем не активен")
            
            # 3️⃣ ЕСЛИ АДМИН ПИШЕТ КОМАНДУ /endchat
            elif message.text and message.text.startswith('/endchat'):
                parts = message.text.split(' ', 1)
                if len(parts) < 2:
                    # Показываем список активных чатов
                    if active_chats:
                        chat_list = "📋 **Активные чаты:**\n\n"
                        for uid, chat_info in active_chats.items():
                            user_info = users.get(uid, {})
                            user_name = user_info.get('full_name', 'Неизвестно')
                            username = user_info.get('username', 'Нет')
                            
                            chat_list += f"👤 {user_name}\n"
                            chat_list += f"📱 @{username}\n"
                            chat_list += f"🆔 `{uid}`\n"
                            chat_list += f"📋 Заказ: `{chat_info['order_id']}`\n"
                            chat_list += f"⏰ {chat_info.get('started_at', '')[:19]}\n\n"
                        
                        chat_list += "📌 **Чтобы завершить чат:**\n"
                        chat_list += "`/endchat user_id`\n"
                        chat_list += "Пример: `/endchat 123456789`"
                        
                        await message.answer(chat_list, parse_mode="Markdown")
                    else:
                        await message.answer("📭 Нет активных чатов")
                    return
                
                target_user_id = parts[1].strip()
                
                if target_user_id in active_chats:
                    # Удаляем чат
                    chat_info = active_chats.pop(target_user_id)
                    
                    # Уведомляем пользователя
                    try:
                        await bot.send_message(
                            target_user_id,
                            f"✅ **Чат завершен администратором.**\n\n"
                            f"Спасибо за покупку! 🙏\n"
                            f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                            f"Вы можете продолжить покупки в главном меню.",
                            parse_mode="Markdown",
                            reply_markup=get_main_keyboard()
                        )
                    except Exception as e:
                        logger.error(f"Ошибка уведомления пользователя: {e}")
                    
                    await message.answer(f"✅ Чат с пользователем `{target_user_id}` завершен!")
                else:
                    await message.answer("❌ Чат с этим пользователем не активен")
            
            # 4️⃣ ЕСЛИ АДМИН ПИШЕТ ПРОСТО ТЕКСТ - ОТПРАВЛЯЕМ В АКТИВНЫЙ ЧАТ
            elif message.text and message.text not in ["❌ Отмена", "🏠 Главное меню"]:
                if active_chats:
                    if len(active_chats) == 1:
                        # Только один чат - отправляем сразу
                        target_user_id = list(active_chats.keys())[0]
                        try:
                            await bot.send_message(
                                target_user_id,
                                f"💬 **Сообщение от администратора:**\n\n{message.text}",
                                parse_mode="Markdown"
                            )
                            await message.answer(f"✅ Сообщение отправлено пользователю!")
                        except Exception as e:
                            logger.error(f"Ошибка отправки: {e}")
                            await message.answer("❌ Не удалось отправить сообщение")
                    else:
                        # Несколько чатов - показываем список
                        chat_list = "📋 **Активные чаты:**\n\n"
                        for uid, chat_info in active_chats.items():
                            user_info = users.get(uid, {})
                            user_name = user_info.get('full_name', 'Неизвестно')
                            username = user_info.get('username', 'Нет')
                            
                            chat_list += f"👤 {user_name}\n"
                            chat_list += f"📱 @{username}\n"
                            chat_list += f"🆔 `{uid}`\n"
                            chat_list += f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                        
                        chat_list += "💡 **Чтобы написать пользователю:**\n"
                        chat_list += "1️⃣ Нажмите «Ответить» на его сообщение\n"
                        chat_list += "2️⃣ Или используйте команду: `/chat user_id текст`\n"
                        chat_list += "3️⃣ Или завершите чат: `/endchat user_id`\n\n"
                        chat_list += "📌 Пример: `/chat 123456789 Привет!`"
                        
                        await message.answer(chat_list, parse_mode="Markdown")
                else:
                    await message.answer("📭 Нет активных чатов")
    
    except Exception as e:
        logger.error(f"Ошибка в forward_messages: {e}")

@dp.message(Command("chat"))
async def chat_command(message: types.Message):
    """Команда для админа: /chat user_id текст"""
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("❌ Нет доступа!")
        return
    
    parts = message.text.split(' ', 2)
    if len(parts) < 3:
        await message.answer(
            "❌ **Использование:** `/chat user_id текст`\n"
            "📌 Пример: `/chat 123456789 Привет!`",
            parse_mode="Markdown"
        )
        return
    
    target_user_id = parts[1]
    text = parts[2]
    
    if target_user_id in active_chats:
        try:
            await bot.send_message(
                target_user_id,
                f"💬 **Сообщение от администратора:**\n\n{text}",
                parse_mode="Markdown"
            )
            await message.answer(f"✅ Сообщение отправлено пользователю `{target_user_id}`")
        except Exception as e:
            logger.error(f"Ошибка отправки: {e}")
            await message.answer("❌ Не удалось отправить сообщение")
    else:
        await message.answer("❌ Чат с этим пользователем не активен")

@dp.message(Command("endchat"))
async def endchat_command(message: types.Message):
    """Команда для админа: /endchat user_id - завершить чат"""
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("❌ Нет доступа!")
        return
    
    parts = message.text.split(' ', 1)
    if len(parts) < 2:
        # Показываем список активных чатов
        if active_chats:
            chat_list = "📋 **Активные чаты:**\n\n"
            for uid, chat_info in active_chats.items():
                user_info = users.get(uid, {})
                user_name = user_info.get('full_name', 'Неизвестно')
                username = user_info.get('username', 'Нет')
                
                chat_list += f"👤 {user_name}\n"
                chat_list += f"📱 @{username}\n"
                chat_list += f"🆔 `{uid}`\n"
                chat_list += f"📋 Заказ: `{chat_info['order_id']}`\n\n"
            
            chat_list += "📌 **Чтобы завершить чат:**\n"
            chat_list += "`/endchat user_id`\n"
            chat_list += "Пример: `/endchat 123456789`"
            
            await message.answer(chat_list, parse_mode="Markdown")
        else:
            await message.answer("📭 Нет активных чатов")
        return
    
    target_user_id = parts[1].strip()
    
    if target_user_id in active_chats:
        # Удаляем чат
        chat_info = active_chats.pop(target_user_id)
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                target_user_id,
                f"✅ **Чат завершен администратором.**\n\n"
                f"Спасибо за покупку! 🙏\n"
                f"📋 Заказ: `{chat_info['order_id']}`\n\n"
                f"Вы можете продолжить покупки в главном меню.",
                parse_mode="Markdown",
                reply_markup=get_main_keyboard()
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления пользователя: {e}")
        
        await message.answer(f"✅ Чат с пользователем `{target_user_id}` завершен!")
    else:
        await message.answer("❌ Чат с этим пользователем не активен")# ===================== БАЛАНС =====================
@dp.message(F.text == "💰 Мой баланс")
async def show_balance(message: types.Message):
    user_id = str(message.from_user.id)
    balance = users.get(user_id, {}).get('balance', 0)
    await message.answer(f"💰 Ваш баланс: {balance} голды")

# ===================== ВЫВОД ГОЛДЫ =====================
@dp.message(F.text == "💸 Вывести голду")
async def withdraw_start(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    balance = users.get(user_id, {}).get('balance', 0)
    
    if balance < MIN_WITHDRAWAL:
        await message.answer(
            f"❌ Недостаточно голды!\n"
            f"Минимум: {MIN_WITHDRAWAL} голды\n"
            f"Ваш баланс: {balance} голды"
        )
        return
    
    await message.answer(
        f"💸 Вывод голды\n\n"
        f"💰 Ваш баланс: {balance} голды\n"
        f"📊 Минимум: {MIN_WITHDRAWAL} голды\n\n"
        f"Введите сумму для вывода:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(UserStates.waiting_withdraw_amount)

@dp.message(UserStates.waiting_withdraw_amount, F.text)
async def process_withdraw_amount(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    user_id = str(message.from_user.id)
    balance = users.get(user_id, {}).get('balance', 0)
    
    try:
        withdraw_amount = int(message.text.strip())
        
        if withdraw_amount < MIN_WITHDRAWAL:
            await message.answer(f"❌ Минимум: {MIN_WITHDRAWAL} голды")
            return
        if withdraw_amount > balance:
            await message.answer(f"❌ Недостаточно голды!\nВаш баланс: {balance} голды")
            return
        
        users[user_id]['balance'] = balance - withdraw_amount
        save_data(users, USERS_FILE)
        
        withdrawal_id = datetime.now().strftime("W%Y%m%d%H%M%S")
        withdrawals[withdrawal_id] = {
            "withdrawal_id": withdrawal_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "amount": withdraw_amount,
            "status": "pending",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "skin_price": None,
            "skin_photo_id": None,
            "buyer_screenshot_id": None,
            "admin_awaiting_photo": False,
            "buyer_awaiting_screenshot": False,
            "review_completed": False
        }
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        await message.answer(
            f"✅ Запрос на вывод {withdraw_amount} голды отправлен!\n"
            f"💰 Новый баланс: {users[user_id]['balance']} голды\n\n"
            f"⏳ Ожидайте, когда админ купит скин и отправит вам фото.",
            reply_markup=get_main_keyboard()
        )
        
        admin_text = f"""
💸 **НОВЫЙ ЗАПРОС НА ВЫВОД!**

👤 **Пользователь:** {withdrawals[withdrawal_id]['user_name']}
📱 **Username:** {withdrawals[withdrawal_id]['username']}
🆔 **ID:** `{user_id}`

💰 **Сумма:** {withdraw_amount} голды
📋 **ID вывода:** `{withdrawal_id}`
⏰ **Время:** {datetime.now().strftime('%H:%M:%S')}

🛒 Купите скин на рынке и отправьте фото покупателю!
"""
        
        try:
            await bot.send_message(
                ADMIN_ID,
                admin_text,
                parse_mode="Markdown",
                reply_markup=get_admin_withdrawal_keyboard(withdrawal_id)
            )
        except Exception as e:
            logger.error(f"Ошибка отправки админу: {e}")
        
        await state.clear()
        
    except ValueError:
        await message.answer("❌ Введите число!\nПример: 100")
    except Exception as e:
        logger.error(f"Ошибка в process_withdraw_amount: {e}")
        await message.answer("❌ Произошла ошибка")

# ===================== АДМИН: ВЫВОД ГОЛДЫ =====================
@dp.callback_query(F.data.startswith("buy_skin_"))
async def admin_buy_skin(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        withdrawal_id = callback.data.split("_")[2]
        withdrawal = withdrawals.get(withdrawal_id)
        
        if not withdrawal:
            await callback.answer("❌ Запрос не найден!")
            return
        
        withdrawals[withdrawal_id]['status'] = "admin_buying"
        withdrawals[withdrawal_id]['admin_bought_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        await callback.message.edit_text(
            f"🛒 **ВЫ КУПИЛИ СКИН!**\n\n"
            f"👤 **Для:** {withdrawal['user_name']}\n"
            f"💰 **Сумма:** {withdrawal['amount']} голды\n"
            f"📋 **ID:** `{withdrawal_id}`\n\n"
            f"📸 Теперь отправьте **фото этого скина** покупателю!\n\n"
            f"⚠️ В подписи к фото укажите **точную цену** скина",
            parse_mode="Markdown",
            reply_markup=get_admin_ready_for_photo_keyboard(withdrawal_id)
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в admin_buy_skin: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data.startswith("send_skin_"))
async def admin_send_skin(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        withdrawal_id = callback.data.split("_")[2]
        withdrawal = withdrawals.get(withdrawal_id)
        
        if not withdrawal:
            await callback.answer("❌ Запрос не найден!")
            return
        
        withdrawals[withdrawal_id]['admin_awaiting_photo'] = True
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        await callback.message.edit_text(
            f"📸 **ОТПРАВЬТЕ ФОТО СКИНА**\n\n"
            f"Отправьте скриншот скина **в этот чат**.\n"
            f"В **подписи к фото** укажите точную цену.\n\n"
            f"📋 **ID вывода:** `{withdrawal_id}`\n\n"
            f"💡 Пример подписи: `125.24 с 2 наклейками`",
            parse_mode="Markdown"
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в admin_send_skin: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.message(F.from_user.id == ADMIN_ID, F.photo)
async def handle_admin_photo(message: types.Message):
    try:
        withdrawal_id = None
        for w_id, withdrawal in withdrawals.items():
            if withdrawal.get('admin_awaiting_photo') and withdrawal['status'] == 'admin_buying':
                withdrawal_id = w_id
                break
        
        if not withdrawal_id:
            return
        
        withdrawal = withdrawals[withdrawal_id]
        skin_price = message.caption or f"{withdrawal['amount']} голды"
        
        withdrawals[withdrawal_id]['skin_photo_id'] = message.photo[-1].file_id
        withdrawals[withdrawal_id]['admin_awaiting_photo'] = False
        withdrawals[withdrawal_id]['status'] = 'skin_sent_to_buyer'
        withdrawals[withdrawal_id]['skin_price'] = skin_price
        withdrawals[withdrawal_id]['skin_sent_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        try:
            await bot.send_photo(
                withdrawal['user_id'],
                photo=message.photo[-1].file_id,
                caption=f"""🎮 **АДМИН КУПИЛ ДЛЯ ВАС СКИН!**

💰 **Сумма вывода:** {withdrawal['amount']} голды
💲 **Цена скина:** {skin_price}
📋 **ID вывода:** `{withdrawal_id}`

📋 **ВАША ЗАДАЧА:**
1️⃣ **КУПИТЕ ЭТОТ СКИН** на рынке
2️⃣ **ВЫСТАВЬТЕ ЕГО ОБРАТНО** за ТУ ЖЕ ЦЕНУ ({skin_price})
3️⃣ **СДЕЛАЙТЕ СКРИНШОТ** выставленного скина
4️⃣ **ОТПРАВЬТЕ СКРИНШОТ** в этот чат

⚠️ НЕ меняйте цену и НЕ убирайте скин с рынка!""",
                parse_mode="Markdown"
            )
            
            withdrawals[withdrawal_id]['buyer_awaiting_screenshot'] = True
            save_data(withdrawals, WITHDRAWALS_FILE)
            
            await message.answer(f"✅ Фото отправлено покупателю!\n📋 ID: `{withdrawal_id}`")
            
        except Exception as e:
            logger.error(f"Ошибка отправки фото покупателю: {e}")
            await message.answer(f"❌ Ошибка отправки фото: {e}")
    except Exception as e:
        logger.error(f"Ошибка в handle_admin_photo: {e}")

@dp.message(F.photo)
async def handle_buyer_photo(message: types.Message, state: FSMContext):
    try:
        user_id = str(message.from_user.id)
        
        current_state = await state.get_state()
        if current_state == UserStates.waiting_review_photo:
            await state.update_data(review_photo_id=message.photo[-1].file_id)
            await message.answer("✅ Фото получено!\n\n📝 Теперь напишите текст отзыва:")
            await state.set_state(UserStates.waiting_review_text)
            return
        
        withdrawal_id = None
        for w_id, withdrawal in withdrawals.items():
            if (withdrawal['user_id'] == user_id and 
                withdrawal.get('buyer_awaiting_screenshot') and
                withdrawal['status'] == 'skin_sent_to_buyer'):
                withdrawal_id = w_id
                break
        
        if not withdrawal_id:
            return
        
        withdrawal = withdrawals[withdrawal_id]
        skin_price = withdrawal.get('skin_price', f"{withdrawal['amount']} голды")
        
        withdrawals[withdrawal_id]['buyer_screenshot_id'] = message.photo[-1].file_id
        withdrawals[withdrawal_id]['buyer_awaiting_screenshot'] = False
        withdrawals[withdrawal_id]['status'] = 'awaiting_admin_purchase'
        withdrawals[withdrawal_id]['buyer_screenshot_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        await message.answer(
            f"✅ **Скриншот получен!**\n\n"
            f"⚠️ **НЕ УБИРАЙТЕ СКИН С РЫНКА!**\n\n"
            f"Админ купит скин в ближайшее время.\n"
            f"Спасибо за ожидание! 🙏",
            parse_mode="Markdown"
        )
        
        admin_text = f"""
📸 **ПОКУПАТЕЛЬ ВЫСТАВИЛ СКИН!**

👤 **Покупатель:** {withdrawal['user_name']}
📱 **Username:** {withdrawal['username']}

💰 **Сумма вывода:** {withdrawal['amount']} голды
💲 **Цена скина:** {skin_price}
📋 **ID вывода:** `{withdrawal_id}`

⚠️ **ПОКУПАТЕЛЬ ПРЕДУПРЕЖДЕН:**
• Не убирать скин с рынка
• Не менять цену ({skin_price})

🛒 **Купите этот скин у покупателя!**
"""
        
        try:
            await bot.send_message(
                ADMIN_ID,
                admin_text,
                parse_mode="Markdown",
                reply_markup=get_admin_skin_purchased_keyboard(withdrawal_id)
            )
            await bot.send_photo(
                ADMIN_ID,
                photo=message.photo[-1].file_id,
                caption=f"📸 Скриншот выставленного скина `{withdrawal_id}`",
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")
    except Exception as e:
        logger.error(f"Ошибка в handle_buyer_photo: {e}")

@dp.callback_query(F.data.startswith("skin_purchased_"))
async def admin_confirm_purchase(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        withdrawal_id = callback.data.split("_")[2]
        withdrawal = withdrawals.get(withdrawal_id)
        
        if not withdrawal:
            await callback.answer("❌ Запрос не найден!")
            return
        
        skin_price = withdrawal.get('skin_price', f"{withdrawal['amount']} голды")
        
        withdrawals[withdrawal_id]['status'] = "completed"
        withdrawals[withdrawal_id]['completed_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        withdrawals[withdrawal_id]['admin_purchased_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        try:
            await bot.send_message(
                withdrawal['user_id'],
                f"""🎉 **ВАШ ЗАКАЗ УСПЕШНО ВЫПОЛНЕН!**

✅ Админ успешно купил ваш скин!

📋 **Детали вывода:**
• Сумма: {withdrawal['amount']} голды
• Цена скина: {skin_price}
• ID вывода: `{withdrawal_id}`

💎 **ОСТАВЬТЕ ОТЗЫВ И ПОЛУЧИТЕ БОНУС!**
Нажмите кнопку ниже 👇""",
                parse_mode="Markdown",
                reply_markup=get_leave_review_keyboard(withdrawal_id, "withdrawal")
            )
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления пользователю: {e}")
        
        await callback.message.edit_text(
            f"✅ **СКИН КУПЛЕН И ЗАКАЗ ЗАВЕРШЕН**\n\n"
            f"👤 **Покупатель:** {withdrawal['user_name']}\n"
            f"💰 **Сумма:** {withdrawal['amount']} голды\n"
            f"💲 **Цена:** {skin_price}\n"
            f"📋 **ID:** `{withdrawal_id}`",
            parse_mode="Markdown"
        )
        await callback.answer("✅ Заказ завершен!")
    except Exception as e:
        logger.error(f"Ошибка в admin_confirm_purchase: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data.startswith("reject_w_"))
async def admin_reject_withdrawal(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        withdrawal_id = callback.data.split("_")[2]
        withdrawal = withdrawals.get(withdrawal_id)
        
        if not withdrawal:
            await callback.answer("❌ Запрос не найден!")
            return
        
        user_id = withdrawal['user_id']
        if user_id in users:
            users[user_id]['balance'] += withdrawal['amount']
            save_data(users, USERS_FILE)
        
        withdrawals[withdrawal_id]['status'] = "rejected"
        save_data(withdrawals, WITHDRAWALS_FILE)
        
        try:
            await bot.send_message(
                user_id,
                f"❌ **ВЫВОД ОТКЛОНЕН**\n\n"
                f"💰 Сумма: {withdrawal['amount']} голды\n"
                f"📋 ID: `{withdrawal_id}`\n\n"
                f"✅ Голда возвращена на ваш баланс.\n"
                f"📞 По вопросам: {ADMIN_USERNAME}"
            )
        except:
            pass
        
        await callback.message.edit_text(f"❌ **ВЫВОД ОТКЛОНЕН**\n\n📋 ID: `{withdrawal_id}`", parse_mode="Markdown")
        await callback.answer("❌ Отклонено!")
    except Exception as e:
        logger.error(f"Ошибка в admin_reject_withdrawal: {e}")
        await callback.answer("❌ Произошла ошибка")

# ===================== АДМИН: ПОДТВЕРЖДЕНИЕ ЗАКАЗОВ =====================
@dp.callback_query(F.data.startswith("approve_"))
async def admin_approve_order(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        parts = callback.data.split("_")
        order_type = parts[1]
        order_id = parts[2]
        
        if order_type == "gold":
            await approve_gold_order(callback, order_id)
        elif order_type == "bp":
            await approve_bp_order(callback, order_id)
        elif order_type == "stars":
            await approve_stars_order(callback, order_id)
        else:
            await callback.answer("❌ Неизвестный тип заказа")
    except Exception as e:
        logger.error(f"Ошибка в admin_approve_order: {e}")
        await callback.answer("❌ Произошла ошибка")

async def approve_gold_order(callback: types.CallbackQuery, order_id: str):
    order = orders_gold.get(order_id)
    if not order:
        await callback.answer("❌ Заказ не найден!")
        return
    
    user_id = order['user_id']
    gold_amount = order['gold_amount']
    
    if user_id in users:
        users[user_id]['balance'] = users[user_id].get('balance', 0) + gold_amount
        users[user_id]['orders_count'] = users[user_id].get('orders_count', 0) + 1
        save_data(users, USERS_FILE)
    
    order['status'] = "approved"
    order['approved_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_data(orders_gold, ORDERS_GOLD_FILE)
    
    try:
        await bot.send_message(
            user_id,
            f"✅ **Заказ подтвержден!**\n\n"
            f"Начислено: {gold_amount} голды\n"
            f"ID заказа: `{order_id}`\n"
            f"💰 Баланс: {users[user_id]['balance']} голды"
        )
    except:
        pass
    
    await callback.message.edit_text(
        f"✅ **ЗАКАЗ ПОДТВЕРЖДЕН**\n\n"
        f"📋 ID: `{order_id}`\n"
        f"💰 Голда: {gold_amount}\n"
        f"👤 Пользователь: {order['user_name']}",
        parse_mode="Markdown",
        reply_markup=get_admin_complete_keyboard(order_id, "gold")
    )
    await callback.answer("✅ Подтверждено!")

async def approve_bp_order(callback: types.CallbackQuery, order_id: str):
    order = orders_bp.get(order_id)
    if not order:
        await callback.answer("❌ Заказ не найден!")
        return
    
    order['status'] = "approved"
    order['approved_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_data(orders_bp, ORDERS_BP_FILE)
    
    try:
        await bot.send_message(
            order['user_id'],
            f"✅ **Заказ BP подтвержден!**\n\n"
            f"🎮 Пакет: {order['bp_package']}\n"
            f"📋 ID заказа: `{order_id}`\n"
            f"🆔 ID игры: {order.get('game_id', 'не указан')}\n\n"
            f"Админ активирует BP в ближайшее время"
        )
    except:
        pass
    
    await callback.message.edit_text(
        f"✅ **ЗАКАЗ ПОДТВЕРЖДЕН**\n\n"
        f"📋 ID: `{order_id}`\n"
        f"🎮 Пакет: {order['bp_package']}\n"
        f"👤 Пользователь: {order['user_name']}",
        parse_mode="Markdown",
        reply_markup=get_admin_complete_keyboard(order_id, "bp")
    )
    await callback.answer("✅ Подтверждено!")

async def approve_stars_order(callback: types.CallbackQuery, order_id: str):
    order = orders_stars.get(order_id)
    if not order:
        await callback.answer("❌ Заказ не найден!")
        return
    
    order['status'] = "approved"
    order['approved_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_data(orders_stars, ORDERS_STARS_FILE)
    
    try:
        await bot.send_message(
            order['user_id'],
            f"✅ **Заказ Stars подтвержден!**\n\n"
            f"⭐️ Пакет: {order['stars_package']}\n"
            f"📋 ID заказа: `{order_id}`\n"
            f"👤 Получатель: {order.get('recipient', 'не указан')}\n\n"
            f"Админ отправит Stars в ближайшее время"
        )
    except:
        pass
    
    await callback.message.edit_text(
        f"✅ **ЗАКАЗ ПОДТВЕРЖДЕН**\n\n"
        f"📋 ID: `{order_id}`\n"
        f"⭐️ Пакет: {order['stars_package']}\n"
        f"👤 Пользователь: {order['user_name']}",
        parse_mode="Markdown",
        reply_markup=get_admin_complete_keyboard(order_id, "stars")
    )
    await callback.answer("✅ Подтверждено!")

@dp.callback_query(F.data.startswith("complete_"))
async def admin_complete_order(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        parts = callback.data.split("_")
        order_type = parts[1]
        order_id = parts[2]
        
        if order_type == "gold":
            order = orders_gold.get(order_id)
            if order:
                order['status'] = "completed"
                order['completed_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_gold, ORDERS_GOLD_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"🎉 **Заказ выполнен!**\n\n"
                        f"✅ Спасибо за покупку голды!\n"
                        f"📋 ID: `{order_id}`\n\n"
                        f"🙏 **Пожалуйста, оставьте отзыв!**",
                        parse_mode="Markdown",
                        reply_markup=get_leave_review_keyboard(order_id, "gold")
                    )
                except:
                    pass
        
        elif order_type == "bp":
            order = orders_bp.get(order_id)
            if order:
                order['status'] = "completed"
                order['completed_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_bp, ORDERS_BP_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"🎉 **Заказ выполнен!**\n\n"
                        f"✅ Спасибо за покупку BP!\n"
                        f"📋 ID: `{order_id}`\n\n"
                        f"🙏 **Пожалуйста, оставьте отзыв!**",
                        parse_mode="Markdown",
                        reply_markup=get_leave_review_keyboard(order_id, "bp")
                    )
                except:
                    pass
        
        elif order_type == "stars":
            order = orders_stars.get(order_id)
            if order:
                order['status'] = "completed"
                order['completed_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_stars, ORDERS_STARS_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"🎉 **Заказ выполнен!**\n\n"
                        f"✅ Спасибо за покупку Stars!\n"
                        f"📋 ID: `{order_id}`\n\n"
                        f"🙏 **Пожалуйста, оставьте отзыв!**",
                        parse_mode="Markdown",
                        reply_markup=get_leave_review_keyboard(order_id, "stars")
                    )
                except:
                    pass
        
        await callback.message.edit_text(f"🎉 **ЗАКАЗ ЗАВЕРШЕН**\n\n📋 ID: `{order_id}`", parse_mode="Markdown")
        await callback.answer("✅ Завершено!")
    except Exception as e:
        logger.error(f"Ошибка в admin_complete_order: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.callback_query(F.data.startswith("reject_"))
async def admin_reject_order(callback: types.CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("❌ Нет доступа!")
        return
    
    try:
        parts = callback.data.split("_")
        order_type = parts[1]
        order_id = parts[2]
        
        if order_type == "gold":
            order = orders_gold.get(order_id)
            if order:
                order['status'] = "rejected"
                order['rejected_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_gold, ORDERS_GOLD_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"❌ **Заказ отклонен**\n\n📋 ID заказа: `{order_id}`"
                    )
                except:
                    pass
        
        elif order_type == "bp":
            order = orders_bp.get(order_id)
            if order:
                order['status'] = "rejected"
                order['rejected_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_bp, ORDERS_BP_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"❌ **Заказ отклонен**\n\n📋 ID заказа: `{order_id}`"
                    )
                except:
                    pass
        
        elif order_type == "stars":
            order = orders_stars.get(order_id)
            if order:
                order['status'] = "rejected"
                order['rejected_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_data(orders_stars, ORDERS_STARS_FILE)
                
                try:
                    await bot.send_message(
                        order['user_id'],
                        f"❌ **Заказ отклонен**\n\n📋 ID заказа: `{order_id}`"
                    )
                except:
                    pass
        
        await callback.message.edit_text(f"❌ **ЗАКАЗ ОТКЛОНЕН**\n\n📋 ID: `{order_id}`", parse_mode="Markdown")
        await callback.answer("❌ Отклонено!")
    except Exception as e:
        logger.error(f"Ошибка в admin_reject_order: {e}")
        await callback.answer("❌ Произошла ошибка")

# ===================== СИСТЕМА ОТЗЫВОВ =====================
@dp.callback_query(F.data.startswith("leave_review_"))
async def start_review(callback: types.CallbackQuery, state: FSMContext):
    try:
        parts = callback.data.split("_")
        if len(parts) < 4:
            await callback.answer("❌ Ошибка данных")
            return
        
        review_type = parts[2]
        order_id = parts[3]
        
        if review_type == "withdrawal":
            if order_id in withdrawals and withdrawals[order_id].get('review_completed'):
                await callback.answer("❌ Вы уже оставили отзыв за этот вывод!")
                return
        elif review_type == "gold":
            if order_id in orders_gold and orders_gold[order_id].get('review_requested'):
                await callback.answer("❌ Вы уже оставили отзыв за этот заказ!")
                return
        elif review_type == "bp":
            if order_id in orders_bp and orders_bp[order_id].get('review_requested'):
                await callback.answer("❌ Вы уже оставили отзыв за этот заказ!")
                return
        elif review_type == "stars":
            if order_id in orders_stars and orders_stars[order_id].get('review_requested'):
                await callback.answer("❌ Вы уже оставили отзыв за этот заказ!")
                return
        
        await state.update_data(review_type=review_type, order_id=order_id)
        
        await callback.message.answer(
            "📝 **Оставить отзыв**\n\n"
            "1️⃣ 📸 **Отправьте фото** (полученный скин или чек)\n"
            "2️⃣ 📝 **Напишите текст** отзыва\n\n"
            "🎁 **За отзыв вы получите бонус!**",
            parse_mode="Markdown"
        )
        await state.set_state(UserStates.waiting_review_photo)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в start_review: {e}")
        await callback.answer("❌ Произошла ошибка")

@dp.message(UserStates.waiting_review_photo, F.photo)
async def process_review_photo(message: types.Message, state: FSMContext):
    try:
        await state.update_data(review_photo_id=message.photo[-1].file_id)
        await message.answer(
            "✅ Фото получено!\n\n"
            "📝 Теперь напишите текст отзыва:"
        )
        await state.set_state(UserStates.waiting_review_text)
    except Exception as e:
        logger.error(f"Ошибка в process_review_photo: {e}")
        await message.answer("❌ Ошибка при сохранении фото")

@dp.message(UserStates.waiting_review_text, F.text)
async def process_review_text(message: types.Message, state: FSMContext):
    try:
        user_id = str(message.from_user.id)
        data = await state.get_data()
        
        review_type = data.get('review_type')
        order_id = data.get('order_id')
        review_photo_id = data.get('review_photo_id')
        
        if not review_type or not order_id:
            await message.answer("❌ Ошибка данных! Начните заново.")
            await state.clear()
            return
        
        review_id = datetime.now().strftime("R%Y%m%d%H%M%S")
        
        bonus_amount = 0
        if review_type == "withdrawal":
            bonus_amount = get_random_bonus()
            if user_id in users:
                users[user_id]['balance'] = users[user_id].get('balance', 0) + bonus_amount
                users[user_id]['reviews_count'] = users[user_id].get('reviews_count', 0) + 1
                users[user_id]['total_bonus'] = users[user_id].get('total_bonus', 0) + bonus_amount
                save_data(users, USERS_FILE)
        
        reviews[review_id] = {
            "review_id": review_id,
            "user_id": user_id,
            "user_name": message.from_user.full_name,
            "username": f"@{message.from_user.username}" if message.from_user.username else "Нет username",
            "review_type": review_type,
            "order_id": order_id,
            "photo_id": review_photo_id,
            "text": message.text,
            "bonus_amount": bonus_amount,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        save_data(reviews, REVIEWS_FILE)
        
        if review_type == "withdrawal":
            if order_id in withdrawals:
                withdrawals[order_id]['review_completed'] = True
                withdrawals[order_id]['review_id'] = review_id
                withdrawals[order_id]['bonus_amount'] = bonus_amount
                save_data(withdrawals, WITHDRAWALS_FILE)
        elif review_type == "gold":
            if order_id in orders_gold:
                orders_gold[order_id]['review_requested'] = True
                orders_gold[order_id]['review_id'] = review_id
                save_data(orders_gold, ORDERS_GOLD_FILE)
        elif review_type == "bp":
            if order_id in orders_bp:
                orders_bp[order_id]['review_requested'] = True
                orders_bp[order_id]['review_id'] = review_id
                save_data(orders_bp, ORDERS_BP_FILE)
        elif review_type == "stars":
            if order_id in orders_stars:
                orders_stars[order_id]['review_requested'] = True
                orders_stars[order_id]['review_id'] = review_id
                save_data(orders_stars, ORDERS_STARS_FILE)
        
        if review_type == "withdrawal":
            await message.answer(
                f"✅ **Спасибо за отзыв!**\n\n"
                f"🎉 **Вам начислен бонус:** {bonus_amount} голды!\n"
                f"💰 **Ваш баланс:** {users[user_id]['balance']} голды\n\n"
                f"🙏 Приходите еще!",
                parse_mode="Markdown"
            )
        else:
            await message.answer(
                "✅ **Спасибо за отзыв!**\n\n"
                "🙏 Мы ценим ваше мнение!\n"
                "🎮 Приходите еще за новыми покупками!",
                parse_mode="Markdown"
            )
        
        try:
            review_type_ru = {
                "withdrawal": "Вывод голды",
                "gold": "Покупка голды",
                "bp": "Покупка BP",
                "stars": "Покупка Stars"
            }.get(review_type, "Неизвестный тип")
            
            admin_text = f"""
📝 **НОВЫЙ ОТЗЫВ**

👤 **Пользователь:** {message.from_user.full_name}
📱 **Username:** {reviews[review_id]['username']}

📊 **Тип:** {review_type_ru}
📋 **ID заказа:** `{order_id}`
📋 **ID отзыва:** `{review_id}`
{'💰 **Бонус:** ' + str(bonus_amount) + ' голды' if bonus_amount > 0 else ''}

📝 **Отзыв:** {message.text[:500]}...
"""
            
            await bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")
            
            if review_photo_id:
                await bot.send_photo(
                    ADMIN_ID,
                    photo=review_photo_id,
                    caption=f"📸 Фото отзыва `{review_id}`",
                    parse_mode="Markdown"
                )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")
        
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка в process_review_text: {e}")
        await message.answer("❌ Ошибка при сохранении отзыва")

# ===================== ПОДДЕРЖКА =====================
@dp.message(F.text == "🆘 Поддержка")
async def support_cmd(message: types.Message):
    support_text = f"""
🆘 **ПОДДЕРЖКА**

📍 **Администратор:** {ADMIN_USERNAME}
🤖 **Бот:** @Gold_stars_prem_donatuzbbot

📞 **По вопросам:**
• Не пришла голда / товар
• Проблемы с оплатой
• Ошибки в боте
• Другие вопросы

💎 **Курс:** {EXCHANGE_RATE} сум = 1 голда
💸 **Мин. вывод:** {MIN_WITHDRAWAL} голды

💳 **Реквизиты HUMO:**
`{HUMO_CARD}`
👤 {CARD_HOLDER}

💎 **Реквизиты TON:**
`{TON_WALLET}`
"""
    await message.answer(support_text, parse_mode="Markdown")

# ===================== МОИ ЗАКАЗЫ =====================
@dp.message(F.text == "📋 Мои заказы")
async def my_orders_cmd(message: types.Message):
    user_id = str(message.from_user.id)
    
    orders_text = "📋 **Ваши заказы:**\n\n"
    has_orders = False
    
    for withdrawal_id, withdrawal in withdrawals.items():
        if withdrawal['user_id'] == user_id:
            has_orders = True
            status_emoji = {
                "pending": "⏳",
                "admin_buying": "🛒",
                "skin_sent_to_buyer": "📸",
                "awaiting_admin_purchase": "📋",
                "completed": "✅",
                "rejected": "❌"
            }.get(withdrawal['status'], "❓")
            
            orders_text += f"{status_emoji} **Вывод голды**\n"
            orders_text += f"💰 {withdrawal['amount']} голды\n"
            orders_text += f"📅 {withdrawal['created_at']}\n"
            orders_text += f"📋 ID: `{withdrawal_id}`\n\n"
    
    for order_id, order in orders_gold.items():
        if order['user_id'] == user_id:
            has_orders = True
            status_emoji = "✅" if order['status'] == 'completed' else "⏳" if order['status'] == 'pending' else "❌"
            orders_text += f"{status_emoji} **Покупка голды**\n"
            orders_text += f"💰 {order['gold_amount']} голды\n"
            orders_text += f"📅 {order['created_at']}\n"
            orders_text += f"📋 ID: `{order_id}`\n\n"
    
    for order_id, order in orders_bp.items():
        if order['user_id'] == user_id:
            has_orders = True
            status_emoji = "✅" if order['status'] == 'completed' else "⏳" if order['status'] == 'pending' else "❌"
            orders_text += f"{status_emoji} **Покупка BP**\n"
            orders_text += f"🎮 {order['bp_package']}\n"
            orders_text += f"📅 {order['created_at']}\n"
            orders_text += f"📋 ID: `{order_id}`\n\n"
    
    for order_id, order in orders_stars.items():
        if order['user_id'] == user_id:
            has_orders = True
            status_emoji = "✅" if order['status'] == 'completed' else "⏳" if order['status'] == 'pending' else "❌"
            orders_text += f"{status_emoji} **Покупка Stars**\n"
            orders_text += f"⭐️ {order['stars_package']}\n"
            orders_text += f"📅 {order['created_at']}\n"
            orders_text += f"📋 ID: `{order_id}`\n\n"
    
    for order_id, order in orders_subs.items():
        if order['user_id'] == user_id:
            has_orders = True
            status_emoji = "✅" if order['status'] == 'completed' else "⏳" if order['status'] == 'pending' else "❌"
            sub_type_ru = "Со входом" if order['sub_type'] == "with_login" else "Подарочная"
            orders_text += f"{status_emoji} **Telegram Premium**\n"
            orders_text += f"📅 {sub_type_ru}, {order['sub_period']}\n"
            orders_text += f"📅 {order['created_at']}\n"
            orders_text += f"📋 ID: `{order_id}`\n\n"
    
    if not has_orders:
        orders_text = "📭 **У вас нет заказов**"
    
    await message.answer(orders_text, parse_mode="Markdown")

# ===================== ОБРАБОТКА ОТМЕНЫ =====================
@dp.message(F.text == "❌ Отмена")
async def cancel_handler(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("❌ Отменено", reply_markup=get_main_keyboard())
        return
    
    await state.clear()
    await message.answer("❌ Отменено", reply_markup=get_main_keyboard())

@dp.message(F.text == "🏠 Главное меню")
async def main_menu_handler(message: types.Message, state: FSMContext):
    await state.clear()
    await start_cmd(message)

@dp.message()
async def handle_unknown(message: types.Message):
    """Обработка неизвестных сообщений"""
    if message.text and message.text not in ["❌ Отмена", "🏠 Главное меню"]:
        await message.answer(
            "🤖 Используйте кнопки меню ниже ⬇️\n"
            "Или нажмите /start для перезапуска",
            reply_markup=get_main_keyboard()
        )

# ===================== ЗАПУСК БОТА =====================
async def main():
    """Основная функция запуска бота"""
    logger.info("🚀 Запускаю Gold Bot...")
    
    for file in [USERS_FILE, ORDERS_GOLD_FILE, ORDERS_BP_FILE, 
                 ORDERS_STARS_FILE, ORDERS_SUBS_FILE, WITHDRAWALS_FILE, REVIEWS_FILE]:
        if not os.path.exists(file):
            save_data({}, file)
            logger.info(f"📁 Создан файл: {file}")
    
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("✅ Webhook удален")
        
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"❌ Ошибка запуска бота: {e}")
        raise e

# ===================== ЗАПУСК ВСЕГО =====================
if __name__ == "__main__":
    try:
        print("=" * 50)
        print("🚀 GOLD BOT - ЗАПУСК")
        print("=" * 50)
        
        flask_thread = threading.Thread(target=run_flask, daemon=True)
        flask_thread.start()
        print("✅ Flask запущен для пинга")
        
        time.sleep(2)
        
        print("🤖 Запускаю Telegram бота...")
        asyncio.run(main())
        
    except KeyboardInterrupt:
        print("\n❌ Бот остановлен пользователем")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("=" * 50)
        print("🛑 Бот завершил работу")
        print("=" * 50)