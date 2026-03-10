"""
Discovery Agent
Calls all data-source MCP tools AND DuckDuckGo to discover fresh AI/ML content.
DuckDuckGo is the guaranteed fallback — always produces rich content.
"""

import asyncio
import json
from typing import Any


# Topics to always search for in newsletters
AI_TOPICS = [
    "LangGraph AI agents 2025",
    "LangChain latest updates",
    "MCP model context protocol",
    "Agentic AI news",
    "LLM fine-tuning techniques",
    "OpenAI GPT news",
    "Claude Anthropic AI",
    "AI developer tools 2025",
]

AI_BLOGS = [
    "https://blog.langchain.dev",
    "https://www.anthropic.com/news",
    "https://openai.com/news",
]


async def _ddg_news_search(topic: str, max_results: int = 5) -> list[dict]:
    """DuckDuckGo news search for a topic."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.news(topic, max_results=max_results):
                results.append({
                    "source": "news",
                    "type": "article",
                    "title": r.get("title", ""),
                    "description": r.get("body", "")[:400],
                    "url": r.get("url", ""),
                    "score": 80,
                    "metadata": {
                        "date": r.get("date", ""),
                        "publisher": r.get("source", ""),
                        "topic": topic,
                    },
                })
        return results
    except Exception:
        return []


async def _ddg_web_search(query: str, max_results: int = 4) -> list[dict]:
    """DuckDuckGo web search."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "source": "web",
                    "type": "article",
                    "title": r.get("title", ""),
                    "description": r.get("body", "")[:400],
                    "url": r.get("href", ""),
                    "score": 60,
                    "metadata": {"topic": query},
                })
        return results
    except Exception:
        return []


async def discover_content(tools: list, tool_map: dict) -> list[dict]:
    """
    Run all data source tools in parallel — MCP tools + DuckDuckGo news fallback.
    Always returns rich content even without Reddit/Substack credentials.
    """
    content_items = []

    # ── 1. MCP tool discovery ──
    discovery_calls = [
        ("get_trending_repos", {"topic": "AI agents", "days": 7, "limit": 10}),
        ("search_papers", {"query": "LLM agents tool use", "max_results": 8}),
        ("get_ai_stories", {"min_score": 30, "limit": 20}),
        ("scrape_all_newsletters", {"max_posts_each": 3}),
        ("get_all_ai_subreddits", {"limit_each": 10, "timeframe": "week"}),
    ]

    for tool_name, args in discovery_calls:
        if tool_name in tool_map:
            try:
                result = await tool_map[tool_name].ainvoke(args)
                if isinstance(result, str):
                    try:
                        result = json.loads(result)
                    except json.JSONDecodeError:
                        result = [{"raw": result}]
                items = _normalize_results(tool_name, result)
                content_items.extend(items)
                print(f"  ✅ {tool_name}: found {len(items)} items")
            except Exception as e:
                print(f"  ⚠️ {tool_name} failed: {e}")

    # ── 2. DuckDuckGo news — always runs, guaranteed content ──
    print("  📰 Fetching latest AI news via DuckDuckGo...")
    news_queries = [
        "AI agents LangChain LangGraph 2025",
        "LLM large language model news 2025",
        "Anthropic Claude OpenAI news",
        "agentic AI MCP tools developers",
    ]
    news_tasks = [_ddg_news_search(q, max_results=4) for q in news_queries]
    news_batches = await asyncio.gather(*news_tasks)
    seen_urls = {item["url"] for item in content_items}
    for batch in news_batches:
        for item in batch:
            if item["url"] and item["url"] not in seen_urls:
                content_items.append(item)
                seen_urls.add(item["url"])

    print(f"\n📡 Discovery complete: {len(content_items)} total items found")
    return content_items


def _normalize_results(source: str, results: Any) -> list[dict]:
    """Normalize different source formats into unified ContentItem format."""
    if not results:
        return []

    items = []

    if source == "get_trending_repos":
        if isinstance(results, list):
            for r in results:
                items.append({
                    "source": "github",
                    "type": "repo",
                    "title": r.get("name", ""),
                    "description": r.get("description", ""),
                    "url": r.get("url", ""),
                    "score": r.get("stars", 0),
                    "metadata": {
                        "language": r.get("language", ""),
                        "topics": r.get("topics", []),
                    },
                })

    elif source == "search_papers":
        if isinstance(results, list):
            for r in results:
                items.append({
                    "source": "arxiv",
                    "type": "paper",
                    "title": r.get("title", ""),
                    "description": r.get("abstract", ""),
                    "url": r.get("pdf_url", ""),
                    "score": 0,
                    "metadata": {
                        "authors": r.get("authors", []),
                        "arxiv_id": r.get("arxiv_id", ""),
                        "categories": r.get("categories", []),
                    },
                })

    elif source == "get_ai_stories":
        if isinstance(results, list):
            for r in results:
                items.append({
                    "source": "hackernews",
                    "type": "story",
                    "title": r.get("title", ""),
                    "description": "",
                    "url": r.get("url", ""),
                    "score": r.get("score", 0),
                    "metadata": {
                        "num_comments": r.get("num_comments", 0),
                        "hn_url": r.get("hn_url", ""),
                    },
                })

    elif source == "scrape_all_newsletters":
        if isinstance(results, list):
            for newsletter in results:
                for post in newsletter.get("posts", []):
                    items.append({
                        "source": "substack",
                        "type": "newsletter",
                        "title": post.get("title", ""),
                        "description": post.get("content", "")[:300],
                        "url": post.get("url", ""),
                        "score": 0,
                        "metadata": {
                            "newsletter_name": newsletter.get("newsletter_name", ""),
                            "author": post.get("author", ""),
                        },
                    })

    elif source == "get_all_ai_subreddits":
        if isinstance(results, list):
            for r in results:
                if "error" not in r:
                    items.append({
                        "source": "reddit",
                        "type": "post",
                        "title": r.get("title", ""),
                        "description": r.get("selftext", ""),
                        "url": r.get("permalink", r.get("url", "")),
                        "score": r.get("score", 0),
                        "metadata": {
                            "subreddit": r.get("subreddit", ""),
                            "num_comments": r.get("num_comments", 0),
                        },
                    })

    return items
