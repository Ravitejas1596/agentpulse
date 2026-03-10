"""
Tests for the SQLite database layer.
"""
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

# Use a temp DB for testing
os.environ["AGENTPULSE_DB_PATH"] = os.path.join(tempfile.gettempdir(), "agentpulse_test.db")

from db.database import init_db, get_connection, reset_db


@pytest.fixture(autouse=True)
def fresh_db():
    """Reset DB before each test."""
    reset_db()
    yield


def test_init_db_creates_tables():
    conn = get_connection()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = {t["name"] for t in tables}
    conn.close()

    assert "users" in table_names
    assert "user_topics" in table_names
    assert "articles_read" in table_names
    assert "quiz_questions" in table_names
    assert "quiz_results" in table_names
    assert "sm2_state" in table_names
    assert "newsletter_issues" in table_names


def test_user_insert_and_fetch():
    conn = get_connection()
    conn.execute(
        "INSERT INTO users (user_id, created_at) VALUES (?, ?)",
        ("test_user", "2024-01-01")
    )
    conn.commit()
    user = conn.execute("SELECT * FROM users WHERE user_id = ?", ("test_user",)).fetchone()
    conn.close()
    assert user["user_id"] == "test_user"


def test_user_topics_upsert():
    conn = get_connection()
    conn.execute("INSERT INTO users (user_id, created_at) VALUES (?, ?)", ("u1", "2024-01-01"))
    conn.execute(
        "INSERT INTO user_topics (user_id, topic, skill_level, interest_weight) VALUES (?, ?, ?, ?)",
        ("u1", "LangGraph", "beginner", 1.5)
    )
    conn.execute(
        """INSERT INTO user_topics (user_id, topic, skill_level, interest_weight)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, topic) DO UPDATE SET interest_weight = excluded.interest_weight""",
        ("u1", "LangGraph", "beginner", 2.0)
    )
    conn.commit()
    t = conn.execute("SELECT interest_weight FROM user_topics WHERE user_id = ? AND topic = ?", ("u1", "LangGraph")).fetchone()
    conn.close()
    assert t["interest_weight"] == 2.0


def test_newsletter_issue_insert():
    conn = get_connection()
    conn.execute(
        "INSERT INTO newsletter_issues (title, content_markdown, content_html, sections, created_at) VALUES (?, ?, ?, ?, ?)",
        ("Test Issue", "# Test", "<h1>Test</h1>", "{}", "2024-01-01")
    )
    conn.commit()
    issue = conn.execute("SELECT * FROM newsletter_issues").fetchone()
    conn.close()
    assert issue["title"] == "Test Issue"
