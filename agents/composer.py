"""
Newsletter Composer Agent
Produces the final newsletter in HTML and Markdown with all 5 sections.
"""

import json
import os
from datetime import datetime

from langchain_groq import ChatGroq


def get_llm():
    """Get the Groq LLM instance."""
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0.4,
        max_tokens=4000,
    )


async def compose_newsletter(
    ranked_items: list[dict],
    user_profile: dict,
    quizzes: dict,
) -> dict:
    """
    Compose the full newsletter with all 5 sections.

    Sections:
    1. 🔥 This Week's Signal — top 3 developments
    2. 📦 Repos Worth Watching — 2-3 GitHub repos
    3. 📄 Paper of the Week — 1 arXiv paper explained
    4. 🧠 Your Learning Queue — quiz questions
    5. 🗺️ What To Learn Next — personalized recommendations

    Args:
        ranked_items: Personalized, ranked content items
        user_profile: User's learning profile
        quizzes: Dict with new_quizzes and due_reviews

    Returns:
        Dict with: title, markdown, html, sections, created_at
    """
    llm = get_llm()

    # Prepare content for each section
    signal_items = [i for i in ranked_items if i.get("relevance_score", 0) >= 7][:3]
    repo_items = [i for i in ranked_items if i.get("source") == "github"][:3]
    paper_items = [i for i in ranked_items if i.get("source") == "arxiv"][:1]
    quiz_items = quizzes.get("new_quizzes", [])[:3] + quizzes.get("due_reviews", [])[:2]
    knowledge_gaps = user_profile.get("knowledge_gaps", [])

    # Use LLM to compose the newsletter narrative
    sections = {}

    # Section 1: This Week's Signal
    sections["signal"] = await _compose_signal(llm, signal_items)

    # Section 2: Repos Worth Watching
    sections["repos"] = await _compose_repos(llm, repo_items)

    # Section 3: Paper of the Week
    sections["paper"] = await _compose_paper(llm, paper_items)

    # Section 4: Learning Queue (quiz questions)
    sections["quiz"] = _compose_quiz(quiz_items)

    # Section 5: What To Learn Next
    sections["learn_next"] = _compose_learn_next(knowledge_gaps, user_profile)

    # Build full newsletter
    issue_date = datetime.utcnow().strftime("%B %d, %Y")
    title = f"AgentPulse — {issue_date}"

    markdown = _build_markdown(title, sections)
    html = _build_html(title, sections)

    print(f"📰 Newsletter composed: {title}")

    return {
        "title": title,
        "markdown": markdown,
        "html": html,
        "sections": sections,
        "created_at": datetime.utcnow().isoformat(),
        "item_count": len(ranked_items),
    }


async def _compose_signal(llm, items: list[dict]) -> str:
    """Compose the 'This Week's Signal' section."""
    if not items:
        return "No major signals detected this week. The AI world takes a breather. 😌"

    items_text = "\n".join(
        f"- {item['title']} (source: {item['source']}, score: {item.get('relevance_score', 'N/A')})\n  {item.get('description', '')[:200]}"
        for item in items
    )

    prompt = f"""Write a brief, engaging summary of the top AI developments this week.
For each item, explain in plain English: what it is, and why it matters.
Keep it concise — 2-3 sentences per item.

Items:
{items_text}

Write in a friendly, knowledgeable tone. No hype, just signal."""

    try:
        response = await llm.ainvoke(prompt)
        return response.content.strip()
    except Exception as e:
        # Fallback to simple list
        lines = [f"**{item['title']}** ({item['source']})" for item in items]
        return "\n\n".join(lines)


async def _compose_repos(llm, items: list[dict]) -> str:
    """Compose the 'Repos Worth Watching' section."""
    if not items:
        return "No standout repos this week."

    items_text = "\n".join(
        f"- [{item['title']}]({item.get('url', '')}) ⭐ {item.get('score', '?')} stars\n  {item.get('description', '')[:200]}\n  Topics: {', '.join(item.get('metadata', {}).get('topics', []))}"
        for item in items
    )

    prompt = f"""Write a brief architecture summary for each GitHub repo below.
Focus on: what it does, why a developer should care, and what's unique about it.
Keep it to 2-3 sentences per repo.

Repos:
{items_text}"""

    try:
        response = await llm.ainvoke(prompt)
        return response.content.strip()
    except Exception:
        return items_text


async def _compose_paper(llm, items: list[dict]) -> str:
    """Compose the 'Paper of the Week' section."""
    if not items:
        return "No papers caught our attention this week."

    paper = items[0]
    prompt = f"""Explain this research paper like you're telling a smart friend about it over coffee.
Cover: the key idea, why it matters, and any limitations.

Title: {paper['title']}
Abstract: {paper.get('description', '')}
Authors: {', '.join(paper.get('metadata', {}).get('authors', [])[:3])}

Keep it to a paragraph. No jargon without explanation."""

    try:
        response = await llm.ainvoke(prompt)
        text = response.content.strip()
        pdf_url = paper.get("url", "")
        if pdf_url:
            text += f"\n\n📎 [Read the full paper]({pdf_url})"
        return text
    except Exception:
        return f"**{paper['title']}**\n\n{paper.get('description', '')}"


def _compose_quiz(quiz_items: list[dict]) -> str:
    """Format quiz questions for the newsletter."""
    if not quiz_items:
        return "No quiz questions today. Keep reading and we'll test you soon! 📚"

    lines = []
    for i, q in enumerate(quiz_items, 1):
        question = q.get("question", "")
        options = q.get("options", {})

        lines.append(f"**Q{i}:** {question}")
        for letter in ["A", "B", "C", "D"]:
            if letter in options:
                lines.append(f"  {letter}. {options[letter]}")
        lines.append("")  # blank line between questions

    lines.append("*Answers available in the web UI — take the full quiz for spaced repetition tracking!*")
    return "\n".join(lines)


def _compose_learn_next(knowledge_gaps: list[dict], user_profile: dict) -> str:
    """Generate personalized learning recommendations."""
    lines = []

    if knowledge_gaps:
        lines.append("Based on your quiz performance, focus on:")
        for gap in knowledge_gaps[:3]:
            score_pct = int(gap.get("avg_score", 0) * 100)
            lines.append(f"- **{gap['topic']}** — your score: {score_pct}% (needs practice)")
    else:
        topics = user_profile.get("topics", [])
        beginner_topics = [t for t in topics if t.get("skill_level") == "beginner"]
        if beginner_topics:
            lines.append("Topics to explore deeper:")
            for t in beginner_topics[:3]:
                lines.append(f"- **{t['topic']}** — you're just getting started, keep reading!")
        else:
            lines.append("You're on track! Keep reading and taking quizzes to level up. 🚀")

    articles_count = user_profile.get("articles_read_count", 0)
    quiz_stats = user_profile.get("quiz_stats", {})
    total_quizzes = quiz_stats.get("total_taken", 0)

    lines.append(f"\n📊 **Your stats:** {articles_count} articles read | {total_quizzes} quizzes taken")

    return "\n".join(lines)


def _build_markdown(title: str, sections: dict) -> str:
    """Build the full newsletter as Markdown."""
    md = f"# {title}\n\n"
    md += "---\n\n"
    md += f"## 🔥 This Week's Signal\n\n{sections.get('signal', '')}\n\n"
    md += "---\n\n"
    md += f"## 📦 Repos Worth Watching\n\n{sections.get('repos', '')}\n\n"
    md += "---\n\n"
    md += f"## 📄 Paper of the Week\n\n{sections.get('paper', '')}\n\n"
    md += "---\n\n"
    md += f"## 🧠 Your Learning Queue\n\n{sections.get('quiz', '')}\n\n"
    md += "---\n\n"
    md += f"## 🗺️ What To Learn Next\n\n{sections.get('learn_next', '')}\n\n"
    md += "---\n\n"
    md += "*Generated by AgentPulse — your personalized AI learning companion*\n"
    return md


def _build_html(title: str, sections: dict) -> str:
    """Build the newsletter as HTML email."""
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 680px; margin: 0 auto; padding: 20px; background: #0d1117; color: #e6edf3; }}
        h1 {{ color: #58a6ff; border-bottom: 2px solid #30363d; padding-bottom: 12px; }}
        h2 {{ color: #79c0ff; margin-top: 32px; }}
        a {{ color: #58a6ff; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        .section {{ background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 20px; margin: 16px 0; }}
        .quiz-q {{ background: #1c2333; padding: 16px; border-radius: 8px; margin: 12px 0; border-left: 4px solid #f0883e; }}
        .stats {{ background: #1c2333; padding: 12px 16px; border-radius: 8px; font-size: 0.9em; color: #8b949e; }}
        .footer {{ text-align: center; color: #484f58; font-size: 0.85em; margin-top: 40px; padding-top: 20px; border-top: 1px solid #30363d; }}
    </style>
</head>
<body>
    <h1>🤖 {title}</h1>

    <div class="section">
        <h2>🔥 This Week's Signal</h2>
        <p>{_md_to_html_simple(sections.get('signal', ''))}</p>
    </div>

    <div class="section">
        <h2>📦 Repos Worth Watching</h2>
        <p>{_md_to_html_simple(sections.get('repos', ''))}</p>
    </div>

    <div class="section">
        <h2>📄 Paper of the Week</h2>
        <p>{_md_to_html_simple(sections.get('paper', ''))}</p>
    </div>

    <div class="section">
        <h2>🧠 Your Learning Queue</h2>
        <div class="quiz-q">{_md_to_html_simple(sections.get('quiz', ''))}</div>
    </div>

    <div class="section">
        <h2>🗺️ What To Learn Next</h2>
        <p>{_md_to_html_simple(sections.get('learn_next', ''))}</p>
    </div>

    <div class="footer">
        <p>Generated by AgentPulse — your personalized AI learning companion</p>
    </div>
</body>
</html>"""
    return html


def _md_to_html_simple(text: str) -> str:
    """Simple markdown-to-HTML for email. Converts bold, links, and newlines."""
    import re
    text = text.replace("\n\n", "</p><p>")
    text = text.replace("\n", "<br>")
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
    return text
