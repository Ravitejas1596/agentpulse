"""
MCP Server: Quiz Bank
Generates spaced-repetition quizzes from content using Groq LLM + SM-2 algorithm.
Transport: stdio
"""

import json
import os
import sys
import uuid
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import get_connection, init_db
from db.sm2 import SM2, SM2Card
from fastmcp import FastMCP

mcp = FastMCP("quiz-bank", instructions="Generate and manage spaced-repetition quizzes for AI learning")

DEFAULT_USER_ID = "default"


def _get_groq_client():
    """Lazy-load Groq client."""
    from groq import Groq
    return Groq(api_key=os.getenv("GROQ_API_KEY"))


@mcp.tool()
async def generate_quiz(content: str, difficulty: str = "intermediate", num_questions: int = 3, topic: str = "AI") -> list[dict]:
    """
    Generate multiple-choice quiz questions from content using Groq LLM.

    Args:
        content: The article/content text to generate questions from
        difficulty: 'beginner', 'intermediate', or 'advanced'
        num_questions: Number of questions to generate (1-5)
        topic: Topic category for the quiz

    Returns:
        List of quiz question dicts with: id, question, options (A-D), correct_answer, explanation, topic, difficulty
    """
    num_questions = min(max(num_questions, 1), 5)

    prompt = f"""Generate exactly {num_questions} multiple-choice quiz questions based on the following content.
Difficulty level: {difficulty}
Topic: {topic}

Content:
{content[:3000]}

Return a JSON array of objects, each with:
- "question": the question text
- "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}}
- "correct_answer": the correct letter (A, B, C, or D)
- "explanation": brief explanation of why the answer is correct

Return ONLY the JSON array, no other text."""

    client = _get_groq_client()
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": "You are a quiz generator. Return ONLY valid JSON arrays."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2000,
    )

    response_text = response.choices[0].message.content.strip()
    # Clean up markdown code fences if present
    if response_text.startswith("```"):
        response_text = response_text.split("\n", 1)[1]
        response_text = response_text.rsplit("```", 1)[0]

    questions = json.loads(response_text)

    # Add IDs, topic, and difficulty
    conn = get_connection()
    try:
        for q in questions:
            quiz_id = str(uuid.uuid4())[:8]
            q["id"] = quiz_id
            q["topic"] = topic
            q["difficulty"] = difficulty

            # Store in quiz_questions table
            conn.execute(
                """INSERT INTO quiz_questions (quiz_id, topic, difficulty, question, options, correct_answer, explanation, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    quiz_id,
                    topic,
                    difficulty,
                    q["question"],
                    json.dumps(q["options"]),
                    q["correct_answer"],
                    q.get("explanation", ""),
                    datetime.utcnow().isoformat(),
                ),
            )
        conn.commit()
    finally:
        conn.close()

    return questions


@mcp.tool()
async def get_due_quizzes(user_id: str = DEFAULT_USER_ID, limit: int = 5) -> list[dict]:
    """
    Get quiz questions due for review based on SM-2 spaced repetition schedule.

    Args:
        user_id: User identifier
        limit: Maximum questions to return

    Returns:
        List of due quiz questions with spaced repetition metadata
    """
    conn = get_connection()
    try:
        now = datetime.utcnow().isoformat()

        # Get questions that are due for review (next_review <= now)
        # or questions never attempted by this user
        due_questions = conn.execute(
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

        results = []
        for q in due_questions:
            results.append({
                "quiz_id": q["quiz_id"],
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "question": q["question"],
                "options": json.loads(q["options"]),
                "correct_answer": q["correct_answer"],
                "explanation": q["explanation"],
                "sm2": {
                    "repetitions": q["repetitions"],
                    "easiness": q["easiness"],
                    "interval_days": q["interval_days"],
                    "next_review": q["next_review"],
                },
            })

        return results
    finally:
        conn.close()


@mcp.tool()
async def record_quiz_result(user_id: str = DEFAULT_USER_ID, quiz_id: str = "", quality: int = 3) -> dict:
    """
    Record a quiz answer result and update SM-2 spaced repetition state.

    Args:
        user_id: User identifier
        quiz_id: Quiz question ID
        quality: Answer quality (0-5): 0=no recall, 3=correct with effort, 5=perfect

    Returns:
        Updated SM-2 state with next review date
    """
    conn = get_connection()
    try:
        # Get current SM-2 state
        state = conn.execute(
            "SELECT repetitions, easiness, interval_days FROM sm2_state WHERE user_id = ? AND quiz_id = ?",
            (user_id, quiz_id),
        ).fetchone()

        if state:
            card = SM2Card(
                repetitions=state["repetitions"],
                easiness=state["easiness"],
                interval=state["interval_days"],
            )
        else:
            card = SM2Card()

        # Calculate next review
        updated_card = SM2.review(card, quality)
        next_review = SM2.next_review_date(updated_card)

        # Upsert SM-2 state
        conn.execute(
            """INSERT INTO sm2_state (user_id, quiz_id, repetitions, easiness, interval_days, next_review, last_review)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, quiz_id) DO UPDATE SET
                repetitions = excluded.repetitions,
                easiness = excluded.easiness,
                interval_days = excluded.interval_days,
                next_review = excluded.next_review,
                last_review = excluded.last_review""",
            (
                user_id,
                quiz_id,
                updated_card.repetitions,
                updated_card.easiness,
                updated_card.interval,
                next_review.isoformat(),
                datetime.utcnow().isoformat(),
            ),
        )

        # Also record in quiz_results for analytics
        # Get topic from quiz_questions
        q = conn.execute("SELECT topic FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)).fetchone()
        topic = q["topic"] if q else "unknown"

        conn.execute(
            "INSERT INTO quiz_results (user_id, quiz_id, topic, score, taken_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, quiz_id, topic, quality / 5.0, datetime.utcnow().isoformat()),
        )

        conn.commit()

        return {
            "quiz_id": quiz_id,
            "quality": quality,
            "sm2_state": {
                "repetitions": updated_card.repetitions,
                "easiness": round(updated_card.easiness, 2),
                "interval_days": updated_card.interval,
                "next_review": next_review.isoformat(),
            },
        }
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    mcp.run(transport="stdio")
