"""Telegram-бот «Города». Лабораторная работа № 4, вариант 5."""

import os
import sqlite3
from getpass import getpass
from pathlib import Path

import requests
import telebot
from telebot import types
from telebot.apihelper import ApiException

from cities import city_card, find_city


DB_PATH = Path(__file__).with_name("settings.db")
HELP = (
    "Напиши название города, например Казань, или нажми кнопку.\n"
    "Можно также использовать команду /city Нижний Новгород.\n"
    "В краткой карточке — страна, регион и население. В подробной — "
    "также описание, высота, координаты и часовой пояс, если они известны. "
    "Выбранный формат сохранится."
)


def answer(text, user_id, db):
    """Выбирает действие по тексту сообщения и возвращает ответ бота."""
    text = text.strip()
    if text in ("/start", "/help"):
        return HELP
    if text in ("Кратко", "Подробно"):
        mode = "short" if text == "Кратко" else "full"
        with db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)",
                       (user_id, mode))
        return f"Формат сохранён: {text.lower()}. Теперь введи город."

    words = text.split(maxsplit=1)
    if words and words[0] == "/city":
        text = words[1] if len(words) == 2 else ""
    elif text.startswith("/"):
        return "Неизвестная команда. Список команд — /help."
    if not 2 <= len(text) <= 100:
        return "Введи название города длиной от 2 до 100 символов."

    try:
        city = find_city(text)
    except requests.RequestException:
        return "Не удалось получить данные о городе. Попробуй позже."
    if city is None:
        return "Город не найден. Проверь написание и попробуй ещё раз."

    row = db.execute("SELECT mode FROM settings WHERE user_id = ?",
                     (user_id,)).fetchone()
    mode = row[0] if row else "short"
    return city_card(city, mode)


def main():
    token = os.getenv("BOT_TOKEN") or getpass("Введи токен от @BotFather: ")
    try:
        bot = telebot.TeleBot(token.strip(), threaded=False)
        bot.get_me()
    except (ValueError, ApiException, requests.RequestException):
        raise SystemExit("Проверь токен и подключение к Telegram.")

    db = sqlite3.connect(DB_PATH)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS settings "
                   "(user_id INTEGER PRIMARY KEY, mode TEXT NOT NULL)")
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.row("Москва", "Казань")
        keyboard.row("Кратко", "Подробно")

        @bot.message_handler(content_types=["text"], chat_types=["private"])
        def on_text(message):
            try:
                reply = answer(message.text, message.from_user.id, db)
            except sqlite3.Error:
                reply = "Ошибка настроек. Проверь файл settings.db."
            bot.send_message(message.chat.id, reply, reply_markup=keyboard)

        print("Бот запущен. Для остановки нажми Ctrl+C.")
        bot.infinity_polling(allowed_updates=["message"])
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except sqlite3.Error:
        raise SystemExit("Не удалось открыть settings.db в папке проекта.")
