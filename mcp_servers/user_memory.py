"""
MCP Server: User Memory
Manages user learning profile and preferences in SQLite.
This is the most interesting MCP server — it enables the personalization loop.
Transport: stdio
"""

import json
import sys
import os
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import get_connection, init_db
from fastmcp import FastMCP

mcp = FastMCP("user-memory", instructions="Read and update user learning profiles for personalized content delivery")

DEFAULT_USER_ID = "default"


@mcp.tool()
async def get_user_profile(user_id: str = DEFAULT_USER_ID) -> dict:
    """
    Read a user's complete learning profile and preferences.

    Args:
        user_id: User identifier (default: 'default')

    Returns:
        Dict with: user_id, topics (with skill levels), articles_read count,
        quiz_scores (avg, recent), knowledge_gaps, total_quizzes_taken, created_at
    """
    conn = get_connection()
    try:
        # Get or create user
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            conn.execute(
                "INSERT INTO users (user_id, created_at) VALUES (?, ?)",
                (user_id, datetime.utcnow().isoformat()),
            )
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()

        # Get topic interests and skill levels
        topics = conn.execute(
            "SELECT topic, skill_level, interest_weight FROM user_topics WHERE user_id = ?",
            (user_id,),
        ).fetchall()

        # Count articles read
        articles_count = conn.execute(
            "SELECT COUNT(*) FROM articles_read WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

        # Recent articles (last 10)
        recent_articles = conn.execute(
            "SELECT title, source, read_at FROM articles_read WHERE user_id = ? ORDER BY read_at DESC LIMIT 10",
            (user_id,),
        ).fetchall()

        # Quiz performance
        quiz_stats = conn.execute(
            """SELECT 
                COUNT(*) as total,
                AVG(score) as avg_score,
                SUM(CASE WHEN score >= 0.8 THEN 1 ELSE 0 END) as high_scores
            FROM quiz_results WHERE user_id = ?""",
            (user_id,),
        ).fetchone()

        # Knowledge gaps (topics where quiz scores are low)
        knowledge_gaps = conn.execute(
            """SELECT topic, AVG(score) as avg_score, COUNT(*) as attempts
            FROM quiz_results WHERE user_id = ?
            GROUP BY topic HAVING avg_score < 0.7
            ORDER BY avg_score ASC LIMIT 5""",
            (user_id,),
        ).fetchall()

        return {
            "user_id": user_id,
            "created_at": user["created_at"] if user else None,
            "topics": [
                {"topic": t["topic"], "skill_level": t["skill_level"], "interest_weight": t["interest_weight"]}
                for t in topics
            ],
            "articles_read_count": articles_count,
            "recent_articles": [
                {"title": a["title"], "source": a["source"], "read_at": a["read_at"]}
                for a in recent_articles
            ],
            "quiz_stats": {
                "total_taken": quiz_stats["total"] if quiz_stats else 0,
                "avg_score": round(quiz_stats["avg_score"], 2) if quiz_stats and quiz_stats["avg_score"] else 0,
                "high_score_count": quiz_stats["high_scores"] if quiz_stats else 0,
            },
            "knowledge_gaps": [
                {"topic": g["topic"], "avg_score": round(g["avg_score"], 2), "attempts": g["attempts"]}
                for g in knowledge_gaps
            ],
        }
    finally:
        conn.close()


@mcp.tool()
async def update_user_memory(
    user_id: str = DEFAULT_USER_ID,
    interaction_type: str = "article_read",
    data: str = "{}",
) -> bool:
    """
    Update user memory after an interaction (reading, quiz, preference change).

    Args:
        user_id: User identifier
        interaction_type: One of 'article_read', 'quiz_taken', 'topic_update', 'preference_update'
        data: JSON string with interaction details:
            - article_read: {"title": str, "source": str, "topics": [str]}
            - quiz_taken: {"topic": str, "score": float, "quiz_id": str}
            - topic_update: {"topic": str, "skill_level": str, "interest_weight": float}
            - preference_update: {"key": str, "value": str}

    Returns:
        True if update was successful
    """
    parsed_data = json.loads(data) if isinstance(data, str) else data
    conn = get_connection()

    try:
        # Ensure user exists
        user = conn.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            conn.execute(
                "INSERT INTO users (user_id, created_at) VALUES (?, ?)",
                (user_id, datetime.utcnow().isoformat()),
            )

        if interaction_type == "article_read":
            conn.execute(
                "INSERT INTO articles_read (user_id, title, source, topics, read_at) VALUES (?, ?, ?, ?, ?)",
                (
                    user_id,
                    parsed_data.get("title", ""),
                    parsed_data.get("source", ""),
                    json.dumps(parsed_data.get("topics", [])),
                    datetime.utcnow().isoformat(),
                ),
            )
            # Update skill levels for related topics
            for topic in parsed_data.get("topics", []):
                _upsert_topic_skill(conn, user_id, topic)

        elif interaction_type == "quiz_taken":
            conn.execute(
                "INSERT INTO quiz_results (user_id, quiz_id, topic, score, taken_at) VALUES (?, ?, ?, ?, ?)",
                (
                    user_id,
                    parsed_data.get("quiz_id", ""),
                    parsed_data.get("topic", ""),
                    parsed_data.get("score", 0.0),
                    datetime.utcnow().isoformat(),
                ),
            )

        elif interaction_type == "topic_update":
            conn.execute(
                """INSERT INTO user_topics (user_id, topic, skill_level, interest_weight)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, topic) DO UPDATE SET
                    skill_level = excluded.skill_level,
                    interest_weight = excluded.interest_weight""",
                (
                    user_id,
                    parsed_data.get("topic", ""),
                    parsed_data.get("skill_level", "beginner"),
                    parsed_data.get("interest_weight", 1.0),
                ),
            )

        conn.commit()
        return True

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def _upsert_topic_skill(conn, user_id: str, topic: str):
    """Increment topic familiarity based on articles read."""
    existing = conn.execute(
        "SELECT skill_level, interest_weight FROM user_topics WHERE user_id = ? AND topic = ?",
        (user_id, topic),
    ).fetchone()

    if existing:
        # Articles read helps level up gradually
        levels = ["beginner", "intermediate", "advanced", "expert"]
        current_idx = levels.index(existing["skill_level"]) if existing["skill_level"] in levels else 0
        # Count articles on this topic
        count = conn.execute(
            "SELECT COUNT(*) FROM articles_read WHERE user_id = ? AND topics LIKE ?",
            (user_id, f'%"{topic}"%'),
        ).fetchone()[0]
        # Level up every 5 articles
        new_idx = min(current_idx, min(len(levels) - 1, count // 5))
        if new_idx > current_idx:
            conn.execute(
                "UPDATE user_topics SET skill_level = ? WHERE user_id = ? AND topic = ?",
                (levels[new_idx], user_id, topic),
            )
    else:
        conn.execute(
            "INSERT INTO user_topics (user_id, topic, skill_level, interest_weight) VALUES (?, ?, ?, ?)",
            (user_id, topic, "beginner", 1.0),
        )


@mcp.tool()
async def set_user_interests(user_id: str = DEFAULT_USER_ID, topics: str = "[]") -> bool:
    """
    Set or update user's topic interests.

    Args:
        user_id: User identifier
        topics: JSON string list of dicts: [{"topic": str, "interest_weight": float}]

    Returns:
        True if successful
    """
    parsed_topics = json.loads(topics) if isinstance(topics, str) else topics
    conn = get_connection()
    try:
        for t in parsed_topics:
            conn.execute(
                """INSERT INTO user_topics (user_id, topic, skill_level, interest_weight)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, topic) DO UPDATE SET interest_weight = excluded.interest_weight""",
                (user_id, t["topic"], "beginner", t.get("interest_weight", 1.0)),
            )
        conn.commit()
        return True
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    mcp.run(transport="stdio")
