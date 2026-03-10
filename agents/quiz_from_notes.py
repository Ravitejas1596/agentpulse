"""
Quiz generation from notes — called after every Learn Today session.
Uses Groq directly (no MCP needed) to generate 3 quiz questions per note.
Saves to quiz_questions table + initializes SM-2 state.
"""

import json
import os
import re
import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

import groq as groq_sdk
from db.database import get_connection, init_db


def _ask_groq(prompt: str) -> str:
    """Call Groq API directly using the native SDK — no langchain dep."""
    client = groq_sdk.Groq(api_key=os.getenv("GROQ_API_KEY"))
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
        max_tokens=2000,
    )
    return resp.choices[0].message.content.strip()



def generate_quiz_from_note(note: dict, num_questions: int = 3) -> list[dict]:
    """
    Generate multiple-choice quiz questions from a saved note.

    Args:
        note: dict with topic, summary, key_points
        num_questions: how many questions to generate (default 3)

    Returns:
        list of quiz dicts saved to the database
    """
    topic = note.get("topic", "AI")
    summary = note.get("summary", "")
    key_points = note.get("key_points", [])
    difficulty = note.get("difficulty", "intermediate")

    kp_text = "\n".join(f"- {kp}" for kp in key_points[:8])

    prompt = f"""You are a quiz master creating {num_questions} multiple-choice questions to test understanding of: **{topic}**

Study material:
---
{summary[:2000]}

Key points:
{kp_text}
---

Generate exactly {num_questions} questions. Return ONLY valid JSON array:
[
  {{
    "question": "Clear, specific question text",
    "options": {{"A": "option A", "B": "option B", "C": "option C", "D": "option D"}},
    "correct_answer": "A",
    "explanation": "Why this answer is correct (1-2 sentences)",
    "difficulty": "{difficulty}"
  }},
  ...
]

Rules:
- Questions must test real understanding, not just recall
- All 4 options should be plausible
- Explanations should be educational
- Make questions relevant to a developer learning {topic}
Return ONLY the JSON array. No markdown fences, no extra text."""

    raw = _ask_groq(prompt)
    raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()


    try:
        questions = json.loads(raw)
        if not isinstance(questions, list):
            return []
    except json.JSONDecodeError:
        print(f"  ⚠️ Failed to parse quiz JSON for topic '{topic}'")
        return []

    saved = []
    init_db()
    conn = get_connection()
    try:
        for q in questions:
            quiz_id = str(uuid.uuid4())
            conn.execute(
                """INSERT OR IGNORE INTO quiz_questions
                   (quiz_id, topic, difficulty, question, options, correct_answer, explanation, source_article, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    quiz_id,
                    topic,
                    q.get("difficulty", difficulty),
                    q.get("question", ""),
                    json.dumps(q.get("options", {})),
                    q.get("correct_answer", "A"),
                    q.get("explanation", ""),
                    f"note:{note.get('note_id', '')}",
                    datetime.utcnow().isoformat(),
                ),
            )
            saved.append({"quiz_id": quiz_id, **q})
        conn.commit()
    finally:
        conn.close()

    print(f"  🧠 Generated {len(saved)} quiz questions for '{topic}'")
    return saved


def generate_quizzes_for_all_notes(user_id: str = "default") -> int:
    """Generate quizzes for any notes that don't have quiz questions yet."""
    conn = get_connection()
    try:
        notes = conn.execute(
            "SELECT * FROM notes WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()

    total = 0
    for row in notes:
        note = dict(row)
        note["key_points"] = json.loads(note.get("key_points", "[]"))

        # Check if quizzes already exist for this topic
        conn2 = get_connection()
        existing = conn2.execute(
            "SELECT COUNT(*) FROM quiz_questions WHERE topic = ? AND source_article LIKE 'note:%'",
            (note["topic"],),
        ).fetchone()[0]
        conn2.close()

        if existing == 0:
            questions = generate_quiz_from_note(note, num_questions=3)
            total += len(questions)

    return total


if __name__ == "__main__":
    count = generate_quizzes_for_all_notes()
    print(f"✅ Generated {count} quiz questions from your notes")
