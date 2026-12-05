"use strict";

const telegram = window.Telegram?.WebApp;
if (telegram?.initData) {
  telegram.ready();
  telegram.expand();
  telegram.setHeaderColor("#1f1b2e");
  telegram.setBackgroundColor("#1f1b2e");
  // Ім'я використовуємо лише для привітання, а не для авторизації.
  const firstName = telegram.initDataUnsafe?.user?.first_name;
  if (firstName) document.getElementById("greeting").textContent = `Твоя пригода чекає, ${firstName}!`;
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
const canSendQuest = new URLSearchParams(window.location.search).get("launch") === "keyboard"
  && telegram?.platform && telegram.platform !== "unknown" && typeof telegram.sendData === "function";
const moodText = document.getElementById("mood-text");
const moodButton = document.getElementById("mood-button");
const inventoryList = document.getElementById("inventory-list");
const questTimestamp = document.getElementById("quest-timestamp");
const inventoryTimestamp = document.getElementById("inventory-timestamp");
const moodTimestamp = document.getElementById("mood-timestamp");
const clickCountText = document.getElementById("click-count");
let clickCount = 0;
let previousQuest = "";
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
    const items = [...inventoryList.querySelectorAll("li:not(.empty-state)")].map((item) => item.textContent);
    localStorage.setItem(storageKey, JSON.stringify({ quest: previousQuest, items }));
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
    renderInventory(saved.items);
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
  if (canSendQuest) {
    telegram.sendData(JSON.stringify({ type: "quest", task: previousQuest }));
    return;
  }
  const startParam = Object.keys(QUESTS_BY_START_PARAM).find((key) => QUESTS_BY_START_PARAM[key] === previousQuest);
  const chatUrl = `https://t.me/TelebotKvest_bot?start=${startParam}`;
  sendQuestStatus.textContent = "Натисни Start («Почати») у чаті, щоб отримати вибраний квест.";
  sendQuestStatus.hidden = false;
  if (telegram?.platform && telegram.platform !== "unknown" && typeof telegram.openTelegramLink === "function") {
    telegram.openTelegramLink(chatUrl);
  } else {
    window.location.assign(chatUrl);
  }
});

document.getElementById("inventory-button").addEventListener("click", () => {
  // Обираємо з копії масиву й прибираємо предмет після вибору.
  const availableItems = [...INVENTORY_POOL];
  const selectedItems = [];
  for (let count = 0; count < 3; count += 1) {
    const index = Math.floor(Math.random() * availableItems.length);
    const [item] = availableItems.splice(index, 1);
    selectedItems.push(item);
  }
  renderInventory(selectedItems);
  recordCardAction(inventoryTimestamp);
  saveProgress();
});

moodButton.addEventListener("click", () => {
  const index = Math.floor(Math.random() * MOOD_PHRASES.length);
  moodText.textContent = MOOD_PHRASES[index];
  recordCardAction(moodTimestamp);
});
