"use strict";

const tg = window.Telegram?.WebApp;
const inTelegram = Boolean(tg?.platform && tg.platform !== "unknown");
if (inTelegram) {
  tg.ready();
  tg.expand();
  // Ім'я використовуємо лише для привітання, а не для авторизації.
  const firstName = tg.initDataUnsafe?.user?.first_name;
  if (firstName) document.getElementById("greeting").textContent = `Твоя пригода чекає, ${firstName}!`;
}

function applyTelegramTheme() {
  if (!tg?.themeParams) return;

  const theme = tg.themeParams;
  const root = document.documentElement;
  const isLight = tg.colorScheme === "light";
  const background = theme.bg_color || (isLight ? "#f6f3fb" : "#1f1b2e");
  root.dataset.theme = isLight ? "light" : "dark";
  const colors = {
    "--bg-color": background,
    "--text-color": theme.text_color || (isLight ? "#211b30" : "#ffffff"),
    "--card-bg": theme.section_bg_color || theme.secondary_bg_color,
    "--button-bg": theme.button_color,
    "--button-text": theme.button_text_color,
  };
  for (const [property, color] of Object.entries(colors)) {
    if (color) root.style.setProperty(property, color);
    else root.style.removeProperty(property);
  }
  document.querySelector('meta[name="theme-color"]').content = background;
  tg.setHeaderColor("bg_color");
  tg.setBackgroundColor("bg_color");
}

if (inTelegram) {
  applyTelegramTheme();
  tg.onEvent("themeChanged", applyTelegramTheme);
}

// Ключі відповідають MINI_APP_QUESTS у Python-боті.
const QUESTS_BY_START_PARAM = {
  quest_wind: "Відшукай загублену пісню вітру й проспівай її на світанку біля кургану.",
  quest_light: "Виведи заблукалого вогника з печери, освітлюючи шлях дзеркальцем.",
  quest_forge: "Допоможи лісовому ковалю загасити чарівне вогнище краплею роси.",
  quest_garden: "Знайди три камені з різними символами й відкрий ворота до таємного саду.",
  quest_beacon: "Поверни маякові його світло до того, як з моря прийде туман.",
};
const QUEST_TASKS = Object.values(QUESTS_BY_START_PARAM);

const INVENTORY_POOL = [
  "Місячний клинок",
  "Амулет із кореня",
  "Сувій туману",
  "Зоряний перстень",
  "Фляга з росою",
  "Ключ від брами луни",
];

const MOOD_PHRASES = [
  "Сповнений енергії та готовий підкорювати гори!",
  "Задумливо дивлюся на зоряне небо...",
  "Трохи втомився біля багаття, але чекаю на похід.",
  "Дощ тихо стукає по каптуру, а мені спокійно й затишно.",
];

const questText = document.getElementById("quest-text");
const sendQuestButton = document.getElementById("send-quest-button");
const sendQuestStatus = document.getElementById("send-quest-status");
const canSendData = inTelegram && typeof tg.sendData === "function"
  && new URLSearchParams(window.location.search).get("launch") === "keyboard";
const inventoryHint = document.getElementById("inventory-hint");
const inventoryLaunchHint = document.getElementById("inventory-launch-hint");
const moodText = document.getElementById("mood-text");
const moodButton = document.getElementById("mood-button");
const inventoryList = document.getElementById("inventory-list");
const questTimestamp = document.getElementById("quest-timestamp");
const inventoryTimestamp = document.getElementById("inventory-timestamp");
const moodTimestamp = document.getElementById("mood-timestamp");
const clickCountText = document.getElementById("click-count");
let clickCount = 0;
let previousQuest = "";
let currentInventory = [];
const storageKey = "quest-guide-progress-v1";

function recordCardAction(timestamp) {
  const time = new Date().toLocaleTimeString("uk-UA");
  timestamp.textContent = `Оновлено о ${time}`;
  clickCount += 1;
  clickCountText.textContent = clickCount;
}

function renderInventory(items) {
  inventoryList.replaceChildren();
  for (const item of items) {
    const listItem = document.createElement("li");
    listItem.textContent = item;
    inventoryList.appendChild(listItem);
  }
  document.getElementById("inventory-count").textContent = `${items.length} / 3`;
}

function saveProgress() {
  try {
    localStorage.setItem(storageKey, JSON.stringify({ quest: previousQuest, items: currentInventory }));
  } catch { /* Кнопки працюють і коли сховище браузера недоступне. */ }
}

try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (saved && QUEST_TASKS.includes(saved.quest)) {
    previousQuest = saved.quest;
    questText.textContent = previousQuest;
    sendQuestButton.disabled = false;
  }
  if (Array.isArray(saved?.items) && saved.items.length === 3 && new Set(saved.items).size === 3 && saved.items.every((item) => INVENTORY_POOL.includes(item))) {
    currentInventory = saved.items;
    renderInventory(currentInventory);
  }
} catch { /* Відкриваємо чистий екран, якщо збереження пошкоджене. */ }

document.getElementById("quest-button").addEventListener("click", () => {
  // Не повторюємо попередній квест двічі поспіль.
  const availableQuests = QUEST_TASKS.filter((quest) => quest !== previousQuest);
  const index = Math.floor(Math.random() * availableQuests.length);
  previousQuest = availableQuests[index];
  questText.textContent = previousQuest;
  sendQuestButton.disabled = false;
  sendQuestStatus.hidden = true;
  recordCardAction(questTimestamp);
  saveProgress();
});

sendQuestButton.addEventListener("click", () => {
  if (!previousQuest) return;
  if (canSendData) {
    tg.sendData(JSON.stringify({ type: "quest", task: previousQuest }));
    return;
  }
  const startParam = Object.keys(QUESTS_BY_START_PARAM).find((key) => QUESTS_BY_START_PARAM[key] === previousQuest);
  const chatUrl = `https://t.me/TelebotKvest_bot?start=${startParam}`;
  sendQuestStatus.textContent = "Натисни Start («Почати») у чаті, щоб отримати вибраний квест.";
  sendQuestStatus.hidden = false;
  if (inTelegram && typeof tg.openTelegramLink === "function") {
    tg.openTelegramLink(chatUrl);
  } else {
    window.location.assign(chatUrl);
  }
});

if (canSendData && tg.MainButton) {
  tg.MainButton.setText("Надіслати спорядження в чат 🎒");
  tg.MainButton.onClick(() => {
    if (currentInventory.length !== 3) return;
    const payload = { type: "inventory", items: currentInventory };
    tg.sendData(JSON.stringify(payload));
  });
}

document.getElementById("inventory-button").addEventListener("click", () => {
  // Обираємо з копії масиву й прибираємо предмет після вибору.
  const availableItems = [...INVENTORY_POOL];
  const selectedItems = [];
  for (let count = 0; count < 3; count += 1) {
    const index = Math.floor(Math.random() * availableItems.length);
    const [item] = availableItems.splice(index, 1);
    selectedItems.push(item);
  }
  currentInventory = selectedItems;
  renderInventory(currentInventory);
  recordCardAction(inventoryTimestamp);
  saveProgress();

  if (canSendData && tg.MainButton) {
    inventoryHint.hidden = false;
    tg.MainButton.show();
  } else if (inTelegram) {
    inventoryLaunchHint.hidden = false;
  }
});

if (canSendData) {
  document.getElementById("progress-actions").hidden = false;
  document.getElementById("progress-launch-hint").hidden = true;

  document.getElementById("run-quest-button").addEventListener("click", () => {
    tg.sendData(JSON.stringify({ type: "run" }));
  });
  document.getElementById("view-progress-button").addEventListener("click", () => {
    tg.sendData(JSON.stringify({ type: "progress" }));
  });
  document.getElementById("cancel-quest-button").addEventListener("click", () => {
    tg.sendData(JSON.stringify({ type: "cancel" }));
  });

  const resetDialog = document.getElementById("reset-dialog");
  document.getElementById("reset-progress-button").addEventListener("click", () => {
    resetDialog.showModal();
  });
  document.getElementById("confirm-reset-button").addEventListener("click", () => {
    tg.sendData(JSON.stringify({ type: "reset", confirmed: true }));
    resetDialog.close();
    try {
      localStorage.removeItem(storageKey);
    } catch { /* Профіль бота зберігається окремо від сховища браузера. */ }
  });

  const reportInput = document.getElementById("quest-report");
  reportInput.addEventListener("input", () => reportInput.setCustomValidity(""));
  document.getElementById("quest-report-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const text = reportInput.value.trim();
    const words = text.match(/\p{L}+(?:[’'ʼ-]\p{L}+)*/gu) ?? [];
    if (words.length < 3) {
      reportInput.setCustomValidity("Опиши результат квесту щонайменше трьома словами.");
      reportInput.reportValidity();
      return;
    }
    tg.sendData(JSON.stringify({ type: "report", text }));
  });
}

moodButton.addEventListener("click", () => {
  const index = Math.floor(Math.random() * MOOD_PHRASES.length);
  moodText.textContent = MOOD_PHRASES[index];
  recordCardAction(moodTimestamp);
});
