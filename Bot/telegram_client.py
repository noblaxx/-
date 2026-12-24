import json
import sqlite3
import time
import requests
from dialog import dialog, formatted, keyboard


def send(url, chat, reply):
    markup = {
        "keyboard": keyboard(chat, reply),
        "resize_keyboard": True,
        "is_persistent": True,
        "input_field_placeholder": "Выбери кнопку или введи сумму",
    }
    if isinstance(reply, str):
        response = requests.post(
            url + "sendMessage",
            json={
                "chat_id": chat,
                "text": formatted(reply),
                "parse_mode": "HTML",
                "reply_markup": markup,
            },
            timeout=15,
        )
    else:
        name, content = reply[:2]
        caption = reply[2] if len(reply) > 2 else name
        photo = name[-4:] == ".png"
        method = "sendPhoto" if photo else "sendDocument"
        field = "photo" if photo else "document"
        response = requests.post(
            url + method,
            data={
                "chat_id": chat,
                "caption": caption,
                "reply_markup": json.dumps(markup, ensure_ascii=False),
            },
            files={field: (name, content)},
            timeout=25,
        )
    response.raise_for_status()


def handle(url, message):
    chat = message["chat"]
    if chat["type"] != "private":
        return
    text = message.get("text")
    if not text:
        send(url, chat["id"], "Отправьте текст или /help.")
        return
    try:
        reply = dialog(chat["id"], text, message["message_id"])
    except ValueError as error:
        reply = str(error)
    except sqlite3.Error:
        reply = "Ошибка базы данных. Проверьте историю перед повтором."
    send(url, chat["id"], reply)


def poll(url):
    offset = 0
    while True:
        try:
            response = requests.post(
                url + "getUpdates",
                json={
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": ["message"],
                },
                timeout=35,
            )
            if response.status_code in (401, 404, 409):
                print("Проверьте токен, второй экземпляр бота и webhook.")
                return
            response.raise_for_status()
            for update in response.json()["result"]:
                try:
                    if "message" in update:
                        handle(url, update["message"])
                except requests.HTTPError as error:
                    if error.response.status_code not in (400, 403):
                        raise
                    print("Сообщение отклонено. Проверьте доступ к чату.")
                offset = update["update_id"] + 1
        except (requests.RequestException, ValueError):
            print("Нет связи с Telegram. Повтор через 3 секунды.")
            time.sleep(3)
