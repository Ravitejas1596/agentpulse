"""
MCP Server: Hacker News
Fetches high-signal AI/ML stories from Hacker News using the Algolia API.
Transport: stdio
"""

import httpx
from fastmcp import FastMCP

mcp = FastMCP("hacker-news", instructions="Find high-signal AI/ML stories from Hacker News")

HN_ALGOLIA_API = "https://hn.algolia.com/api/v1"

AI_KEYWORDS = [
    "AI", "artificial intelligence", "machine learning", "LLM", "GPT",
    "Claude", "Gemini", "LangChain", "LangGraph", "agent", "transformer",
    "neural network", "deep learning", "RAG", "fine-tuning", "MCP",
    "model context protocol", "openai", "anthropic", "google deepmind",
    "llama", "mistral", "diffusion", "embedding", "vector database",
]


def _is_ai_related(title: str) -> bool:
    """Check if a story title is AI/ML related."""
    title_lower = title.lower()
    return any(kw.lower() in title_lower for kw in AI_KEYWORDS)


@mcp.tool()
async def get_ai_stories(min_score: int = 50, limit: int = 20) -> list[dict]:
    """
    Get high-signal AI/ML stories from Hacker News.

    Args:
        min_score: Minimum story score (upvotes) to include
        limit: Maximum number of stories to return

    Returns:
        List of dicts with: title, url, score, num_comments, author, created_at, hn_url
    """
    # Search for AI-related stories
    ai_query = "AI OR LLM OR GPT OR agent OR machine learning OR LangChain"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{HN_ALGOLIA_API}/search",
            params={
                "query": ai_query,
                "tags": "story",
                "numericFilters": f"points>{min_score}",
                "hitsPerPage": limit * 2,  # Fetch extra for filtering
                "queryType": "prefixNone",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    results = []
    for hit in data.get("hits", []):
        title = hit.get("title", "")
        if not _is_ai_related(title):
            continue

        results.append({
            "title": title,
            "url": hit.get("url", ""),
            "score": hit.get("points", 0),
            "num_comments": hit.get("num_comments", 0),
            "author": hit.get("author", ""),
            "created_at": hit.get("created_at", ""),
            "hn_url": f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}",
        })

        if len(results) >= limit:
            break

    return results


@mcp.tool()
async def get_story_comments(story_id: str, limit: int = 10) -> list[dict]:
    """
    Get top comments for a Hacker News story.

    Args:
        story_id: The HN story ID
        limit: Max number of comments to return

    Returns:
        List of dicts with: author, text, created_at
    """
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{HN_ALGOLIA_API}/items/{story_id}",
        )
        resp.raise_for_status()
        data = resp.json()

    comments = []
    for child in data.get("children", [])[:limit]:
        text = child.get("text", "")
        if text:
            # Strip HTML tags for clean text
            import re
            clean_text = re.sub(r"<[^>]+>", "", text)
            comments.append({
                "author": child.get("author", ""),
                "text": clean_text[:500],
                "created_at": child.get("created_at", ""),
            })

    return comments


if __name__ == "__main__":
    mcp.run(transport="stdio")
