"""
ui/backend.py — Direct Python backend for Streamlit Cloud deployment.

Replaces HTTP calls to FastAPI with direct function imports.
Works both locally (reads .env) and on Streamlit Community Cloud (reads st.secrets).
"""

import asyncio
import json
import os
import smtplib
import sys
import uuid
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── Project root in path ───────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── Load secrets: Streamlit Cloud first, then .env ────────────────────────────
def _load_secrets():
    """Pull secrets from st.secrets (cloud) or .env (local)."""
    try:
        import streamlit as st
        for key in ["GROQ_API_KEY", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD"]:
            val = st.secrets.get(key, "")
            if val:
                os.environ[key] = val
    except Exception:
        pass
    # Always also try .env as fallback
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass

_load_secrets()

# ── DB layer ──────────────────────────────────────────────────────────────────
from db.database import init_db, get_connection

# Initialise DB (creates tables if needed)
init_db()


def _ensure_user(conn, user_id="default"):
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id, created_at) VALUES (?, ?)",
        (user_id, datetime.utcnow().isoformat()),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# NEWSLETTER
# ═══════════════════════════════════════════════════════════════════════════════

def get_latest_issue() -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM newsletter_issues ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        secs = row["sections"]
        return {
            "issue_id":   row["issue_id"],
            "title":      row["title"],
            "sections":   json.loads(secs) if secs else {},
            "created_at": row["created_at"],
        }
    finally:
        conn.close()


def get_issues(limit: int = 10) -> dict:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT issue_id, title, created_at FROM newsletter_issues ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return {"issues": [dict(r) for r in rows]}
    finally:
        conn.close()


def run_pipeline() -> dict:
    """Run the full newsletter pipeline synchronously."""
    from agents.pipeline import run_pipeline as _run
    try:
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(_run())
        loop.close()
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


def subscribe(email: str) -> dict:
    conn = get_connection()
    try:
        _ensure_user(conn)
        conn.execute(
            "INSERT OR IGNORE INTO subscribers (email, user_id, subscribed_at, active) VALUES (?, ?, ?, ?)",
            (email, "default", datetime.utcnow().isoformat(), 1),
        )
        conn.commit()
        return {"message": "Subscribed successfully", "email": email}
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# LEARN TODAY
# ═══════════════════════════════════════════════════════════════════════════════

def learn_topic(topic: str, sync_to_drive: bool = False) -> dict:
    """Search the web, synthesise a note with Groq, save to DB."""
    from agents.learn_today import learn_topic as _learn
    try:
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(
            _learn(topic=topic, user_id="default", save_to_db=True, sync_to_drive=sync_to_drive)
        )
        loop.close()
        return result
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
# NOTES
# ═══════════════════════════════════════════════════════════════════════════════

def get_notes(search: str = "", limit: int = 50) -> dict:
    conn = get_connection()
    try:
        if search:
            rows = conn.execute(
                """SELECT note_id, topic, summary, key_points, sources, difficulty,
                          related_topics, tags, drive_url, created_at
                   FROM notes WHERE user_id = 'default'
                   AND (topic LIKE ? OR summary LIKE ? OR tags LIKE ?)
                   ORDER BY created_at DESC LIMIT ?""",
                (f"%{search}%", f"%{search}%", f"%{search}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT note_id, topic, summary, key_points, sources, difficulty,
                          related_topics, tags, drive_url, created_at
                   FROM notes WHERE user_id = 'default'
                   ORDER BY created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        notes = []
        for r in rows:
            summ = r["summary"] or ""
            notes.append({
                "note_id":   r["note_id"],
                "topic":     r["topic"],
                "summary":   summ[:300] + "…" if len(summ) > 300 else summ,
                "key_points": json.loads(r["key_points"] or "[]"),
                "difficulty": r["difficulty"],
                "tags":       json.loads(r["tags"] or "[]"),
                "drive_url":  r["drive_url"],
                "created_at": r["created_at"],
            })
        return {"notes": notes, "total": len(notes)}
    finally:
        conn.close()


def get_note(note_id: int) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM notes WHERE note_id = ? AND user_id = 'default'", (note_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "note_id":        row["note_id"],
            "topic":          row["topic"],
            "summary":        row["summary"],
            "key_points":     json.loads(row["key_points"] or "[]"),
            "sources":        json.loads(row["sources"] or "[]"),
            "difficulty":     row["difficulty"],
            "related_topics": json.loads(row["related_topics"] or "[]"),
            "tags":           json.loads(row["tags"] or "[]"),
            "drive_url":      row["drive_url"],
            "created_at":     row["created_at"],
        }
    finally:
        conn.close()


def delete_note(note_id: int) -> dict:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM notes WHERE note_id = ? AND user_id = 'default'", (note_id,))
        conn.commit()
        return {"message": "Deleted", "note_id": note_id}
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# QUIZ
# ═══════════════════════════════════════════════════════════════════════════════

def get_quiz_questions(limit: int = 8, show_all: bool = False) -> dict:
    conn = get_connection()
    try:
        today = datetime.utcnow().date().isoformat()
        if show_all:
            rows = conn.execute(
                """SELECT q.quiz_id, q.topic, q.difficulty, q.question, q.options,
                          q.correct_answer, q.explanation
                   FROM quiz_questions q
                   ORDER BY RANDOM()
                   LIMIT ?""",
                (limit,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT q.quiz_id, q.topic, q.difficulty, q.question, q.options,
                          q.correct_answer, q.explanation
                   FROM quiz_questions q
                   LEFT JOIN sm2_state s ON q.quiz_id = s.quiz_id AND s.user_id = 'default'
                   WHERE s.next_review IS NULL OR s.next_review <= ?
                   ORDER BY COALESCE(s.next_review, '1970-01-01') ASC
                   LIMIT ?""",
                (today, limit),
            ).fetchall()
        questions = []
        for r in rows:
            try:
                opts = json.loads(r["options"]) if r["options"] else {}
            except Exception:
                opts = {}
            questions.append({
                "quiz_id":       r["quiz_id"],
                "topic":         r["topic"],
                "difficulty":    r["difficulty"],
                "question":      r["question"],
                "options":       opts,
                "correct_answer": r["correct_answer"],
                "explanation":   r["explanation"],
            })
        return {"questions": questions, "count": len(questions)}
    finally:
        conn.close()


def submit_quiz_answer(quiz_id: str, quality: int) -> dict:
    """Record a quiz answer and update SM-2 spaced repetition state."""
    from db.sm2 import calculate_next_review
    conn = get_connection()
    try:
        # Get current SM-2 state for this question
        row = conn.execute(
            "SELECT repetitions, easiness, interval_days FROM sm2_state WHERE quiz_id=? AND user_id='default'",
            (quiz_id,),
        ).fetchone()
        reps     = row["repetitions"]  if row else 0
        easiness = row["easiness"]     if row else 2.5
        interval = row["interval_days"] if row else 0

        # Calculate new SM-2 state
        result = calculate_next_review(quality, reps, easiness, interval)

        next_review = result["next_review_date"][:10]  # date only

        # Upsert sm2_state
        conn.execute(
            """INSERT INTO sm2_state (quiz_id, user_id, repetitions, easiness, interval_days, next_review, last_reviewed)
               VALUES (?, 'default', ?, ?, ?, ?, ?)
               ON CONFLICT(quiz_id, user_id) DO UPDATE SET
                 repetitions=excluded.repetitions,
                 easiness=excluded.easiness,
                 interval_days=excluded.interval_days,
                 next_review=excluded.next_review,
                 last_reviewed=excluded.last_reviewed""",
            (quiz_id, result["repetitions"], result["easiness"],
             result["interval"], next_review, datetime.utcnow().isoformat()),
        )
        # Record quiz result
        score = quality / 5.0
        conn.execute(
            "INSERT INTO quiz_results (quiz_id, user_id, score, answered_at) VALUES (?, 'default', ?, ?)",
            (quiz_id, score, datetime.utcnow().isoformat()),
        )
        conn.commit()
        return {
            "interval_days": result["interval"],
            "next_review":   next_review,
            "easiness":      result["easiness"],
            "repetitions":   result["repetitions"],
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        conn.close()


def generate_quizzes_from_notes() -> dict:
    from agents.quiz_from_notes import generate_quizzes_for_all_notes
    count = generate_quizzes_for_all_notes("default")
    return {"success": True, "quizzes_generated": count,
            "message": f"Generated {count} new quiz questions"}


# ═══════════════════════════════════════════════════════════════════════════════
# DASHBOARD STATS
# ═══════════════════════════════════════════════════════════════════════════════

def get_dashboard_stats() -> dict:
    from agents.learn_today import get_learning_stats
    stats = get_learning_stats("default")

    conn = get_connection()
    try:
        notes_count = conn.execute(
            "SELECT COUNT(*) FROM notes WHERE user_id = 'default'"
        ).fetchone()[0]

        upcoming = conn.execute(
            """SELECT q.topic, s.next_review, s.interval_days
               FROM sm2_state s JOIN quiz_questions q ON s.quiz_id = q.quiz_id
               WHERE s.user_id = 'default' ORDER BY s.next_review ASC LIMIT 10""",
        ).fetchall()
    finally:
        conn.close()

    stats["notes_count"] = notes_count
    stats["upcoming_reviews"] = [
        {"topic": r["topic"], "next_review": r["next_review"], "interval_days": r["interval_days"]}
        for r in upcoming
    ]
    return stats


def get_user_profile() -> dict:
    conn = get_connection()
    try:
        _ensure_user(conn)
        conn.commit()
        topics = conn.execute(
            "SELECT topic, skill_level, interest_weight FROM user_topics WHERE user_id = 'default'",
        ).fetchall()
        quiz_stats = conn.execute(
            "SELECT COUNT(*) as total, AVG(score) as avg_score FROM quiz_results WHERE user_id = 'default'",
        ).fetchone()
        return {
            "user_id": "default",
            "topics": [dict(t) for t in topics],
            "quiz_stats": {
                "total_taken": quiz_stats["total"] or 0,
                "avg_score":   round(quiz_stats["avg_score"] or 0, 2),
            },
        }
    finally:
        conn.close()


def set_user_interests(topics: list[dict]) -> dict:
    conn = get_connection()
    try:
        _ensure_user(conn)
        for t in topics:
            conn.execute(
                """INSERT INTO user_topics (user_id, topic, skill_level, interest_weight)
                   VALUES ('default', ?, 'beginner', ?)
                   ON CONFLICT(user_id, topic) DO UPDATE SET interest_weight = excluded.interest_weight""",
                (t["topic"], t.get("interest_weight", 1.0)),
            )
        conn.commit()
        return {"message": "Interests updated", "topics": topics}
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# EMAIL REPORT
# ═══════════════════════════════════════════════════════════════════════════════

def send_progress_report(email: str) -> dict:
    gmail_addr = os.getenv("GMAIL_ADDRESS", "")
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD", "")
    if not gmail_addr or not gmail_pass:
        return {"success": False, "error": "Gmail credentials not set in Secrets"}

    stats = get_dashboard_stats()
    conn = get_connection()
    try:
        notes_count = conn.execute("SELECT COUNT(*) FROM notes WHERE user_id='default'").fetchone()[0]
        quiz_row = conn.execute("SELECT COUNT(*), AVG(score) FROM quiz_results WHERE user_id='default'").fetchone()
    finally:
        conn.close()

    total_q = quiz_row[0] or 0
    avg_q   = round((quiz_row[1] or 0) * 100, 1)
    topics  = "\n".join(f"  • {t['topic']} ({t['count']}×)" for t in stats.get("top_topics", [])[:8])

    body_html = f"""
<html><body style="font-family:Inter,sans-serif;max-width:600px;margin:0 auto;padding:20px;color:#1f2937;">
<h2 style="color:#6366f1;">🤖 AgentPulse — Your Learning Report</h2>
<p>Here's your learning progress summary:</p>
<table style="width:100%;border-collapse:collapse;margin:20px 0;">
<tr style="background:#f3f4f6;">
  <td style="padding:12px;font-weight:600;">📚 Study Sessions</td>
  <td style="padding:12px;font-size:1.4rem;color:#6366f1;"><b>{stats.get("total_sessions", 0)}</b></td>
</tr>
<tr>
  <td style="padding:12px;font-weight:600;">🧩 Unique Topics</td>
  <td style="padding:12px;font-size:1.4rem;color:#6366f1;"><b>{stats.get("unique_topics", 0)}</b></td>
</tr>
<tr style="background:#f3f4f6;">
  <td style="padding:12px;font-weight:600;">📝 Notes Saved</td>
  <td style="padding:12px;font-size:1.4rem;color:#6366f1;"><b>{notes_count}</b></td>
</tr>
<tr>
  <td style="padding:12px;font-weight:600;">🧠 Quizzes Taken</td>
  <td style="padding:12px;font-size:1.4rem;color:#6366f1;"><b>{total_q}</b></td>
</tr>
<tr style="background:#f3f4f6;">
  <td style="padding:12px;font-weight:600;">📈 Avg Quiz Score</td>
  <td style="padding:12px;font-size:1.4rem;color:#10b981;"><b>{avg_q}%</b></td>
</tr>
</table>
<h3 style="color:#6366f1;">🏆 Most Studied Topics</h3>
<pre style="background:#f3f4f6;padding:14px;border-radius:8px;">{topics or "  No sessions yet"}</pre>
<p style="color:#6b7280;font-size:0.85rem;">
  Generated by AgentPulse · {datetime.utcnow().strftime("%Y-%m-%d %H:%M")} UTC
</p>
</body></html>"""

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🤖 AgentPulse: Learning Report — {datetime.utcnow().strftime('%b %d')}"
        msg["From"]    = gmail_addr
        msg["To"]      = email
        msg.attach(MIMEText(body_html, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_addr, gmail_pass)
            server.sendmail(gmail_addr, email, msg.as_string())
        return {"success": True, "message": f"Report sent to {email}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
