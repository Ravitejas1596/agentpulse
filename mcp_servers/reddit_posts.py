"""
MCP Server: Reddit Posts
Fetches top posts from AI subreddits using Reddit's JSON API.
Transport: stdio
"""

import os

import httpx
from fastmcp import FastMCP

mcp = FastMCP("reddit-posts", instructions="Fetch top AI/ML posts from Reddit subreddits")

REDDIT_API = "https://oauth.reddit.com"
REDDIT_AUTH_URL = "https://www.reddit.com/api/v1/access_token"
REDDIT_PUBLIC_API = "https://www.reddit.com"

AI_SUBREDDITS = [
    "MachineLearning",
    "LocalLLaMA",
    "LangChain",
    "artificial",
    "ChatGPT",
    "ClaudeAI",
]


async def _get_auth_headers() -> tuple[dict, bool]:
    """
    Get Reddit API headers. Uses OAuth if credentials available, falls back to public JSON API.
    Returns (headers, is_authenticated).
    """
    client_id = os.getenv("REDDIT_CLIENT_ID")
    client_secret = os.getenv("REDDIT_CLIENT_SECRET")

    if client_id and client_secret:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                REDDIT_AUTH_URL,
                auth=(client_id, client_secret),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": "AgentPulse/1.0"},
            )
            if resp.status_code == 200:
                token = resp.json().get("access_token")
                return {
                    "Authorization": f"Bearer {token}",
                    "User-Agent": "AgentPulse/1.0",
                }, True

    # Fallback to public API (no auth needed, lower rate limits)
    return {"User-Agent": "AgentPulse/1.0"}, False


@mcp.tool()
async def get_subreddit_posts(subreddit: str = "MachineLearning", limit: int = 20, timeframe: str = "week") -> list[dict]:
    """
    Fetch top posts from an AI subreddit.

    Args:
        subreddit: Subreddit name (without r/)
        limit: Max posts to return
        timeframe: Time filter - 'day', 'week', 'month'

    Returns:
        List of dicts with: title, url, score, num_comments, author, created_utc, selftext
    """
    headers, is_auth = await _get_auth_headers()

    base_url = REDDIT_API if is_auth else REDDIT_PUBLIC_API

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{base_url}/r/{subreddit}/top.json",
            headers=headers,
            params={"limit": limit, "t": timeframe},
        )
        resp.raise_for_status()
        data = resp.json()

    results = []
    for post_data in data.get("data", {}).get("children", []):
        post = post_data.get("data", {})
        selftext = post.get("selftext", "")

        results.append({
            "title": post.get("title", ""),
            "url": post.get("url", ""),
            "score": post.get("score", 0),
            "num_comments": post.get("num_comments", 0),
            "author": post.get("author", ""),
            "created_utc": post.get("created_utc", 0),
            "selftext": selftext[:500] + ("..." if len(selftext) > 500 else ""),
            "permalink": f"https://reddit.com{post.get('permalink', '')}",
            "subreddit": subreddit,
        })

    return results


@mcp.tool()
async def get_all_ai_subreddits(limit_each: int = 10, timeframe: str = "week") -> list[dict]:
    """
    Fetch top posts from all tracked AI subreddits.

    Args:
        limit_each: Max posts per subreddit
        timeframe: Time filter - 'day', 'week', 'month'

    Returns:
        Combined list of posts from all AI subreddits
    """
    all_posts = []
    for sub in AI_SUBREDDITS:
        try:
            posts = await get_subreddit_posts(sub, limit=limit_each, timeframe=timeframe)
            all_posts.extend(posts)
        except Exception as e:
            all_posts.append({
                "subreddit": sub,
                "error": str(e),
            })

    # Sort by score descending
    all_posts.sort(key=lambda x: x.get("score", 0), reverse=True)
    return all_posts


if __name__ == "__main__":
    mcp.run(transport="stdio")
