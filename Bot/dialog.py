from datetime import date, timedelta
from html import escape
from commands import ALIASES, amount, digits, execute
from reports import money

MENU = [
    ["➖ Покупка", "➕ Доход"],
    ["💳 Сводка", "📋 История"],
    ["🎯 Лимит", "📅 На день"],
    ["📊 Отчёты", "💡 Помощь"],
]
REPORTS = [
    ["📊 Анализ", "📈 График"],
    ["📁 CSV", "📆 Сравнить"],
    ["💱 Курсы", "🎓 Демо"],
    ["🏠 Меню"],
]
CANCEL = ["↩️ Отмена"]
CATEGORIES = {
    "-": [
        ["🥗 Еда", "🛒 Продукты"],
        ["🚕 Транспорт", "🏠 Жильё"],
        ["🎬 Развлечения", "💊 Здоровье"],
        ["👕 Одежда", "📱 Подписки"],
    ],
    "+": [["💼 Зарплата", "🎓 Стипендия"], ["💻 Подработка", "🎁 Подарок"]],
}
PRESETS = {
    "-": ["100", "250", "500", "1000"],
    "+": ["1000", "5000", "10000", "20000"],
    "лимит": ["10000", "15000", "20000", "30000"],
}
ACTIONS = {
    "➖ Покупка": "-",
    "➕ Доход": "+",
    "🎯 Лимит": "лимит",
    "📅 На день": "план",
    "💡 Помощь": "/help",
    "📆 Сравнить": "сравнить",
}
drafts = {}


def formatted(text):
    lines = escape(text).split("\n", 1)
    title = lines[0]
    body = "\n" + lines[1] if len(lines) > 1 else ""
    return f"<b>{title}</b>{body}"


def keyboard(owner, reply=""):
    step = drafts.get(owner, {}).get("step")
    if step == "confirm":
        return [["🗑 Да, удалить"], CANCEL]
    if (
        isinstance(reply, str)
        and reply[:1] == "✅"
        and "\n\nЗапись №" in reply
    ):
        number = reply.split("№")[-1]
        if digits(number):
            return MENU + [[f"↩️ Отменить запись №{number}"]]
    if step == "reports":
        return REPORTS
    if step == "amount":
        values = PRESETS[drafts[owner]["kind"]]
        buttons = [money(int(value) * 100) for value in values]
        return [buttons[:2], buttons[2:], CANCEL]
    if step == "category":
        return CATEGORIES[drafts[owner]["kind"]] + [["📦 Другое"], CANCEL]
    if step == "custom":
        return [CANCEL]
    return MENU


def ask_category(owner, kind, value):
    cents = amount(value)
    drafts[owner] = {"step": "category", "kind": kind, "value": value}
    label = "Покупка" if kind == "-" else "Доход"
    return f"{label} - {money(cents)}\n\nСвоя категория - «Другое»."


def reports_menu(owner):
    drafts[owner] = {"step": "reports"}
    return (
        "📊 Отчёты и инструменты\n\n"
        "📊 Анализ - доли категорий и средний чек\n"
        "📈 График - как росли траты за месяц\n"
        "📁 CSV - скачать операции в таблице\n"
        "📆 Сравнить - прошлый и текущий месяцы\n\n"
        "💱 Курсы - доллар, евро и юань по ЦБ\n"
        "🎓 Демо - пример на данных за май 2026"
    )


def start_amount(owner, cmd):
    kind = {"расход": "-", "доход": "+"}.get(cmd, cmd)
    drafts[owner] = {"step": "amount", "kind": kind}
    title = {
        "-": "➖ Сколько потратил?",
        "+": "➕ Сколько получил?",
        "лимит": "🎯 Сколько можно потратить за месяц?",
    }[kind]
    return title + "\n\nНажми на сумму или введи свою в рублях, например 350."


def enter_amount(owner, text, message, kind):
    if text[-1:] == "₽":
        text = text[:-1]
    value = "".join(text.split())
    if kind != "лимит":
        return ask_category(owner, kind, value)
    amount(value)
    answer = execute(owner, "лимит " + value, message)
    drafts.pop(owner)
    return answer


def choose_category(owner, text, message, draft):
    if text == "📦 Другое":
        draft["step"] = "custom"
        return "✏️ Своя категория\nОдно слово, затем комментарий по желанию."
    if draft["step"] == "category":
        buttons = [item for row in CATEGORIES[draft["kind"]] for item in row]
        if text not in buttons:
            return "Выбери категорию кнопкой или нажми «Другое»."
        text = text.split(" ", 1)[1]
    parts = text.split(maxsplit=1)
    if (
        not parts
        or len(parts[0]) > 22
        or parts[0][0].lower() == parts[0][0].upper()
    ):
        return "Начни название с буквы. Максимум 22 символа."
    if len(parts) > 1 and len(parts[1]) > 90:
        return "Сократи комментарий до 90 символов."
    command = "расход" if draft["kind"] == "-" else "доход"
    answer = execute(owner, f"{command} {draft['value']} {text}", message)
    drafts.pop(owner)
    return answer


def undo(owner, cmd, message):
    if "№" in cmd:
        number = cmd.split("№", 1)[1]
        if digits(number) and len(number) <= 18:
            drafts[owner] = {"step": "confirm", "number": number}
            return f"Удалить запись №{number}?\nСумма в сводке пересчитается."
    if (
        cmd == "🗑 Да, удалить"
        and drafts.get(owner, {}).get("step") == "confirm"
    ):
        number = drafts.pop(owner)["number"]
        return execute(owner, "удалить " + number, message)
    return "Открой историю и проверь номер записи."


def dialog(owner, text, message):
    text = text.strip()
    if text[:1] == "−":
        text = "-" + text[1:]
    cmd = ACTIONS.get(text, ALIASES.get(text, text))
    if cmd in ("/start", "/help", "помощь", "🏠 Меню", CANCEL[0], "/cancel"):
        drafts.pop(owner, None)
        if cmd in (CANCEL[0], "/cancel"):
            return "Ввод отменён\nВыбери действие в меню."
        if cmd == "🏠 Меню":
            return "🏠 Главное меню\nЧто хочешь сделать?"
        return execute(owner, "/start")
    if cmd.split("№")[0] == "↩️ Отменить запись " or cmd == "🗑 Да, удалить":
        return undo(owner, cmd, message)
    if cmd == "📊 Отчёты":
        return reports_menu(owner)
    if cmd in ("+", "-", "расход", "доход", "лимит"):
        return start_amount(owner, cmd)
    if cmd[:1] in ("-", "+"):
        fields = cmd[1:].split(maxsplit=1)
        if not fields:
            return "Укажи сумму\nНапример, -250 или +5000."
        if len(fields) == 1:
            return ask_category(owner, cmd[0], fields[0])
        cmd = ("расход " if cmd[0] == "-" else "доход ") + " ".join(fields)
    if cmd == "сравнить":
        today = date.today()
        last = today - timedelta(days=today.day)
        cmd = f"сравнить {last:%Y-%m} {today:%Y-%m}"
    draft = drafts.get(owner, {})
    step = draft.get("step")
    action = cmd.split(maxsplit=1)[0].lower() if cmd else ""
    if action in (
        "сводка",
        "история",
        "план",
        "анализ",
        "график",
        "csv",
        "демо",
        "курсы",
        "сравнить",
        "удалить",
        "доход",
        "расход",
        "лимит",
    ):
        drafts.pop(owner, None)
        return execute(owner, cmd, message)
    if step == "amount":
        return enter_amount(owner, text, message, draft["kind"])
    if step in ("category", "custom"):
        return choose_category(owner, text, message, draft)
    return "Выбери действие в меню или отправь -250 Еда либо +5000 Работа."
