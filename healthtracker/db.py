"""SQLite storage for the profile, food log and daily health metrics."""
from __future__ import annotations

import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT,
    sex TEXT,
    age INTEGER,
    height_cm REAL,
    weight_kg REAL,
    activity TEXT DEFAULT 'sedentary',
    goal TEXT DEFAULT 'maintain',
    calorie_override INTEGER
);

CREATE TABLE IF NOT EXISTS food_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,              -- YYYY-MM-DD
    logged_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    meal TEXT NOT NULL,             -- breakfast / lunch / dinner / snack
    food_key TEXT,                  -- key in nutrition.json (NULL for custom foods)
    name TEXT NOT NULL,
    servings REAL NOT NULL DEFAULT 1,
    kcal INTEGER NOT NULL,
    protein_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    source TEXT NOT NULL,           -- photo / search / custom
    confidence REAL                 -- classifier probability when source = photo
);
CREATE INDEX IF NOT EXISTS idx_food_log_day ON food_log(day);

CREATE TABLE IF NOT EXISTS daily_metrics (
    day TEXT PRIMARY KEY,
    weight_kg REAL,
    water_ml INTEGER NOT NULL DEFAULT 0,
    steps INTEGER,
    sleep_hours REAL,
    exercise_kcal INTEGER
);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path: str) -> None:
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)


# ---- profile -----------------------------------------------------------------

def get_profile() -> dict | None:
    row = get_db().execute("SELECT * FROM profile WHERE id = 1").fetchone()
    return dict(row) if row else None


def save_profile(data: dict) -> None:
    cols = ["name", "sex", "age", "height_cm", "weight_kg", "activity", "goal", "calorie_override"]
    db = get_db()
    db.execute(
        f"INSERT INTO profile (id, {', '.join(cols)}) VALUES (1, {', '.join('?' * len(cols))}) "
        f"ON CONFLICT(id) DO UPDATE SET {', '.join(f'{c}=excluded.{c}' for c in cols)}",
        [data.get(c) for c in cols],
    )
    db.commit()


# ---- food log ----------------------------------------------------------------

def add_food(entry: dict) -> int:
    cols = ["day", "meal", "food_key", "name", "servings", "kcal", "protein_g", "carbs_g",
            "fat_g", "source", "confidence"]
    db = get_db()
    cur = db.execute(
        f"INSERT INTO food_log ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        [entry.get(c) for c in cols],
    )
    db.commit()
    return cur.lastrowid


def delete_food(entry_id: int) -> None:
    db = get_db()
    db.execute("DELETE FROM food_log WHERE id = ?", (entry_id,))
    db.commit()


def foods_for_day(day: str) -> list[dict]:
    rows = get_db().execute(
        "SELECT * FROM food_log WHERE day = ? ORDER BY logged_at, id", (day,)
    ).fetchall()
    return [dict(r) for r in rows]


def daily_totals(start: str, end: str) -> dict[str, dict]:
    rows = get_db().execute(
        "SELECT day, SUM(kcal) AS kcal, SUM(protein_g) AS protein_g, SUM(carbs_g) AS carbs_g, "
        "SUM(fat_g) AS fat_g FROM food_log WHERE day BETWEEN ? AND ? GROUP BY day",
        (start, end),
    ).fetchall()
    return {r["day"]: dict(r) for r in rows}


# ---- daily metrics -----------------------------------------------------------

def get_metrics(day: str) -> dict:
    row = get_db().execute("SELECT * FROM daily_metrics WHERE day = ?", (day,)).fetchone()
    return dict(row) if row else {"day": day, "weight_kg": None, "water_ml": 0, "steps": None,
                                   "sleep_hours": None, "exercise_kcal": None}


def save_metrics(day: str, values: dict) -> None:
    """Upsert only the provided (non-None) metric columns for a day."""
    allowed = ["weight_kg", "water_ml", "steps", "sleep_hours", "exercise_kcal"]
    values = {k: v for k, v in values.items() if k in allowed and v is not None}
    if not values:
        return
    cols = list(values)
    db = get_db()
    db.execute(
        f"INSERT INTO daily_metrics (day, {', '.join(cols)}) VALUES (?, {', '.join('?' * len(cols))}) "
        f"ON CONFLICT(day) DO UPDATE SET {', '.join(f'{c}=excluded.{c}' for c in cols)}",
        [day, *values.values()],
    )
    db.commit()


def add_water(day: str, ml: int) -> int:
    current = get_metrics(day)["water_ml"] or 0
    new = max(0, current + ml)
    save_metrics(day, {"water_ml": new})
    return new


def metrics_range(start: str, end: str) -> dict[str, dict]:
    rows = get_db().execute(
        "SELECT * FROM daily_metrics WHERE day BETWEEN ? AND ?", (start, end)
    ).fetchall()
    return {r["day"]: dict(r) for r in rows}
