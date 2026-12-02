import sqlite3
from pathlib import Path

from webhooks_example.config import settings

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Creates tables on boot so `uv run uvicorn ...` works right after `uv sync` — no separate
# migrate step. Safe to run on every start: every statement is CREATE TABLE IF NOT EXISTS.
def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(_SCHEMA_PATH.read_text())
