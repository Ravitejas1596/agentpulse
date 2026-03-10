"""
Ranking & Filter Agent
Uses Groq LLM to score and rank content items by relevance, novelty, and signal/noise.
"""

import json
import os
from langchain_groq import ChatGroq


def get_llm():
    """Get the Groq LLM instance."""
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0.1,
        max_tokens=2000,
    )


async def rank_content(items: list[dict], user_profile: dict, top_n: int = 15) -> list[dict]:
    """
    Rank and filter content items based on relevance, novelty, and user profile.

    Args:
        items: List of ContentItem dicts from discovery
        user_profile: User's learning profile from memory
        top_n: Number of top items to keep

    Returns:
        Ranked list of ContentItem dicts with scores
    """
    if not items:
        return []

    llm = get_llm()

    # Build context about user
    user_context = _build_user_context(user_profile)

    # Batch items for scoring (process in chunks to stay within token limits)
    chunk_size = 20
    all_scored = []

    for i in range(0, len(items), chunk_size):
        chunk = items[i:i + chunk_size]
        scored = await _score_chunk(llm, chunk, user_context, i)
        all_scored.extend(scored)

    # Sort by combined score
    all_scored.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

    print(f"📊 Ranking complete: {len(all_scored)} items scored, keeping top {top_n}")
    return all_scored[:top_n]


def _build_user_context(user_profile: dict) -> str:
    """Build a text description of the user's profile for LLM context."""
    topics = user_profile.get("topics", [])
    gaps = user_profile.get("knowledge_gaps", [])
    recent = user_profile.get("recent_articles", [])

    context_parts = ["User Profile:"]

    if topics:
        topic_str = ", ".join(f"{t['topic']} ({t['skill_level']})" for t in topics)
        context_parts.append(f"- Interests: {topic_str}")

    if gaps:
        gap_str = ", ".join(f"{g['topic']} (score: {g['avg_score']})" for g in gaps)
        context_parts.append(f"- Knowledge gaps (needs improvement): {gap_str}")

    if recent:
        recent_str = ", ".join(a["title"] for a in recent[:5])
        context_parts.append(f"- Recently read: {recent_str}")

    context_parts.append(f"- Articles read total: {user_profile.get('articles_read_count', 0)}")

    return "\n".join(context_parts)


async def _score_chunk(llm, items: list[dict], user_context: str, offset: int) -> list[dict]:
    """Score a chunk of items using the LLM."""
    # Prepare items summary for LLM
    items_text = ""
    for idx, item in enumerate(items):
        items_text += f"\n[{offset + idx}] ({item['source']}) {item['title']}"
        if item.get("description"):
            items_text += f"\n    {item['description'][:150]}"

    prompt = f"""You are a content curator for an AI/ML newsletter. Score each item below from 1-10 based on:
- Relevance to AI agents, LLMs, and practical ML
- Novelty (is this a new development or rehashed content?)
- Signal-to-noise ratio (substantive vs clickbait)
- User-specific interest (see profile below)

{user_context}

Items to score:
{items_text}

Return a JSON array with objects containing "index" and "score" (1-10) for each item.
Return ONLY the JSON array, no other text."""

    try:
        response = await llm.ainvoke(prompt)
        response_text = response.content.strip()

        # Clean up response
        if response_text.startswith("```"):
            response_text = response_text.split("\n", 1)[1]
            response_text = response_text.rsplit("```", 1)[0]

        scores = json.loads(response_text)
        score_map = {s["index"]: s["score"] for s in scores}

        for idx, item in enumerate(items):
            item["relevance_score"] = score_map.get(offset + idx, 5)

    except Exception as e:
        print(f"  ⚠️ LLM scoring failed: {e}, using fallback scores")
        for item in items:
            # Fallback: score by engagement metrics
            item["relevance_score"] = min(10, max(1, item.get("score", 0) // 50 + 3))

    return items
