"""
Web Search MCP Server
Uses DuckDuckGo (free, no API key) to search the web and fetch content.

Tools:
  - web_search(query, max_results) → list of results
  - fetch_page_summary(url, topic) → AI summary of page content
"""

import os
import sys
import json
import re
from typing import Optional

import httpx
from duckduckgo_search import DDGS
from fastmcp import FastMCP
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

mcp = FastMCP("web-search")

# ── Helpers ──────────────────────────────────────────────────────────────────

def _clean_text(html_or_text: str, max_chars: int = 6000) -> str:
    """Strip HTML tags and truncate."""
    text = re.sub(r"<[^>]+>", " ", html_or_text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars]


def _get_llm():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set")
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        api_key=api_key,
        temperature=0.3,
        max_tokens=1500,
    )


# ── MCP Tools ────────────────────────────────────────────────────────────────

@mcp.tool()
def web_search(query: str, max_results: int = 8) -> str:
    """
    Search the web using DuckDuckGo (free, no API key needed).

    Args:
        query: Search query
        max_results: Number of results to return (default 8)

    Returns:
        JSON list of {title, url, snippet}
    """
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", "")[:400],
                })
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"error": str(e), "results": []})


@mcp.tool()
def fetch_page_summary(url: str, topic: str = "") -> str:
    """
    Fetch a webpage and return an AI-generated summary.

    Args:
        url: URL to fetch
        topic: Topic context for better summarization

    Returns:
        JSON with {url, title, summary, key_points}
    """
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; AgentPulse/1.0)"}
        with httpx.Client(timeout=10, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            content = _clean_text(resp.text, max_chars=5000)

        if len(content) < 200:
            return json.dumps({"url": url, "error": "Content too short or blocked"})

        llm = _get_llm()
        prompt = f"""You are summarizing a web page about: {topic or 'AI/technology'}.

Page content (truncated):
{content}

Return a JSON object with:
- "summary": 2-3 paragraph summary (markdown)
- "key_points": list of 4-6 bullet point takeaways (strings, start each with a verb)
- "difficulty": one of "beginner", "intermediate", "advanced"

Return ONLY valid JSON, no markdown fences."""

        response = llm.invoke([HumanMessage(content=prompt)])
        raw = response.content.strip()
        # Strip markdown fences if model adds them
        raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()
        parsed = json.loads(raw)
        parsed["url"] = url
        return json.dumps(parsed)

    except json.JSONDecodeError:
        return json.dumps({"url": url, "summary": content[:500], "key_points": [], "difficulty": "intermediate"})
    except Exception as e:
        return json.dumps({"url": url, "error": str(e)})


@mcp.tool()
def news_search(topic: str, max_results: int = 6) -> str:
    """
    Search latest news about a topic using DuckDuckGo News.

    Args:
        topic: Topic to search news for
        max_results: Number of news items

    Returns:
        JSON list of {title, url, snippet, date, source}
    """
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.news(topic, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("body", "")[:400],
                    "date": r.get("date", ""),
                    "source": r.get("source", ""),
                })
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"error": str(e), "results": []})


if __name__ == "__main__":
    mcp.run(transport="stdio")
