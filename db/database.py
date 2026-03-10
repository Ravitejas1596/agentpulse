"""
Database connection and initialization for AgentPulse.
Uses SQLite for zero-cost, portable persistence.
"""

import os
import sqlite3
from pathlib import Path

# Database file location
DB_DIR = Path(__file__).parent.parent / "data"
DB_PATH = os.getenv("AGENTPULSE_DB_PATH", str(DB_DIR / "agentpulse.db"))
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection() -> sqlite3.Connection:
    """
    Get a SQLite connection with row_factory enabled.

    Returns:
        sqlite3.Connection with Row factory for dict-like access
    """
    # Ensure the data directory exists
    db_path = Path(DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent access
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """
    Initialize the database by executing the schema SQL file.
    Safe to call multiple times (uses CREATE IF NOT EXISTS).
    """
    conn = get_connection()
    try:
        with open(SCHEMA_PATH, "r") as f:
            schema_sql = f.read()
        conn.executescript(schema_sql)
        conn.commit()
        print(f"✅ Database initialized at {DB_PATH}")
    finally:
        conn.close()


def reset_db():
    """
    Drop all tables and reinitialize. USE WITH CAUTION.
    """
    conn = get_connection()
    try:
        # Disable foreign key checks so we can drop in any order
        conn.execute("PRAGMA foreign_keys=OFF")
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for table in tables:
            conn.execute(f"DROP TABLE IF EXISTS {table['name']}")
        conn.commit()
        conn.execute("PRAGMA foreign_keys=ON")
    finally:
        conn.close()

    init_db()
    print("✅ Database reset complete")


if __name__ == "__main__":
    init_db()
