"""
AgentPulse — FastAPI REST API Layer

Endpoints:
- POST /subscribe — email subscription
- GET /latest-issue — most recent newsletter
- GET /issues — past issues list
- GET /quiz — due quiz questions
- POST /quiz-answer — submit answer, update SM-2
- POST /run-pipeline — trigger pipeline manually
- GET /user-profile — current learning state
- POST /user-interests — set user topic interests
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

from db.database import init_db, get_connection

# Initialize database on startup
init_db()

app = FastAPI(
    title="AgentPulse API",
    description="Personalized Agentic AI Newsletter & Learning Intelligence System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic Models ---

class SubscribeRequest(BaseModel):
    email: str

class QuizAnswerRequest(BaseModel):
    quiz_id: str
    quality: int  # 0-5 SM-2 quality rating
    user_id: str = "default"

class UserInterestsRequest(BaseModel):
    topics: list[dict]  # [{"topic": str, "interest_weight": float}]
    user_id: str = "default"


# --- Endpoints ---

@app.get("/")
async def root():
    return {
        "app": "AgentPulse",
        "version": "1.0.0",
        "description": "Personalized Agentic AI Newsletter & Learning System",
        "endpoints": [
            "GET /latest-issue",
            "GET /issues",
            "GET /quiz",
            "POST /quiz-answer",
            "POST /subscribe",
            "POST /run-pipeline",
            "GET /user-profile",
            "POST /user-interests",
        ],
    }


@app.get("/latest-issue")
async def get_latest_issue():
    """Get the most recent newsletter issue."""
    conn = get_connection()
    try:
        issue = conn.execute(
            "SELECT * FROM newsletter_issues ORDER BY created_at DESC LIMIT 1"
        ).fetchone()

        if not issue:
            raise HTTPException(status_code=404, detail="No issues published yet")

        return {
            "issue_id": issue["issue_id"],
            "title": issue["title"],
            "content_markdown": issue["content_markdown"],
            "content_html": issue["content_html"],
            "sections": json.loads(issue["sections"]) if issue["sections"] else {},
            "created_at": issue["created_at"],
        }
    finally:
        conn.close()


@app.get("/issues")
async def get_issues(limit: int = 10, offset: int = 0):
    """List past newsletter issues."""
    conn = get_connection()
    try:
        issues = conn.execute(
            "SELECT issue_id, title, created_at, sent_at FROM newsletter_issues ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()

        total = conn.execute("SELECT COUNT(*) FROM newsletter_issues").fetchone()[0]

        return {
            "issues": [
                {
                    "issue_id": i["issue_id"],
                    "title": i["title"],
                    "created_at": i["created_at"],
                    "sent_at": i["sent_at"],
                }
                for i in issues
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    finally:
        conn.close()


@app.get("/quiz")
async def get_quiz(user_id: str = "default", limit: int = 5):
    """Get quiz questions due for review."""
    conn = get_connection()
    try:
        now = datetime.utcnow().isoformat()
        questions = conn.execute(
            """SELECT q.quiz_id, q.topic, q.difficulty, q.question, q.options,
                      q.correct_answer, q.explanation,
                      COALESCE(s.repetitions, 0) as repetitions,
                      COALESCE(s.easiness, 2.5) as easiness,
                      COALESCE(s.interval_days, 0) as interval_days,
                      s.next_review
            FROM quiz_questions q
            LEFT JOIN sm2_state s ON q.quiz_id = s.quiz_id AND s.user_id = ?
            WHERE s.next_review IS NULL OR s.next_review <= ?
            ORDER BY s.next_review ASC NULLS FIRST
            LIMIT ?""",
            (user_id, now, limit),
        ).fetchall()

        return {
            "questions": [
                {
                    "quiz_id": q["quiz_id"],
                    "topic": q["topic"],
                    "difficulty": q["difficulty"],
                    "question": q["question"],
                    "options": json.loads(q["options"]),
                    "correct_answer": q["correct_answer"],
                    "explanation": q["explanation"],
                }
                for q in questions
            ],
            "count": len(questions),
            "user_id": user_id,
        }
    finally:
        conn.close()


@app.post("/quiz-answer")
async def submit_quiz_answer(req: QuizAnswerRequest):
    """Submit a quiz answer and update SM-2 spaced repetition state."""
    from db.sm2 import SM2, SM2Card

    if not 0 <= req.quality <= 5:
        raise HTTPException(status_code=400, detail="Quality must be 0-5")

    conn = get_connection()
    try:
        # Get current SM-2 state
        state = conn.execute(
            "SELECT repetitions, easiness, interval_days FROM sm2_state WHERE user_id = ? AND quiz_id = ?",
            (req.user_id, req.quiz_id),
        ).fetchone()

        card = SM2Card(
            repetitions=state["repetitions"] if state else 0,
            easiness=state["easiness"] if state else 2.5,
            interval=state["interval_days"] if state else 0,
        )

        updated = SM2.review(card, req.quality)
        next_review = SM2.next_review_date(updated)

        # Upsert SM-2 state
        conn.execute(
            """INSERT INTO sm2_state (user_id, quiz_id, repetitions, easiness, interval_days, next_review, last_review)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, quiz_id) DO UPDATE SET
                repetitions = excluded.repetitions, easiness = excluded.easiness,
                interval_days = excluded.interval_days, next_review = excluded.next_review,
                last_review = excluded.last_review""",
            (req.user_id, req.quiz_id, updated.repetitions, updated.easiness,
             updated.interval, next_review.isoformat(), datetime.utcnow().isoformat()),
        )

        # Record result
        q = conn.execute("SELECT topic FROM quiz_questions WHERE quiz_id = ?", (req.quiz_id,)).fetchone()
        topic = q["topic"] if q else "unknown"

        conn.execute(
            "INSERT INTO quiz_results (user_id, quiz_id, topic, score, taken_at) VALUES (?, ?, ?, ?, ?)",
            (req.user_id, req.quiz_id, topic, req.quality / 5.0, datetime.utcnow().isoformat()),
        )
        conn.commit()

        return {
            "quiz_id": req.quiz_id,
            "quality": req.quality,
            "next_review": next_review.isoformat(),
            "interval_days": updated.interval,
        }
    finally:
        conn.close()


@app.post("/subscribe")
async def subscribe(req: SubscribeRequest):
    """Subscribe an email for newsletter delivery."""
    conn = get_connection()
    try:
        # Ensure default user exists (satisfies FK constraint)
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id, created_at) VALUES (?, ?)",
            ("default", datetime.utcnow().isoformat()),
        )
        existing = conn.execute("SELECT email FROM subscribers WHERE email = ?", (req.email,)).fetchone()
        if existing:
            conn.commit()
            return {"message": "Already subscribed", "email": req.email}

        conn.execute(
            "INSERT INTO subscribers (email, user_id, subscribed_at, active) VALUES (?, ?, ?, ?)",
            (req.email, "default", datetime.utcnow().isoformat(), 1),
        )
        conn.commit()
        return {"message": "Subscribed successfully", "email": req.email}
    finally:
        conn.close()


@app.post("/run-pipeline")
async def trigger_pipeline():
    """
    Trigger the newsletter pipeline.
    Uses the standalone DuckDuckGo+Groq pipeline (no broken LangGraph/MCP imports).
    Returns results synchronously so the UI can display them immediately.
    """
    try:
        from agents.pipeline import run_pipeline
        result = await run_pipeline()
        return result
    except Exception as e:
        import traceback
        return {"success": False, "error": str(e), "trace": traceback.format_exc()[-500:]}


@app.get("/user-profile")
async def get_user_profile(user_id: str = "default"):
    """Get user's learning profile and stats."""
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            return {"user_id": user_id, "topics": [], "articles_read_count": 0, "quiz_stats": {}}

        topics = conn.execute(
            "SELECT topic, skill_level, interest_weight FROM user_topics WHERE user_id = ?",
            (user_id,),
        ).fetchall()

        articles_count = conn.execute(
            "SELECT COUNT(*) FROM articles_read WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

        quiz_stats = conn.execute(
            """SELECT COUNT(*) as total, AVG(score) as avg_score
            FROM quiz_results WHERE user_id = ?""",
            (user_id,),
        ).fetchone()

        return {
            "user_id": user_id,
            "created_at": user["created_at"],
            "topics": [{"topic": t["topic"], "skill_level": t["skill_level"], "interest_weight": t["interest_weight"]} for t in topics],
            "articles_read_count": articles_count,
            "quiz_stats": {
                "total_taken": quiz_stats["total"],
                "avg_score": round(quiz_stats["avg_score"], 2) if quiz_stats["avg_score"] else 0,
            },
        }
    finally:
        conn.close()


@app.post("/user-interests")
async def set_user_interests(req: UserInterestsRequest):
    """Set or update user topic interests."""
    conn = get_connection()
    try:
        # Ensure user exists
        user = conn.execute("SELECT user_id FROM users WHERE user_id = ?", (req.user_id,)).fetchone()
        if not user:
            conn.execute(
                "INSERT INTO users (user_id, created_at) VALUES (?, ?)",
                (req.user_id, datetime.utcnow().isoformat()),
            )

        for t in req.topics:
            conn.execute(
                """INSERT INTO user_topics (user_id, topic, skill_level, interest_weight)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, topic) DO UPDATE SET interest_weight = excluded.interest_weight""",
                (req.user_id, t["topic"], "beginner", t.get("interest_weight", 1.0)),
            )
        conn.commit()
        return {"message": "Interests updated", "topics": req.topics}
    finally:
        conn.close()



# ── Phase 2 Endpoints: Learn Today + Notes + Dashboard ────────────────────────

class LearnRequest(BaseModel):
    topic: str
    user_id: str = "default"
    sync_to_drive: bool = True


class NoteTagRequest(BaseModel):
    note_id: int
    tags: list[str]
    user_id: str = "default"


@app.post("/learn")
async def learn_topic_endpoint(req: LearnRequest, background_tasks: BackgroundTasks):
    """
    Trigger on-demand learning for a topic.
    Searches the web, synthesizes a note with Groq, saves to DB + optionally Drive.
    """
    from agents.learn_today import learn_topic
    # Run synchronously (the Streamlit layer calls this and streams the result)
    note = await learn_topic(
        topic=req.topic,
        user_id=req.user_id,
        save_to_db=True,
        sync_to_drive=req.sync_to_drive,
    )
    return note


@app.get("/notes")
async def get_notes(user_id: str = "default", limit: int = 50, search: str = ""):
    """Get all saved notes, optionally filtered by search term."""
    conn = get_connection()
    try:
        if search:
            rows = conn.execute(
                """SELECT note_id, topic, summary, key_points, sources, difficulty,
                          related_topics, tags, drive_url, created_at
                   FROM notes WHERE user_id = ?
                   AND (topic LIKE ? OR summary LIKE ? OR tags LIKE ?)
                   ORDER BY created_at DESC LIMIT ?""",
                (user_id, f"%{search}%", f"%{search}%", f"%{search}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT note_id, topic, summary, key_points, sources, difficulty,
                          related_topics, tags, drive_url, created_at
                   FROM notes WHERE user_id = ? ORDER BY created_at DESC LIMIT ?""",
                (user_id, limit),
            ).fetchall()

        return {
            "notes": [
                {
                    "note_id": r["note_id"],
                    "topic": r["topic"],
                    "summary": r["summary"][:300] + "..." if len(r["summary"]) > 300 else r["summary"],
                    "key_points": json.loads(r["key_points"] or "[]"),
                    "difficulty": r["difficulty"],
                    "tags": json.loads(r["tags"] or "[]"),
                    "drive_url": r["drive_url"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ],
            "total": len(rows),
        }
    finally:
        conn.close()


@app.get("/notes/{note_id}")
async def get_note(note_id: int, user_id: str = "default"):
    """Get a single note by ID with full content."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM notes WHERE note_id = ? AND user_id = ?",
            (note_id, user_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Note not found")
        return {
            "note_id": row["note_id"],
            "topic": row["topic"],
            "summary": row["summary"],
            "key_points": json.loads(row["key_points"] or "[]"),
            "sources": json.loads(row["sources"] or "[]"),
            "difficulty": row["difficulty"],
            "related_topics": json.loads(row["related_topics"] or "[]"),
            "tags": json.loads(row["tags"] or "[]"),
            "drive_url": row["drive_url"],
            "created_at": row["created_at"],
        }
    finally:
        conn.close()


@app.delete("/notes/{note_id}")
async def delete_note(note_id: int, user_id: str = "default"):
    """Delete a note."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM notes WHERE note_id = ? AND user_id = ?", (note_id, user_id))
        conn.commit()
        return {"message": "Note deleted", "note_id": note_id}
    finally:
        conn.close()


@app.get("/dashboard/stats")
async def get_dashboard_stats(user_id: str = "default"):
    """Get learning stats for the progress dashboard."""
    from agents.learn_today import get_learning_stats
    stats = get_learning_stats(user_id)

    conn = get_connection()
    try:
        # Notes count
        notes_count = conn.execute(
            "SELECT COUNT(*) FROM notes WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

        # SM-2 upcoming reviews
        upcoming = conn.execute(
            """SELECT q.topic, s.next_review, s.interval_days, s.easiness
               FROM sm2_state s JOIN quiz_questions q ON s.quiz_id = q.quiz_id
               WHERE s.user_id = ? ORDER BY s.next_review ASC LIMIT 10""",
            (user_id,),
        ).fetchall()

        stats["notes_count"] = notes_count
        stats["upcoming_reviews"] = [
            {"topic": r["topic"], "next_review": r["next_review"], "interval_days": r["interval_days"]}
            for r in upcoming
        ]
    finally:
        conn.close()

    return stats


# ── Email Report & Batch Quiz Endpoints ──────────────────────────────────────

class ReportRequest(BaseModel):
    email: str
    user_id: str = "default"


@app.post("/send-report")
async def send_progress_report(req: ReportRequest):
    """Send a learning progress report to the user's Gmail."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    gmail_addr = os.getenv("GMAIL_ADDRESS", "")
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD", "")
    if not gmail_addr or not gmail_pass:
        return {"success": False, "error": "Gmail credentials not configured in .env"}

    # Build stats
    from agents.learn_today import get_learning_stats
    stats = get_learning_stats(req.user_id)
    conn = get_connection()
    try:
        notes_count = conn.execute("SELECT COUNT(*) FROM notes WHERE user_id=?", (req.user_id,)).fetchone()[0]
        quiz_total  = conn.execute("SELECT COUNT(*), AVG(score) FROM quiz_results WHERE user_id=?", (req.user_id,)).fetchone()
    finally:
        conn.close()

    total_q = quiz_total[0] or 0
    avg_q   = round((quiz_total[1] or 0) * 100, 1)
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
  Generated by AgentPulse · {datetime.utcnow().strftime("%Y-%m-%d %H:%M")} UTC<br>
  Open your dashboard: <a href="http://localhost:8501">http://localhost:8501</a>
</p>
</body></html>"""

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🤖 AgentPulse: Your Learning Report — {datetime.utcnow().strftime('%b %d')}"
        msg["From"]    = gmail_addr
        msg["To"]      = req.email
        msg.attach(MIMEText(body_html, "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_addr, gmail_pass)
            server.sendmail(gmail_addr, req.email, msg.as_string())

        return {"success": True, "message": f"Report sent to {req.email}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/generate-quizzes-from-notes")
async def generate_quizzes_from_notes_endpoint(user_id: str = "default"):
    """Batch-generate quiz questions from all saved notes that don't have questions yet."""
    from agents.quiz_from_notes import generate_quizzes_for_all_notes
    count = generate_quizzes_for_all_notes(user_id)
    return {"success": True, "quizzes_generated": count,
            "message": f"Generated {count} new quiz questions from your notes"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
