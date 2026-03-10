"""
Learn Today Agent
On-demand learning: user picks a topic → agent web-searches → Groq summarizes → saves note.

Flow:
  1. Web search for topic (DuckDuckGo via MCP)
  2. Fetch top 3 page contents
  3. Groq synthesizes a structured note (summary + key points + quiz hints)
  4. Save to SQLite notes table
  5. Optionally sync to Google Drive
"""

import asyncio
import json
import os
import re
import sys
from datetime import datetime

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

import groq as _groq_sdk

from db.database import get_connection, init_db


# ── LLM (direct groq SDK — no langchain dependency) ──────────────────────────

def _ask_groq(prompt: str, max_tokens: int = 2000) -> str:
    client = _groq_sdk.Groq(api_key=os.getenv("GROQ_API_KEY"))
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()



# ── Web search helpers (direct, bypassing MCP for speed) ─────────────────────

async def _web_search(query: str, max_results: int = 6) -> list[dict]:
    """Non-blocking DuckDuckGo search."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", "")[:600],
                })
        return results
    except Exception as e:
        print(f"  ⚠️ Search failed: {e}")
        return []


async def _news_search(topic: str, max_results: int = 5) -> list[dict]:
    """DuckDuckGo news search."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.news(topic, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("body", "")[:500],
                    "date": r.get("date", ""),
                    "source": r.get("source", ""),
                })
        return results
    except Exception as e:
        return []


# ── Main Learn Today function ──────────────────────────────────────────────────

async def learn_topic(
    topic: str,
    user_id: str = "default",
    save_to_db: bool = True,
    sync_to_drive: bool = True,
) -> dict:
    """
    Main entry point: search the web, synthesize a note, and save it.

    Args:
        topic: What the user wants to learn (e.g. "LangGraph state management")
        user_id: User ID for saving
        save_to_db: Save note to SQLite
        sync_to_drive: Sync to Google Drive if configured

    Returns:
        Note dict: {topic, summary, key_points, sources, difficulty,
                    related_topics, note_id, drive_url}
    """
    print(f"\n🔍 Learning: '{topic}'")
    now = datetime.utcnow().isoformat()

    # 1. Search web + news in parallel
    print("  📡 Searching web and news...")
    web_results, news_results = await asyncio.gather(
        _web_search(f"{topic} tutorial guide explained 2024 2025", max_results=6),
        _news_search(topic, max_results=4),
    )

    if not web_results and not news_results:
        return {"error": f"No results found for '{topic}'"}

    # 2. Build context from search snippets
    context_parts = []
    sources = []

    for r in web_results[:5]:
        if r.get("snippet"):
            context_parts.append(f"**{r['title']}** ({r['url']})\n{r['snippet']}")
            sources.append({"title": r["title"], "url": r["url"]})

    for r in news_results[:4]:
        if r.get("snippet"):
            date_str = f" [{r['date']}]" if r.get("date") else ""
            context_parts.append(f"**[NEWS{date_str}] {r['title']}** ({r['url']})\n{r['snippet']}")
            if r.get("url"):
                sources.append({"title": f"[News] {r['title']}", "url": r["url"]})

    context = "\n\n---\n\n".join(context_parts[:8])

    # 3. Groq synthesizes a structured note
    print("  🤖 Synthesizing note with Groq...")
    prompt = f"""You are an expert AI tutor creating a study note for a developer learning about: **{topic}**

Here is content collected from the web:
---
{context}
---

Create a comprehensive, structured study note. Return ONLY a valid JSON object with these fields:
{{
  "summary": "2-4 paragraph explanation in developer-friendly markdown. Use code snippets where helpful. Explain WHY this matters.",
  "key_points": ["6-8 specific, actionable bullet points the learner should remember. Start each with an action verb."],
  "difficulty": "beginner | intermediate | advanced",
  "related_topics": ["4-6 related topics to explore next"],
  "one_liner": "A single sentence that captures the core concept (for memory)",
  "practical_example": "A brief concrete example or use case (1-2 sentences)"
}}

Make it specific to {topic}. Be accurate, practical, and developer-focused. No fluff."""

    raw = _ask_groq(prompt, max_tokens=2000)
    raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()


    try:
        note_data = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: extract what we can
        note_data = {
            "summary": raw[:2000],
            "key_points": [],
            "difficulty": "intermediate",
            "related_topics": [],
            "one_liner": f"Study note for {topic}",
            "practical_example": "",
        }

    # 4. Build the final note dict
    note = {
        "user_id": user_id,
        "topic": topic,
        "summary": note_data.get("summary", ""),
        "key_points": note_data.get("key_points", []),
        "sources": sources,
        "difficulty": note_data.get("difficulty", "intermediate"),
        "related_topics": note_data.get("related_topics", []),
        "one_liner": note_data.get("one_liner", ""),
        "practical_example": note_data.get("practical_example", ""),
        "created_at": now,
        "updated_at": now,
        "drive_url": None,
        "drive_file_id": None,
    }

    print(f"  ✅ Note synthesized: {len(note['key_points'])} key points, difficulty={note['difficulty']}")

    # 5. Save to SQLite
    note_id = None
    if save_to_db:
        note_id = _save_note_to_db(note)
        note["note_id"] = note_id
        _record_learning_session(user_id, topic, note_id)
        print(f"  💾 Saved to SQLite (note_id={note_id})")

        # 5b. Auto-generate quiz questions from this note
        try:
            from agents.quiz_from_notes import generate_quiz_from_note
            quizzes = generate_quiz_from_note(note, num_questions=3)
            note["quizzes_generated"] = len(quizzes)
            print(f"  🧠 Auto-generated {len(quizzes)} quiz questions from this note")
        except Exception as e:
            print(f"  ⚠️ Quiz auto-generation failed: {e}")
            note["quizzes_generated"] = 0

    # 6. Sync to Google Drive
    if sync_to_drive:
        try:
            from api.drive_service import save_note_to_drive, is_drive_configured
            if is_drive_configured():
                drive_result = save_note_to_drive(note)
                if drive_result.get("success"):
                    note["drive_url"] = drive_result["url"]
                    note["drive_file_id"] = drive_result["file_id"]
                    if note_id:
                        _update_note_drive_info(note_id, drive_result["file_id"], drive_result["url"])
            else:
                print("  ℹ️ Google Drive not configured — skipping sync")
        except Exception as e:
            print(f"  ⚠️ Drive sync error: {e}")

    return note


# ── DB helpers ────────────────────────────────────────────────────────────────

def _save_note_to_db(note: dict) -> int:
    """Insert note into SQLite. Returns note_id."""
    init_db()
    conn = get_connection()
    try:
        # Ensure user exists
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id, created_at) VALUES (?, ?)",
            (note["user_id"], note["created_at"]),
        )
        cursor = conn.execute(
            """INSERT INTO notes
               (user_id, topic, summary, key_points, sources, difficulty,
                related_topics, tags, drive_file_id, drive_url, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                note["user_id"], note["topic"], note["summary"],
                json.dumps(note["key_points"]), json.dumps(note["sources"]),
                note["difficulty"], json.dumps(note["related_topics"]),
                "[]", note.get("drive_file_id"), note.get("drive_url"),
                note["created_at"], note["updated_at"],
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _record_learning_session(user_id: str, topic: str, note_id: int):
    """Record that user studied this topic today."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO learning_sessions (user_id, topic, note_id, studied_at) VALUES (?, ?, ?, ?)",
            (user_id, topic, note_id, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def _update_note_drive_info(note_id: int, file_id: str, url: str):
    """Update a note with Drive file info."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE notes SET drive_file_id = ?, drive_url = ? WHERE note_id = ?",
            (file_id, url, note_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_all_notes(user_id: str = "default") -> list[dict]:
    """Fetch all notes for a user."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM notes WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_learning_stats(user_id: str = "default") -> dict:
    """Get learning activity stats for the dashboard."""
    conn = get_connection()
    try:
        # Topics studied per day (last 30 days)
        daily = conn.execute(
            """SELECT DATE(studied_at) as day, COUNT(*) as count
               FROM learning_sessions WHERE user_id = ?
               AND studied_at >= datetime('now', '-30 days')
               GROUP BY day ORDER BY day""",
            (user_id,),
        ).fetchall()

        # Top topics
        top_topics = conn.execute(
            """SELECT topic, COUNT(*) as count
               FROM learning_sessions WHERE user_id = ?
               GROUP BY topic ORDER BY count DESC LIMIT 10""",
            (user_id,),
        ).fetchall()

        # Total sessions
        total = conn.execute(
            "SELECT COUNT(*) FROM learning_sessions WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

        # Unique topics
        unique = conn.execute(
            "SELECT COUNT(DISTINCT topic) FROM learning_sessions WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

        # Quiz score trend (last 30 days)
        quiz_trend = conn.execute(
            """SELECT DATE(taken_at) as day, AVG(score) as avg_score, COUNT(*) as count
               FROM quiz_results WHERE user_id = ?
               AND taken_at >= datetime('now', '-30 days')
               GROUP BY day ORDER BY day""",
            (user_id,),
        ).fetchall()

        return {
            "daily_sessions": [{"day": r["day"], "count": r["count"]} for r in daily],
            "top_topics": [{"topic": r["topic"], "count": r["count"]} for r in top_topics],
            "total_sessions": total,
            "unique_topics": unique,
            "quiz_trend": [{"day": r["day"], "avg_score": round(r["avg_score"] * 100), "count": r["count"]} for r in quiz_trend],
        }
    finally:
        conn.close()


# ── CLI entrypoint ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    topic = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "LangGraph agents"
    result = asyncio.run(learn_topic(topic))
    print("\n" + "=" * 60)
    print(f"📝 {result['topic']}")
    print("=" * 60)
    print(result.get("summary", ""))
    print("\n🔑 Key Points:")
    for kp in result.get("key_points", []):
        print(f"  • {kp}")
