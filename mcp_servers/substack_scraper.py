"""
MCP Server: Substack Scraper
Scrapes latest posts from AI-focused Substack newsletters via RSS feeds.
Transport: stdio
"""

import feedparser
import httpx
from bs4 import BeautifulSoup
from fastmcp import FastMCP

mcp = FastMCP("substack-scraper", instructions="Scrape and read AI newsletters from Substack")

# Popular AI Substack newsletters (RSS feed URLs)
DEFAULT_NEWSLETTERS = {
    "The Batch": "https://read.deeplearning.ai/feed",
    "Import AI": "https://importai.substack.com/feed",
    "AI Supremacy": "https://aisupremacy.substack.com/feed",
    "Ahead of AI": "https://magazine.sebastianraschka.com/feed",
    "The Neuron": "https://www.theneurondaily.com/feed",
}


def _clean_html(html_content: str, max_chars: int = 3000) -> str:
    """Strip HTML tags and return clean text."""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "lxml")
    text = soup.get_text(separator="\n", strip=True)
    return text[:max_chars] + ("..." if len(text) > max_chars else "")


@mcp.tool()
async def scrape_newsletter(newsletter_url: str, max_posts: int = 3) -> dict:
    """
    Scrape latest posts from a Substack newsletter's RSS feed.

    Args:
        newsletter_url: RSS feed URL of the newsletter
        max_posts: Number of recent posts to fetch

    Returns:
        Dict with: newsletter_name, posts (list of title, content, url, published)
    """
    feed = feedparser.parse(newsletter_url)

    if feed.bozo and not feed.entries:
        return {"error": f"Failed to parse feed: {newsletter_url}", "posts": []}

    newsletter_name = feed.feed.get("title", "Unknown Newsletter")

    posts = []
    for entry in feed.entries[:max_posts]:
        content = ""
        if hasattr(entry, "content") and entry.content:
            content = entry.content[0].get("value", "")
        elif hasattr(entry, "summary"):
            content = entry.summary

        posts.append({
            "title": entry.get("title", "Untitled"),
            "content": _clean_html(content),
            "url": entry.get("link", ""),
            "published": entry.get("published", ""),
            "author": entry.get("author", ""),
        })

    return {
        "newsletter_name": newsletter_name,
        "feed_url": newsletter_url,
        "posts": posts,
    }


@mcp.tool()
async def scrape_all_newsletters(max_posts_each: int = 2) -> list[dict]:
    """
    Scrape latest posts from all tracked AI newsletters.

    Args:
        max_posts_each: Number of recent posts per newsletter

    Returns:
        List of newsletter dicts, each with posts
    """
    results = []
    for name, url in DEFAULT_NEWSLETTERS.items():
        try:
            result = await scrape_newsletter(url, max_posts=max_posts_each)
            results.append(result)
        except Exception as e:
            results.append({
                "newsletter_name": name,
                "error": str(e),
                "posts": [],
            })

    return results


if __name__ == "__main__":
    mcp.run(transport="stdio")
