import sqlite3
from datetime import date, datetime, timedelta
import database
from rates import rates
from reports import analysis, chart, demo, export, money, summary, totals

ALIASES = {
    "🔴 Расход": "расход",
    "🟢 Доход": "доход",
    "💳 Сводка": "сводка",
    "📋 История": "история",
    "📊 Анализ": "анализ",
    "📈 График": "график",
    "📁 CSV": "csv",
    "💱 Курсы": "курсы",
    "🎓 Демо": "демо",
    "❔ Помощь": "помощь",
}
HELP = """👋 Привет! Это «Менеджер бюджета»

Записывай покупки и доходы, следи за лимитом и смотри, куда уходят деньги.

Начни с любой кнопки 👇

➖ Покупка - запиши трату
➕ Доход - добавь поступление
💳 Сводка - посмотри итог месяца
📋 История - проверь последние записи

🎯 Лимит - задай бюджет на месяц
📅 На день - рассчитай бюджет на день
📊 Отчёты - открой графики, CSV и курсы валют
💡 Помощь - вернись к этой подсказке

⚡ Можно и одной строкой
Например:
-250 Еда кофе
+5000 Стипендия

Отправь просто -250 или +5000, и я предложу категории."""
EXAMPLES = {
    "расход": "расход 250 Еда кофе",
    "доход": "доход 20000 Стипендия",
    "лимит": "лимит 15000",
    "удалить": "удалить 3",
}


def digits(text):
    if not text:
        return False
    for char in text:
        if char not in "0123456789":
            return False
    return True


def valid_month(text):
    return (
        len(text) == 7
        and text[4] == "-"
        and digits(text[:4])
        and digits(text[5:])
        and 1 <= int(text[5:]) <= 12
    )


def amount(value: str) -> int:
    parts = value.split(",") if "," in value else value.split(".")
    if len(parts) > 2 or not digits(parts[0]) or len(parts[0]) > 9:
        raise ValueError("Введите сумму в рублях, например 250,50.")
    cents = int(parts[0]) * 100
    if len(parts) == 2:
        if not digits(parts[1]) or len(parts[1]) > 2:
            raise ValueError("После запятой укажите одну или две цифры.")
        cents += int((parts[1] + "0")[:2])
    if cents == 0:
        raise ValueError("Сумма должна быть больше нуля.")
    return cents


def history(rows, month):
    if not rows:
        return f"📋 История - {month}\n\nПока пусто. Нажми «➖ Покупка»."
    lines = [f"📋 История - {month}\n"]
    for row in rows[-1:-11:-1]:
        sign = "+" if row["kind"] == "income" else "−"
        lines.append(
            f"{sign}{money(row['cents'])}  -  {row['category']}"
            f"\n{row['day']}  -  №{row['id']}  {row['note']}\n"
        )
    lines.append(
        f"Чтобы убрать последнюю запись, отправь «удалить {rows[-1]['id']}»."
    )
    return "\n".join(lines)


def change(wallet, cmd, args):
    if not args:
        return "Отправьте одной строкой, например\n" + EXAMPLES[cmd]
    if cmd == "удалить":
        if not digits(args) or len(args) > 18:
            return "Укажите номер из истории."
        if wallet.remove(int(args)):
            return "Операция удалена."
        return "Запись не найдена."
    parts = args.split(maxsplit=2)
    cents = amount(parts[0])
    if cmd == "лимит":
        if len(parts) != 1:
            return EXAMPLES[cmd]
        wallet.set_limit(cents)
        return summary(wallet.rows(wallet.month), wallet.month, cents)
    if len(parts) < 2:
        return "Добавьте категорию. Пример → " + EXAMPLES[cmd]
    category = parts[1][0].upper() + parts[1][1:].lower()
    note = parts[2] if len(parts) == 3 else ""
    if len(category) > 22 or len(note) > 90:
        return "До 22 символов в категории и до 90 в комментарии."
    kind = "expense" if cmd == "расход" else "income"
    number = wallet.add(kind, cents, category, note)
    sign = "−" if kind == "expense" else "+"
    result = f"✅ {sign}{money(cents)}  -  {category}"
    if note:
        result += "\n" + note
    income, spent = totals(wallet.rows(wallet.month))
    result += f"\n\nИтог месяца  {money(income - spent)}"
    limit = wallet.limit(wallet.month)
    if limit and kind == "expense":
        if spent > limit:
            result += "\n⚠ Перерасход " + money(spent - limit)
        else:
            result += "\nДо лимита " + money(limit - spent)
    return result + f"\n\nЗапись №{number}"


def daily_plan(wallet):
    limit = wallet.limit(wallet.month)
    if limit is None:
        return "🎯 Задай лимит на месяц\n\nНажми «🎯 Лимит» для расчёта."
    today = datetime.strptime(wallet.day, "%Y-%m-%d")
    end = today
    while (end + timedelta(days=1)).month == today.month:
        end += timedelta(days=1)
    last_day = end.day
    days = last_day - today.day + 1
    _, spent = totals(wallet.rows(wallet.month))
    left = limit - spent
    if left < 0:
        return "Лимит превышен на " + money(-left)
    if left == 0:
        return "Лимит исчерпан."
    lines = [
        "📅 План до конца месяца\n",
        "Доступно по лимиту - " + money(left),
        f"Дней с учётом сегодняшнего - {days}",
        "На день - " + money(left // days),
        "\nБудущие платежи в расчёт не входят.",
    ]
    return "\n".join(lines)


def compare(wallet, args):
    months = args.split()
    if len(months) != 2:
        return "Пример → сравнить 2026-04 2026-05"
    for month in months:
        if not valid_month(month):
            return "Формат месяца - 2026-05."
    first, second = months
    if first == second:
        return "Выберите два разных месяца."
    before = wallet.rows(first)
    after = wallet.rows(second)
    if not before or not after:
        return "Для сравнения нужны личные записи в обоих месяцах."
    _, old = totals(before)
    _, new = totals(after)
    lines = [
        "Расходы по внесённым операциям",
        f"{first} - {money(old)}",
        f"{second} - {money(new)}",
    ]
    difference = new - old
    if difference > 0:
        lines.append("Расходы выросли на " + money(difference))
    elif difference < 0:
        lines.append("Расходы снизились на " + money(-difference))
    else:
        lines.append("Расходы одинаковые.")
    if old:
        lines.append(
            f"Изменение относительно первого месяца - {difference / old:+.1%}"
        )
    if wallet.month in months:
        lines.append("Текущий месяц ещё может быть неполным.")
    return "\n".join(lines)


def report(wallet, cmd, args):
    month = args or wallet.month
    if not valid_month(month):
        return "Формат месяца - 2026-05."
    rows = wallet.rows(month)
    if cmd == "сводка":
        return summary(rows, month, wallet.limit(month))
    if cmd == "история":
        return history(rows, month)
    if cmd == "анализ":
        return analysis(rows)
    if cmd == "csv":
        return (
            "budget-" + month + ".csv",
            export(rows),
            f"📁 Отчёт за {month}\n"
            f"📅 Дата выгрузки: {date.today().strftime('%d.%m.%Y')}\n"
            f"📊 Всего операций: {len(rows)}",
        )
    return ("chart.png", chart(rows, month), f"📈 Расходы за {month}")


def execute(owner: int, text: str, message=None):
    text = ALIASES.get(text.strip(), text.strip())
    parts = text.split(maxsplit=1)
    cmd = parts[0] if parts else ""
    args = parts[1] if len(parts) > 1 else ""
    cmd = cmd.lower()
    args = args.strip()
    if cmd in {"/start", "/help", "помощь"}:
        return HELP
    if cmd == "курсы":
        return rates()
    if cmd == "демо":
        rows = demo()
        title = "Май 2026 - учебные расходы"
        caption = (
            title + "\nИтого " + money(totals(rows)[1]) + "\n" + analysis(rows)
        )
        return ("may.png", chart(rows, title), caption)
    db = sqlite3.connect(database.DB)
    try:
        wallet = database.Wallet(db, owner, date.today().strftime("%Y-%m-%d"))
        if cmd == "сравнить":
            return compare(wallet, args)
        if cmd == "план":
            return daily_plan(wallet)
        if cmd in EXAMPLES:
            db.execute("BEGIN IMMEDIATE")
            if message is not None:
                saved = wallet.previous(message)
                if saved:
                    return saved
            answer = change(wallet, cmd, args)
            if message is not None:
                wallet.remember(message, answer)
            db.commit()
            return answer
        if cmd in {"сводка", "история", "анализ", "график", "csv"}:
            return report(wallet, cmd, args)
    finally:
        db.close()
    return "Не понял команду. Нажмите «❔ Помощь»."
