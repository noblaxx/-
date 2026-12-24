import os
import requests
from database import initialize
from telegram_client import poll


def main():
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        token = input("Telegram token: ").strip()
    if not token:
        print("Токен не введён.")
        return
    url = "https://api.telegram.org/bot" + token + "/"
    try:
        response = requests.get(url + "getMe", timeout=10)
        if response.status_code in (401, 404):
            print("Telegram отклонил токен. Проверьте его и повторите запуск.")
            return
        response.raise_for_status()
        username = response.json()["result"]["username"]
    except (requests.RequestException, ValueError, KeyError):
        print("Не удалось проверить бота. Проверьте доступ к Telegram.")
        return
    initialize()
    print(f"Бот @{username} готов. Напишите /start. Остановка - Ctrl+C.")
    try:
        poll(url)
    except KeyboardInterrupt:
        print("Бот остановлен.")


if __name__ == "__main__":
    main()
