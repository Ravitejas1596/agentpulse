"""
Personalization Agent
Adjusts content depth and topic weights based on user's learning profile.
"""

import json


async def personalize_content(ranked_items: list[dict], user_profile: dict) -> list[dict]:
    """
    Personalize ranked content based on user's learning profile.

    - Boosts items in knowledge gap areas
    - Adjusts content depth based on skill level
    - De-prioritizes topics user has recently read about
    - Surfaces advanced content for topics user knows well

    Args:
        ranked_items: Scored content items from ranking agent
        user_profile: User's profile from memory

    Returns:
        Reweighted and annotated content items
    """
    topics_map = {t["topic"].lower(): t for t in user_profile.get("topics", [])}
    knowledge_gaps = {g["topic"].lower(): g for g in user_profile.get("knowledge_gaps", [])}
    recent_titles = {a["title"].lower() for a in user_profile.get("recent_articles", [])}

    for item in ranked_items:
        original_score = item.get("relevance_score", 5)
        adjustment = 0

        title_lower = item.get("title", "").lower()
        desc_lower = item.get("description", "").lower()
        combined_text = f"{title_lower} {desc_lower}"

        # 1. Boost items in knowledge gap areas
        for gap_topic, gap_info in knowledge_gaps.items():
            if gap_topic in combined_text:
                adjustment += 2
                item["personalization_reason"] = item.get("personalization_reason", [])
                item["personalization_reason"].append(f"Knowledge gap: {gap_topic}")

        # 2. Adjust based on skill level
        for topic, info in topics_map.items():
            if topic in combined_text:
                skill = info.get("skill_level", "beginner")
                interest = info.get("interest_weight", 1.0)

                # Apply interest weight
                adjustment += (interest - 1.0) * 2

                # Recommend appropriate depth
                if skill == "beginner":
                    item["recommended_depth"] = "introductory"
                    # Boost intro/tutorial content
                    if any(kw in combined_text for kw in ["intro", "tutorial", "beginner", "getting started", "what is"]):
                        adjustment += 1
                elif skill == "advanced" or skill == "expert":
                    item["recommended_depth"] = "deep-dive"
                    # Boost advanced content
                    if any(kw in combined_text for kw in ["advanced", "deep dive", "internals", "architecture", "optimization"]):
                        adjustment += 1
                    # De-boost basic content
                    if any(kw in combined_text for kw in ["intro", "beginner", "what is", "101"]):
                        adjustment -= 2
                else:
                    item["recommended_depth"] = "standard"

        # 3. De-prioritize recently read topics
        if title_lower in recent_titles:
            adjustment -= 3
            item.setdefault("personalization_reason", []).append("Recently read")

        # Apply adjustment
        item["relevance_score"] = max(1, min(10, original_score + adjustment))
        item["personalization_adjustment"] = adjustment

    # Re-sort by adjusted score
    ranked_items.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

    print(f"🎯 Personalization complete: adjusted scores for {len(ranked_items)} items")
    return ranked_items
