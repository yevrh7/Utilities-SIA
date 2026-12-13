from contextlib import contextmanager
import os
import sqlite3
from typing import Iterator

# Resolve path to project root so the .db file sits cleanly in Utilities/
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
DB_PATH = os.path.join(PROJECT_ROOT, "utilities_app.db")
SCHEMA_PATH = os.path.join(CURRENT_DIR, "schema.sql")


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Connect to SQLite database with Row factory, Foreign Keys enabled, and guaranteed close."""
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Reads schema.sql and creates all tables if they don't exist."""
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(f"Schema file not found at: {SCHEMA_PATH}")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_script = f.read()

    with get_connection() as conn:
        conn.executescript(schema_script)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(email_logs)").fetchall()
        }
        if "body" not in columns:
            conn.execute(
                "ALTER TABLE email_logs ADD COLUMN body TEXT NOT NULL DEFAULT ''"
            )


if __name__ == "__main__":
    init_db()
    print("Database tables created successfully!")