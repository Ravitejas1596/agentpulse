"""
AgentPulse — Standalone Newsletter Pipeline (v2)

Bypasses broken langgraph/MCP dependency chain.
Uses DuckDuckGo + Groq directly:
  1. Fetch AI news from DuckDuckGo (4 topic searches)
  2. Groq synthesizes a full, rich newsletter
  3. Generate 3 quiz questions from the newsletter
  4. Save issue + quizzes to SQLite
  5. Email newsletter to all active subscribers (Gmail SMTP)

No LangGraph, no MCP servers needed.
"""

import asyncio
import json
import os
import re
import smtplib
import sys
import uuid
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

import groq as groq_sdk
from duckduckgo_search import DDGS
from db.database import get_connection, init_db


# ── Groq helper ───────────────────────────────────────────────────────────────

def ask_groq(prompt: str, max_tokens: int = 2500) -> str:
    client = groq_sdk.Groq(api_key=os.getenv("GROQ_API_KEY"))
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()


# ── Step 1: Discover real content ─────────────────────────────────────────────

def discover_ai_news() -> list[dict]:
    """Fetch fresh AI/ML news from DuckDuckGo — multiple topic searches."""
    topics = [
        "AI agents LangChain LangGraph 2025",
        "large language model LLM news March 2025",
        "Anthropic Claude OpenAI GPT news",
        "agentic AI MCP tools developers 2025",
        "GitHub trending AI repositories 2025",
        "RAG vector databases AI news",
    ]

    all_items = []
    seen_urls = set()

    print("  📰 Fetching AI news from DuckDuckGo...")
    with DDGS() as ddgs:
        for topic in topics:
            try:
                for r in ddgs.news(topic, max_results=5):
                    url = r.get("url", "")
                    if url and url not in seen_urls:
                        all_items.append({
                            "title":   r.get("title", ""),
                            "snippet": r.get("body", "")[:500],
                            "url":     url,
                            "source":  r.get("source", ""),
                            "date":    r.get("date", ""),
                            "topic":   topic,
                        })
                        seen_urls.add(url)
            except Exception as e:
                print(f"    ⚠️ {topic}: {e}")

    # Also search latest repos
    try:
        with DDGS() as ddgs:
            for r in ddgs.text("top AI GitHub repositories tools 2025 new release", max_results=5):
                url = r.get("href", "")
                if url and url not in seen_urls:
                    all_items.append({
                        "title":   r.get("title", ""),
                        "snippet": r.get("body", "")[:400],
                        "url":     url,
                        "source":  "web",
                        "date":    "",
                        "topic":   "GitHub AI repos",
                    })
                    seen_urls.add(url)
    except Exception:
        pass

    print(f"  ✅ Discovered {len(all_items)} fresh items")
    return all_items


# ── Step 2: Compose newsletter with Groq ─────────────────────────────────────

def compose_newsletter(items: list[dict]) -> dict:
    """Ask Groq to synthesize a rich newsletter from the discovered items."""
    if not items:
        return {}

    # Build content for the prompt
    content_block = "\n\n".join([
        f"SOURCE: {it['source']} | DATE: {it['date']}\nTITLE: {it['title']}\nURL: {it['url']}\nSNIPPET: {it['snippet']}"
        for it in items[:25]
    ])

    today = datetime.utcnow().strftime("%B %d, %Y")
    prompt = f"""You are an expert AI newsletter editor for **AgentPulse** — a weekly newsletter for developers learning about AI agents, LLMs, and the future of agentic systems.

Today is {today}. Here are fresh articles and news you've discovered this week:

---
{content_block}
---

Write a complete, high-quality newsletter with these EXACT sections. Use markdown. Be specific — cite actual article titles and facts from the sources above. DO NOT use placeholder text or say 'no content found'.

Return ONLY a valid JSON object:
{{
  "title": "AgentPulse — {today}",
  "signal": "## 🔥 This Week's Signal\\n\\n[2-3 paragraph editorial about the most important trend from the articles. Be opinionated. Use specific examples from the sources.]",
  "repos": "## 📦 Repos & Tools Worth Watching\\n\\n[Mention 3-4 specific tools/repos from the sources with a 1-sentence description each. Include links as markdown.]",
  "paper": "## 📄 Deep Dive\\n\\n[Pick the most educational/technical article from the sources. Summarize it as if explaining to a developer: what it is, why it matters, what to do with this information.]",
  "learn_next": "## 🗺️ What To Learn This Week\\n\\n[Based on the news, suggest 3 specific topics a developer should study. Format as a numbered list with a 1-sentence reason for each.]",
  "summary": "One-paragraph executive summary of the week in AI (2-3 sentences max)"
}}

Make it feel like it was written by someone deeply plugged into the AI ecosystem. Real insights, not generic platitudes. Return ONLY valid JSON."""

    print("  🤖 Composing newsletter with Groq...")
    raw = ask_groq(prompt, max_tokens=3000)
    raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Try to extract JSON from response
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except Exception:
                pass
        print(f"  ⚠️ Could not parse newsletter JSON, using fallback")
        return {
            "title": f"AgentPulse — {today}",
            "signal": raw[:1500],
            "repos": "",
            "paper": "",
            "learn_next": "",
            "summary": "Weekly AI digest",
        }


# ── Step 3: Generate quiz questions from newsletter ───────────────────────────

def generate_quiz_questions(newsletter: dict) -> list[dict]:
    """Generate 3 MCQ quiz questions from the newsletter content."""
    combined = "\n\n".join([
        newsletter.get("signal", ""),
        newsletter.get("repos", ""),
        newsletter.get("paper", ""),
    ])[:3000]

    if len(combined) < 100:
        return []

    prompt = f"""Generate 3 multiple-choice quiz questions to test a developer's understanding of this AI newsletter:

{combined}

Return ONLY a JSON array:
[
  {{
    "question": "Specific question about a concept from the newsletter",
    "options": {{"A": "option", "B": "option", "C": "option", "D": "option"}},
    "correct_answer": "B",
    "explanation": "Brief explanation of why this answer is correct",
    "difficulty": "intermediate",
    "topic": "specific topic from newsletter"
  }}
]
Return ONLY valid JSON array, no markdown."""

    try:
        raw = ask_groq(prompt, max_tokens=1500)
        raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()
        return json.loads(raw)
    except Exception:
        return []


# ── Step 4: Save to DB ─────────────────────────────────────────────────────────

def save_newsletter_to_db(content: dict, quiz_questions: list[dict]) -> int:
    """Save newsletter issue + quiz questions to SQLite."""
    now = datetime.utcnow().isoformat()
    init_db()
    conn = get_connection()
    try:
        # Ensure default user exists
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id, created_at) VALUES (?, ?)",
            ("default", now),
        )

        # Build full markdown
        md_parts = [f"# {content.get('title', 'AgentPulse')}"]
        for key in ["signal", "repos", "paper", "learn_next"]:
            if content.get(key):
                md_parts.append(content[key])
        full_md = "\n\n---\n\n".join(md_parts)

        cursor = conn.execute(
            """INSERT INTO newsletter_issues
               (user_id, title, content_html, content_markdown, sections, created_at, sent_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                "default",
                content.get("title", "AgentPulse Newsletter"),
                full_md,  # use md as html fallback
                full_md,
                json.dumps({
                    "signal":     content.get("signal", ""),
                    "repos":      content.get("repos", ""),
                    "paper":      content.get("paper", ""),
                    "learn_next": content.get("learn_next", ""),
                    "summary":    content.get("summary", ""),
                }),
                now,
                now,
            ),
        )
        issue_id = cursor.lastrowid

        # Save quiz questions
        for q in quiz_questions:
            quiz_id = str(uuid.uuid4())
            conn.execute(
                """INSERT OR IGNORE INTO quiz_questions
                   (quiz_id, topic, difficulty, question, options, correct_answer, explanation, source_article, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    quiz_id,
                    q.get("topic", "AI Newsletter"),
                    q.get("difficulty", "intermediate"),
                    q.get("question", ""),
                    json.dumps(q.get("options", {})),
                    q.get("correct_answer", "A"),
                    q.get("explanation", ""),
                    f"newsletter:{issue_id}",
                    now,
                ),
            )

        conn.commit()
        print(f"  💾 Saved issue #{issue_id} + {len(quiz_questions)} quiz questions")
        return issue_id
    finally:
        conn.close()


# ── Step 5: Email delivery ─────────────────────────────────────────────────────

def send_newsletter_email(content: dict, issue_id: int) -> int:
    """Send newsletter to all active subscribers. Returns number of emails sent."""
    gmail_addr = os.getenv("GMAIL_ADDRESS", "")
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD", "")

    if not gmail_addr or not gmail_pass:
        print("  ⚠️ Gmail not configured — skipping email delivery")
        return 0

    conn = get_connection()
    try:
        subs = conn.execute(
            "SELECT email FROM subscribers WHERE active = 1"
        ).fetchall()
        emails = [r["email"] for r in subs]
    finally:
        conn.close()

    if not emails:
        print("  ℹ️ No subscribers yet — skipping email")
        return 0

    # Build HTML email
    title = content.get("title", "AgentPulse Newsletter")

    def md_section(key, emoji, heading):
        val = content.get(key, "")
        if not val:
            return ""
        # Convert simple markdown to html
        val_html = val.replace("\n\n", "</p><p>").replace("\n", "<br>")
        val_html = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', val_html)
        val_html = re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2">\1</a>', val_html)
        return f"""
        <div style="margin:24px 0; padding:20px; border-left:4px solid #6366f1; background:#f8f7ff; border-radius:0 12px 12px 0;">
          <h2 style="color:#6366f1; margin:0 0 12px 0;">{heading}</h2>
          <p style="color:#374151; line-height:1.7;">{val_html}</p>
        </div>"""

    html_body = f"""
<!DOCTYPE html>
<html>
<body style="font-family:Inter,Arial,sans-serif; max-width:640px; margin:0 auto; padding:20px; background:#f9fafb;">
  <div style="background:white; border-radius:16px; padding:32px; box-shadow:0 4px 20px rgba(0,0,0,0.08);">
    <div style="text-align:center; margin-bottom:24px;">
      <h1 style="color:#6366f1; font-size:1.8rem; margin:0;">🤖 AgentPulse</h1>
      <p style="color:#6b7280; margin:4px 0 0 0; font-size:0.9rem;">{title}</p>
    </div>
    {md_section("signal", "🔥", "🔥 This Week's Signal")}
    {md_section("repos", "📦", "📦 Repos & Tools")}
    {md_section("paper", "📄", "📄 Deep Dive")}
    {md_section("learn_next", "🗺️", "🗺️ What To Learn This Week")}
    <div style="margin-top:32px; padding-top:16px; border-top:1px solid #e5e7eb; text-align:center; color:#9ca3af; font-size:0.8rem;">
      <p>AgentPulse · Your AI Learning Brain · Issue #{issue_id}<br>
      <a href="http://localhost:8501" style="color:#6366f1;">Open Dashboard</a></p>
    </div>
  </div>
</body>
</html>"""

    sent = 0
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_addr, gmail_pass)
            for email in emails:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = title
                msg["From"]    = gmail_addr
                msg["To"]      = email
                msg.attach(MIMEText(html_body, "html"))
                server.sendmail(gmail_addr, email, msg.as_string())
                sent += 1
        print(f"  📧 Sent newsletter to {sent} subscriber(s)")
    except Exception as e:
        print(f"  ⚠️ Email delivery failed: {e}")

    return sent


# ── Main entry point ──────────────────────────────────────────────────────────

async def run_pipeline() -> dict:
    """
    Full newsletter pipeline:
    1. Discover AI news (DuckDuckGo)
    2. Compose newsletter (Groq)
    3. Generate quiz questions
    4. Save to DB
    5. Email subscribers
    """
    print("\n" + "=" * 60)
    print("🚀 AgentPulse Newsletter Pipeline Starting")
    print("=" * 60)

    # 1. Discover
    items = discover_ai_news()

    if not items:
        return {"error": "No content discovered"}

    # 2. Compose
    newsletter = compose_newsletter(items)
    if not newsletter:
        return {"error": "Newsletter composition failed"}

    # 3. Quiz questions
    print("  🧠 Generating quiz questions...")
    quiz_qs = generate_quiz_questions(newsletter)
    print(f"  ✅ Generated {len(quiz_qs)} quiz questions")

    # 4. Save
    issue_id = save_newsletter_to_db(newsletter, quiz_qs)

    # 5. Email
    emails_sent = send_newsletter_email(newsletter, issue_id)

    result = {
        "success": True,
        "issue_id": issue_id,
        "title": newsletter.get("title", ""),
        "items_discovered": len(items),
        "quiz_questions": len(quiz_qs),
        "emails_sent": emails_sent,
    }

    print("\n" + "=" * 60)
    print(f"✅ Pipeline complete! Issue #{issue_id} — {len(items)} items, "
          f"{len(quiz_qs)} quizzes, {emails_sent} emails sent")
    print("=" * 60)
    return result


if __name__ == "__main__":
    result = asyncio.run(run_pipeline())
    print(json.dumps(result, indent=2))
