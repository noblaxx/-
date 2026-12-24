import csv
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

ROOT = Path(__file__).parent


def demo():
    rows = []
    with open(ROOT / "transactions.csv", encoding="utf-8-sig") as file:
        for i, row in enumerate(csv.DictReader(file), 1):
            rows.append(
                {
                    "id": i,
                    "day": row["date"],
                    "kind": "expense",
                    "cents": int(Decimal(row["amount"]) * 100),
                    "category": row["category"],
                    "note": row["description"],
                }
            )
    return rows


def money(cents):
    sign = "−" if cents < 0 else ""
    rub, kop = abs(cents) // 100, abs(cents) % 100
    whole = " ".join(f"{rub:,}".split(","))
    fraction = f",{kop:02d}" if kop else ""
    return f"{sign}{whole}{fraction} ₽"


def totals(rows):
    income = 0
    spent = 0
    for row in rows:
        if row["kind"] == "income":
            income += row["cents"]
        else:
            spent += row["cents"]
    return income, spent


def summary(rows, month, limit=None):
    income, spent = totals(rows)
    lines = [
        f"💳 Сводка - {month}\n",
        f"➕ Доходы   {money(income)}",
        f"➖ Расходы   {money(spent)}",
        f"\nИтог месяца   {money(income - spent)}",
    ]
    if limit:
        left = limit - spent
        blocks = min(10, spent * 10 // limit)
        lines.append("\n🎯 Лимит   " + money(limit))
        lines.append(
            "▰" * blocks + "▱" * (10 - blocks) + f"  {spent / limit:.1%}"
        )
        if left < 0:
            lines.append("⚠ Перерасход   " + money(-left))
        else:
            lines.append("До лимита   " + money(left))
    else:
        lines.append("\n🎯 Нажми «Лимит», чтобы задать бюджет.")
    return "\n".join(lines)


def expenses(rows):
    data = pd.DataFrame(rows, columns=["day", "category", "kind", "cents"])
    return data[data["kind"] == "expense"]


def categories(frame):
    return (
        frame.groupby("category")["cents"].sum().sort_values(ascending=False)
    )


def analysis(rows):
    frame = expenses(rows)
    if frame.empty:
        return "Пока нет расходов."
    amounts = frame["cents"].to_numpy()
    lines = [
        f"📊 Анализ расходов - {len(frame)} покупок\n",
        "Средний чек   " + money(round(np.mean(amounts))),
        "Медиана   " + money(round(np.median(amounts))),
        "Максимум   " + money(int(np.max(amounts))),
        "",
    ]
    groups = categories(frame)
    lines.append("По категориям")
    for name, value in groups.head(12).items():
        lines.append(f"{name} - {money(value)} - {value / groups.sum():.1%}")
    if len(groups) > 12:
        lines.append("Остальные категории - в CSV")
    return "\n".join(lines)


def chart(rows, title):
    frame = expenses(rows)
    if frame.empty:
        raise ValueError("Для графика нужен хотя бы один расход.")
    groups = categories(frame).head(7).sort_values() / 100
    days = frame.groupby("day")["cents"].sum() / 100
    fig = Figure(figsize=(10, 7), layout="constrained", facecolor="#f5f8fc")
    top, bottom = fig.subplots(2, 1)
    fig.suptitle(title, fontsize=18, color="#153557", weight="bold")
    bars = top.barh(groups.index, groups.values, color="#0E1FB9")
    top.bar_label(bars, fmt="%.2f", padding=5)
    top.set_xlim(0, groups.max() * 1.32)
    top.set_title("Крупнейшие категории - до семи, ₽", loc="left")
    top.set_xticks([])
    cumulative = []
    total = 0
    for value in days.values:
        total += value
        cumulative.append(total)
    x = [int(day[-2:]) for day in days.index]
    bottom.plot(x, cumulative, marker="o", color="#3059c8")
    bottom.set_title("Расходы нарастающим итогом, ₽", loc="left")
    bottom.set_xlabel("День месяца")
    bottom.set_xlim(0, 32)
    bottom.set_ylim(bottom=0)
    bottom.grid(axis="y", alpha=0.22)
    for ax in (top, bottom):
        ax.spines[:].set_visible(False)
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=125)
    return buffer.getvalue()


def safe_cell(value):
    if value.strip()[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def export(rows):
    file = StringIO()
    writer = csv.writer(file, delimiter=";")
    writer.writerow(["Номер", "Дата", "Тип", "Рубли", "Категория", "Описание"])
    for row in rows:
        rub, kop = row["cents"] // 100, row["cents"] % 100
        writer.writerow(
            [
                row["id"],
                row["day"],
                "Доход" if row["kind"] == "income" else "Расход",
                f"{rub},{kop:02d}",
                safe_cell(row["category"]),
                safe_cell(row["note"]),
            ]
        )
    return file.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    data = demo()
    print(analysis(data))
    print(totals(data))
    (ROOT / "may.png").write_bytes(chart(data, "Май 2026"))
