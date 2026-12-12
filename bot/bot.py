import json
import os
import random
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import telebot
from telebot import types

from app_settings import MINI_APP_URL
from config import BOT_TOKEN

bot = telebot.TeleBot(BOT_TOKEN)

MINI_APP_RELEASE_URL = f"{MINI_APP_URL}?v=report-check"
USERS_DATA_FILE = Path(__file__).with_name("users_data.json")
profile_lock = Lock()
REPORT_WORDS = re.compile(r"[^\W\d_]+(?:[’'ʼ-][^\W\d_]+)*")
REPORT_HELP = "Опиши щонайменше трьома словами, що ти зробив і який результат. У чаті надішли /report твій звіт."


def load_users_data():
    try:
        with USERS_DATA_FILE.open(encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("users_data.json має містити словник профілів.")
    return data


def save_users_data(users_data):
    # Замінюємо старий файл лише після повного запису нового.
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=USERS_DATA_FILE.parent,
            prefix=f".{USERS_DATA_FILE.name}.", suffix=".tmp", delete=False,
        ) as file:
            temp_path = Path(file.name)
            json.dump(users_data, file, ensure_ascii=False, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        temp_path.replace(USERS_DATA_FILE)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


users_data = load_users_data()


def get_or_create_user(users_data, message):
    user_id = str(message.from_user.id)
    if user_id not in users_data:
        users_data[user_id] = {
            "first_name": message.from_user.first_name,
            "state": "idle",
            "completed_quests": 0,
            "current_quest": None,
            "inventory": [],
        }
    return users_data[user_id]


@contextmanager
def edit_profile(message):
    # Один потік за раз читає, змінює та зберігає профіль.
    user_id = str(message.from_user.id)
    with profile_lock:
        updated_users = users_data.copy()
        if user_id in updated_users:
            updated_users[user_id] = updated_users[user_id].copy()
        record = get_or_create_user(updated_users, message)
        yield record
        if record != users_data.get(user_id):
            save_users_data(updated_users)
            users_data[user_id] = record


SECRET_WORD = "артефакт"
SECRET_REPLY = "🗝️ Ти відкрив таємний сховок! Усередині — карта до загубленого міста."

MOOD_REPLIES = {
    "втомився": "Зроби перепочинок. Пригода зачекає, поки ти відновиш сили.",
    "втомилася": "Зроби перепочинок. Пригода зачекає, поки ти відновиш сили.",
    "радію": "Поділися, що тебе потішило! Такі миті варто запам’ятати.",
    "боюся": "Боятися в новій ситуації природно. Почни з одного невеликого кроку.",
}

GUIDE_REPLIES = [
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

    with edit_profile(message) as record:
        first_name = record["first_name"] or "мандрівнику"
        completed = record["completed_quests"]
        item_count = len(record["inventory"])
    if completed or item_count:
        text = (
            f"З поверненням, {first_name}! 🗺️\n"
            f"Виконано квестів: {completed}\n"
            f"Предметів у наплічнику: {item_count}"
        )
    else:
        text = (
            f"Вітаю у світі пригод, {first_name}! 🗺️\n"
            "Я твій особистий провідник у цьому квесті.\n"
            "Напиши /help, щоб подивитися мої можливості."
        )
    bot.send_message(message.chat.id, text, reply_markup=mini_app_keyboard(message))


def mini_app_keyboard(message):
    if message.chat.type != "private":
        return None
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(types.KeyboardButton(
        "🧭 Відкрити пригоду", web_app=types.WebAppInfo(url=f"{MINI_APP_RELEASE_URL}&launch=keyboard"),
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
        "🧭 Натисни «Відкрити пригоду» на клавіатурі чату, щоб надіслати квест, спорядження чи звіт або керувати прогресом.",
        reply_markup=keyboard,
    )


HELP_TEXT = (
    "📜 Що вміє твій провідник:\n"
    "/start — познайомитися з провідником\n"
    "/help — показати цю довідку\n"
    "/app — відкрити екран пригоди\n"
    "/quest — отримати завдання на подорож\n"
    "/report текст — надіслати звіт про активний квест\n"
    "/run — почати квест або повернутися до активного\n"
    "/inventory або /bag — переглянути наплічник\n"
    "/progress — переглянути прогрес пригоди\n"
    "/cancel — скасувати активний квест\n"
    "/reset — скинути прогрес після підтвердження\n"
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

last_quest_by_chat: dict[int, str] = {}


def issue_quest(message, keep_active=False):
    chat_id = message.chat.id
    with edit_profile(message) as record:
        task = record["current_quest"] if keep_active else None
        if not task:
            previous_task = record["current_quest"] or last_quest_by_chat.get(chat_id)
            available_tasks = [task for task in QUEST_TASKS if task != previous_task]
            task = random.choice(available_tasks)
            last_quest_by_chat[chat_id] = task
            activate_quest(record, task)
    send_quest_prompt(message, task)


@bot.message_handler(commands=["quest"])
def handle_quest(message):
    issue_quest(message)


@bot.message_handler(commands=["run"])
def handle_run(message):
    issue_quest(message, keep_active=True)


INVENTORY_POOL = [
    "Місячний клинок",
    "Амулет із кореня",
    "Сувій туману",
    "Зоряний перстень",
    "Фляга з росою",
    "Ключ від брами луни",
]

@bot.message_handler(commands=["inventory", "bag"])
def handle_inventory(message):
    with edit_profile(message) as record:
        if not record["inventory"]:
            record["inventory"] = random.sample(INVENTORY_POOL, k=3)
        items = record["inventory"]

    item_lines = "\n".join(f"- {item}" for item in items)
    bot.send_message(message.chat.id, f"🎒 Твій наплічник:\n{item_lines}")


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


def activate_quest(record, task):
    record["current_quest"] = task
    record["state"] = "waiting_for_report"


def clear_active_quest(record):
    record["current_quest"] = None
    record["state"] = "idle"


def complete_quest(message):
    with edit_profile(message) as record:
        if record["state"] != "waiting_for_report" or not record["current_quest"]:
            return False
        record["completed_quests"] += 1
        completed = record["completed_quests"]
        clear_active_quest(record)
    bot.send_message(message.chat.id, f"✅ Квест зараховано! Це твій виконаний квест №{completed}.")
    return True


def send_quest_prompt(message, task):
    bot.send_message(
        message.chat.id,
        f"🧭 Квест: {task}\n\nКоли виконаєш завдання, надішли /report твій звіт або скористайся формою в Mini App.",
    )


def send_mini_app_quest(message, task):
    with edit_profile(message) as record:
        activate_quest(record, task)
    send_quest_prompt(message, task)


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

        with edit_profile(message) as record:
            record["inventory"] = items
        item_lines = "\n".join(f"✦ {item}" for item in items)
        bot.send_message(message.chat.id, f"🎒 Спорядження з Mini App\n{item_lines}")
    elif payload.get("type") == "progress":
        handle_progress(message)
    elif payload.get("type") == "cancel":
        handle_cancel(message)
    elif payload.get("type") == "run":
        handle_run(message)
    elif payload.get("type") == "reset" and payload.get("confirmed") is True:
        reset_progress(message)
    elif payload.get("type") == "report":
        submit_report(message, payload.get("text"))


def submit_report(message, report):
    text = report.strip() if isinstance(report, str) else ""
    if len(text) > 500:
        bot.send_message(message.chat.id, "Звіт має містити до 500 символів.")
    elif len(REPORT_WORDS.findall(text)) < 3:
        bot.send_message(message.chat.id, REPORT_HELP)
    elif not complete_quest(message):
        bot.send_message(message.chat.id, "Активного квесту немає. Спочатку візьми завдання через /run або в Mini App.")


@bot.message_handler(commands=["report"])
def handle_report(message):
    parts = (message.text or "").split(maxsplit=1)
    submit_report(message, parts[1] if len(parts) == 2 else "")


@bot.message_handler(commands=["progress"])
def handle_progress(message):
    with edit_profile(message) as record:
        items = "\n".join(f"- {item}" for item in record["inventory"]) or "поки порожньо"
        reply = (
            f"📜 Прогрес — {record['first_name'] or 'мандрівник'}\n"
            f"Виконано квестів: {record['completed_quests']}\n"
            f"Активний квест: {record['current_quest'] or 'немає'}\n\n"
            f"🎒 Наплічник\n{items}"
        )
    bot.send_message(message.chat.id, reply)


@bot.message_handler(commands=["cancel"])
def handle_cancel(message):
    with edit_profile(message) as record:
        if record["current_quest"]:
            clear_active_quest(record)
            reply = "🛑 Активний квест скасовано."
        else:
            reply = "Активного квесту немає."
    bot.send_message(message.chat.id, reply)


def reset_progress(message):
    with edit_profile(message) as record:
        clear_active_quest(record)
        record["completed_quests"] = 0
        record["inventory"] = []
    bot.send_message(message.chat.id, "🔄 Прогрес скинуто. Почни нову пригоду через /run.")


@bot.message_handler(commands=["reset"])
def handle_reset(message):
    parts = (message.text or "").strip().split(maxsplit=1)
    if len(parts) == 2 and parts[1].casefold() == "confirm":
        reset_progress(message)
        return
    bot.send_message(
        message.chat.id,
        "Скидання прибере активний квест, обнулить лічильник виконаних квестів і очистить наплічник. "
        "Для підтвердження надішли /reset confirm.",
    )


def run():
    bot.set_chat_menu_button(menu_button=types.MenuButtonWebApp(
        type="web_app", text="Відкрити пригоду", web_app=types.WebAppInfo(url=MINI_APP_RELEASE_URL),
    ))
    bot.set_my_commands([
        types.BotCommand("start", "розпочати подорож"),
        types.BotCommand("help", "список можливостей бота"),
        types.BotCommand("app", "відкрити екран пригоди"),
        types.BotCommand("quest", "отримати завдання квесту"),
        types.BotCommand("report", "надіслати звіт про активний квест"),
        types.BotCommand("run", "почати квест або повернутися до активного"),
        types.BotCommand("progress", "переглянути прогрес пригоди"),
        types.BotCommand("cancel", "скасувати активний квест"),
        types.BotCommand("reset", "скинути прогрес після підтвердження"),
        types.BotCommand("inventory", "переглянути наплічник"),
        types.BotCommand("bag", "коротка команда наплічника"),
        types.BotCommand("riddle", "загадка провідника"),
        types.BotCommand("dice", "кинути кубик долі"),
        types.BotCommand("gift", "передати сувенір: /gift ім’я"),
    ])
    print("Bot is running...")
    bot.infinity_polling(timeout=20, long_polling_timeout=20)


@bot.message_handler(func=lambda message: True)
def handle_any_message(message):
    text = message.text.strip().lower()

    if re.search(rf"\b{re.escape(SECRET_WORD)}\b", text):
        bot.send_message(message.chat.id, SECRET_REPLY)
        return

    for keyword, reply in MOOD_REPLIES.items():
        if keyword in text:
            bot.send_message(message.chat.id, reply)
            return

    if message.from_user:
        with profile_lock:
            record = users_data.get(str(message.from_user.id), {})
            waiting_for_report = record.get("state") == "waiting_for_report"
        if waiting_for_report:
            bot.send_message(message.chat.id, REPORT_HELP)
            return

    first_name = message.from_user.first_name if message.from_user else None
    reply = random.choice(GUIDE_REPLIES).format(name=first_name or "мандрівнику")
    bot.send_message(message.chat.id, reply)


if __name__ == "__main__":
    run()
