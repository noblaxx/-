import sqlite3
from pathlib import Path
DB = Path(__file__).with_name("budget.sqlite3")


def initialize():
    db = sqlite3.connect(DB)
    try:
        cursor = db.cursor()
        cursor.execute("""CREATE TABLE IF NOT EXISTS operations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner INTEGER NOT NULL,
            day TEXT NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
            cents INTEGER NOT NULL CHECK(cents > 0),
            category TEXT NOT NULL,
            note TEXT NOT NULL
        )""")
        cursor.execute(
            """CREATE INDEX IF NOT EXISTS by_month ON operations(owner,day)"""
        )
        cursor.execute("""CREATE TABLE IF NOT EXISTS budgets(
            owner INTEGER,
            month TEXT,
            cents INTEGER NOT NULL,
            PRIMARY KEY(owner,month)
        )""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS receipts(
            owner INTEGER, message INTEGER, answer TEXT,
            PRIMARY KEY(owner,message)
        )""")
        db.commit()
    finally:
        db.close()


class Wallet:
    def __init__(self, db, owner: int, day: str):
        self.db = db
        self.owner = owner
        self.day = day
        self.month = day[:7]

    def add(self, kind, cents, category, note):
        cursor = self.db.execute(
            """INSERT INTO operations(owner,day,kind,cents,category,note)
               VALUES (?,?,?,?,?,?)""",
            (self.owner, self.day, kind, cents, category, note),
        )
        return cursor.lastrowid

    def remove(self, number):
        cursor = self.db.execute(
            "DELETE FROM operations WHERE owner=? AND id=?",
            (self.owner, number),
        )
        return cursor.rowcount == 1

    def rows(self, month):
        cursor = self.db.execute(
            """SELECT id,day,kind,cents,category,note FROM operations
               WHERE owner=? AND day LIKE ? ORDER BY day,id""",
            (self.owner, month + "-%"),
        )
        fields = ["id", "day", "kind", "cents", "category", "note"]
        return [dict(zip(fields, row)) for row in cursor.fetchall()]

    def set_limit(self, cents):
        self.db.execute(
            "INSERT OR REPLACE INTO budgets VALUES (?,?,?)",
            (self.owner, self.month, cents),
        )

    def limit(self, month):
        row = self.db.execute(
            "SELECT cents FROM budgets WHERE owner=? AND month=?",
            (self.owner, month),
        ).fetchone()
        return row[0] if row else None

    def previous(self, message):
        row = self.db.execute(
            "SELECT answer FROM receipts WHERE owner=? AND message=?",
            (self.owner, message),
        ).fetchone()
        return row[0] if row else None

    def remember(self, message, answer):
        self.db.execute(
            "INSERT INTO receipts VALUES (?,?,?)",
            (self.owner, message, answer),
        )
