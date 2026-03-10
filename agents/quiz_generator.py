"""
Quiz Generator Agent
Generates spaced-repetition quizzes from content and manages quiz scheduling.
"""

import json
from typing import Any


async def generate_quizzes(
    content_items: list[dict],
    user_profile: dict,
    tools: list,
    tool_map: dict,
) -> dict:
    """
    Generate quiz questions from newsletter content and get due review questions.

    Args:
        content_items: Personalized content items
        user_profile: User's profile with quiz history
        tools: Available MCP tools
        tool_map: Dict mapping tool names to callables

    Returns:
        Dict with: new_quizzes (from current content), due_reviews (from SM-2 schedule)
    """
    new_quizzes = []
    due_reviews = []

    # 1. Generate new quizzes from top content
    if "generate_quiz" in tool_map:
        # Pick top 3 items with the most content
        quiz_candidates = [
            item for item in content_items[:5]
            if len(item.get("description", "")) > 100
        ][:3]

        for item in quiz_candidates:
            try:
                content = f"{item['title']}\n\n{item['description']}"
                topic = _extract_topic(item)
                difficulty = _get_difficulty(user_profile, topic)

                result = await tool_map["generate_quiz"].ainvoke({
                    "content": content,
                    "difficulty": difficulty,
                    "num_questions": 2,
                    "topic": topic,
                })

                if isinstance(result, str):
                    result = json.loads(result)

                if isinstance(result, list):
                    new_quizzes.extend(result)
                    print(f"  ✅ Generated {len(result)} quiz questions for: {item['title'][:50]}")

            except Exception as e:
                print(f"  ⚠️ Quiz generation failed for '{item['title'][:30]}': {e}")

    # 2. Get due review questions from SM-2 schedule
    if "get_due_quizzes" in tool_map:
        try:
            result = await tool_map["get_due_quizzes"].ainvoke({
                "user_id": "default",
                "limit": 5,
            })

            if isinstance(result, str):
                result = json.loads(result)

            if isinstance(result, list):
                due_reviews = result
                print(f"  📅 {len(due_reviews)} review questions due")

        except Exception as e:
            print(f"  ⚠️ Failed to fetch due quizzes: {e}")

    print(f"🧠 Quiz generation complete: {len(new_quizzes)} new, {len(due_reviews)} reviews due")

    return {
        "new_quizzes": new_quizzes,
        "due_reviews": due_reviews,
    }


def _extract_topic(item: dict) -> str:
    """Extract the main topic from a content item."""
    source = item.get("source", "")
    title = item.get("title", "").lower()

    # Check for common AI topics
    topic_keywords = {
        "LangGraph": ["langgraph", "lang graph"],
        "LangChain": ["langchain", "lang chain"],
        "AI Agents": ["agent", "agentic"],
        "LLM": ["llm", "large language model", "gpt", "claude", "gemini"],
        "RAG": ["rag", "retrieval augmented", "retrieval-augmented"],
        "Fine-tuning": ["fine-tun", "finetun", "lora", "qlora"],
        "MCP": ["model context protocol", "mcp"],
        "Transformers": ["transformer", "attention mechanism"],
        "Computer Vision": ["computer vision", "image", "diffusion", "stable diffusion"],
        "NLP": ["nlp", "natural language", "text classification"],
    }

    for topic, keywords in topic_keywords.items():
        if any(kw in title for kw in keywords):
            return topic

    return "AI/ML General"


def _get_difficulty(user_profile: dict, topic: str) -> str:
    """Determine quiz difficulty based on user's skill level for the topic."""
    topics = {t["topic"].lower(): t for t in user_profile.get("topics", [])}

    if topic.lower() in topics:
        skill = topics[topic.lower()].get("skill_level", "beginner")
        return skill

    return "intermediate"
