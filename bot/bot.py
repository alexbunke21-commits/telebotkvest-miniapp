import json
import random
import re
from threading import Lock

import telebot
from telebot import types

from app_settings import MINI_APP_URL
from config import BOT_TOKEN

bot = telebot.TeleBot(BOT_TOKEN)

SECRET_WORD = "артефакт"
SECRET_REPLY = "🗝️ Ти відкрив таємний сховок! Усередині — карта до загубленого міста."

MOOD_REPLIES = {
    "втомився": "Зроби перепочинок. Пригода зачекає, поки ти відновиш сили.",
    "втомилася": "Зроби перепочинок. Пригода зачекає, поки ти відновиш сили.",
    "радію": "Поділися, що тебе потішило! Такі миті варто запам’ятати.",
    "боюся": "Боятися в новій ситуації природно. Почни з одного невеликого кроку.",
}

DEFAULT_REPLIES = [
    "Привіт, {name}! Як проходить твоя мандрівка?",
    "{name}, підготуйся до наступного кроку!",
    "{name}, розкажи, що тобі вдалося знайти дорогою.",
    "{name}, у тебе все вийде. Рухайся у своєму темпі!",
]


@bot.message_handler(commands=["start"])
def handle_start(message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2 and parts[1] in MINI_APP_QUESTS and message.chat.type == "private":
        send_mini_app_quest(message, MINI_APP_QUESTS[parts[1]])
        return

    first_name = message.from_user.first_name if message.from_user else None
    text = (
        f"Вітаю у світі пригод, {first_name or 'мандрівнику'}! 🗺️\n"
        "Я твій особистий провідник у цьому квесті.\n"
        "Напиши /help, щоб подивитися мої можливості."
    )
    bot.send_message(message.chat.id, text, reply_markup=mini_app_keyboard(message))


def mini_app_keyboard(message):
    if message.chat.type != "private":
        return None
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(types.KeyboardButton(
        "🧭 Відкрити пригоду", web_app=types.WebAppInfo(url=f"{MINI_APP_URL}?launch=keyboard"),
    ))
    return keyboard


@bot.message_handler(commands=["app"])
def handle_app(message):
    keyboard = mini_app_keyboard(message)
    if keyboard is None:
        bot.send_message(message.chat.id, "Відкрий особистий чат зі мною та надішли /app.")
        return
    bot.send_message(
        message.chat.id,
        "🧭 Натисни «Відкрити пригоду» на клавіатурі чату. Звідти можна надіслати квест або спорядження сюди.",
        reply_markup=keyboard,
    )


HELP_TEXT = (
    "📜 Що вміє твій провідник:\n"
    "/start — познайомитися з провідником\n"
    "/help — показати цю довідку\n"
    "/app — відкрити екран пригоди\n"
    "/quest — отримати завдання на подорож\n"
    "/inventory або /bag — переглянути наплічник\n"
    "/riddle — отримати загадку провідника\n"
    "/dice — кинути кубик долі\n"
    "/gift [ім'я] — передати магічний сувенір\n\n"
    "Або просто напиши мені будь-яке повідомлення!"
)


@bot.message_handler(commands=["help"])
def handle_help(message):
    bot.send_message(message.chat.id, HELP_TEXT)


QUEST_TASKS = [
    "Відшукай у степу загублену пісню вітру й проспівай її на світанку біля кургану.",
    "Виведи заблукалого вогника з печери, освітлюючи шлях дзеркальцем.",
    "Допоможи лісовому ковалю загасити чарівне вогнище краплею роси.",
    "Знайди три камені з різними символами й відкрий ворота до саду.",
    "Поверни маякові його світло до того, як з моря прийде туман.",
]

draw_lock = Lock()
last_quest_by_chat: dict[int, str] = {}


@bot.message_handler(commands=["quest"])
def handle_quest(message):
    chat_id = message.chat.id
    with draw_lock:
        previous_task = last_quest_by_chat.get(chat_id)
        available_tasks = [task for task in QUEST_TASKS if task != previous_task]
        task = random.choice(available_tasks)
        last_quest_by_chat[chat_id] = task

    bot.send_message(chat_id, f"🧭 {task}")


INVENTORY_POOL = [
    "Місячний клинок",
    "Амулет із кореня",
    "Сувій туману",
    "Зоряний перстень",
    "Фляга з росою",
    "Ключ від брами луни",
]

last_inventory_by_chat: dict[int, set[str]] = {}


@bot.message_handler(commands=["inventory", "bag"])
def handle_inventory(message):
    chat_id = message.chat.id
    with draw_lock:
        previous_items = last_inventory_by_chat.get(chat_id)
        items = random.sample(INVENTORY_POOL, k=3)
        while set(items) == previous_items:
            items = random.sample(INVENTORY_POOL, k=3)
        last_inventory_by_chat[chat_id] = set(items)

    item_lines = "\n".join(f"- {item}" for item in items)
    bot.send_message(chat_id, f"🎒 Твій наплічник:\n{item_lines}")


RIDDLES = [
    "🧩 Загадка провідника: завжди вказує на північ, але сам нікуди не йде. Що це?",
    "🧩 Загадка провідника: міста є, а будинків немає; річки є, а води немає. Що це?",
    "🧩 Загадка провідника: свій дім у наплічнику несу, а ввечері в лісі розкладу. Що це?",
]


@bot.message_handler(commands=["riddle"])
def handle_riddle(message):
    bot.send_message(message.chat.id, random.choice(RIDDLES))


@bot.message_handler(commands=["dice"])
def handle_dice(message):
    result = random.randint(1, 6)
    bot.send_message(
        message.chat.id,
        f"🎲 Кубик долі показав: {result}! Твоя удача зростає",
    )


@bot.message_handler(commands=["gift"])
def handle_gift(message):
    parts = message.text.split(maxsplit=1)
    if len(parts) == 1:
        bot.send_message(
            message.chat.id,
            "🎁 Вкажи ім'я отримувача: /gift [ім'я]. Наприклад: /gift Олена",
        )
        return

    name = parts[1]
    bot.send_message(
        message.chat.id,
        f"🎁 Провідник передає магічний сувенір для {name}!",
    )


MINI_APP_QUESTS = {
    "quest_wind": "Відшукай загублену пісню вітру й проспівай її на світанку біля кургану.",
    "quest_light": "Виведи заблукалого вогника з печери, освітлюючи шлях дзеркальцем.",
    "quest_forge": "Допоможи лісовому ковалю загасити чарівне вогнище краплею роси.",
    "quest_garden": "Знайди три камені з різними символами й відкрий ворота до таємного саду.",
    "quest_beacon": "Поверни маякові його світло до того, як з моря прийде туман.",
}


def send_mini_app_quest(message, task):
    bot.send_message(message.chat.id, f"🧭 Квест: {task}")


@bot.message_handler(content_types=["web_app_data"])
def handle_web_app_data(message):
    if message.chat.type != "private":
        return
    try:
        payload = json.loads(message.web_app_data.data)
    except (TypeError, ValueError):
        return
    if not isinstance(payload, dict):
        return

    if payload.get("type") == "quest":
        task = payload.get("task")
        if not isinstance(task, str):
            return
        task = task.strip()
        if 0 < len(task) <= 500:
            send_mini_app_quest(message, task)
    elif payload.get("type") == "inventory":
        items = payload.get("items", [])
        if not isinstance(items, list) or len(items) != 3:
            return
        if any(not isinstance(item, str) or item not in INVENTORY_POOL for item in items):
            return
        if len(set(items)) != 3:
            return

        item_lines = "\n".join(f"✦ {item}" for item in items)
        bot.send_message(message.chat.id, f"🎒 Спорядження з Mini App\n{item_lines}")


@bot.message_handler(func=lambda message: True)
def handle_any_message(message):
    text = message.text.lower()

    if re.search(rf"\b{re.escape(SECRET_WORD)}\b", text):
        bot.send_message(message.chat.id, SECRET_REPLY)
        return

    for keyword, reply in MOOD_REPLIES.items():
        if keyword in text:
            bot.send_message(message.chat.id, reply)
            return

    first_name = message.from_user.first_name if message.from_user else None
    reply = random.choice(DEFAULT_REPLIES).format(name=first_name or "мандрівнику")
    bot.send_message(message.chat.id, reply)


def run():
    bot.set_chat_menu_button(menu_button=types.MenuButtonWebApp(
        type="web_app", text="Відкрити пригоду", web_app=types.WebAppInfo(url=MINI_APP_URL),
    ))
    bot.set_my_commands([
        types.BotCommand("start", "розпочати подорож"),
        types.BotCommand("help", "список можливостей бота"),
        types.BotCommand("app", "відкрити екран пригоди"),
        types.BotCommand("quest", "отримати завдання квесту"),
        types.BotCommand("inventory", "переглянути наплічник"),
        types.BotCommand("bag", "коротка команда наплічника"),
        types.BotCommand("riddle", "загадка провідника"),
        types.BotCommand("dice", "кинути кубик долі"),
        types.BotCommand("gift", "передати сувенір: /gift ім’я"),
    ])
    print("Bot is running...")
    bot.infinity_polling(timeout=20, long_polling_timeout=20)


if __name__ == "__main__":
    run()
