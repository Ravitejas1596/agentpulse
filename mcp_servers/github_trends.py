"""
MCP Server: GitHub Trends
Fetches trending GitHub repos for AI/ML topics using GitHub Search API.
Transport: stdio
"""

import os
from datetime import datetime, timedelta

import httpx
from fastmcp import FastMCP

mcp = FastMCP("github-trends", instructions="Discover trending GitHub repositories in AI/ML")

GITHUB_API = "https://api.github.com"


def _get_headers() -> dict:
    """Build GitHub API headers with optional auth token."""
    headers = {"Accept": "application/vnd.github.v3+json"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"token {token}"
    return headers


@mcp.tool()
async def get_trending_repos(topic: str = "AI agents", days: int = 7, limit: int = 10) -> list[dict]:
    """
    Fetch trending GitHub repos for a topic over N days.

    Args:
        topic: Search topic (e.g. 'AI agents', 'LangGraph', 'MCP')
        days: Look back N days for new/trending repos
        limit: Max number of repos to return

    Returns:
        List of dicts with: name, description, url, stars, language, created_at, topics
    """
    since_date = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")
    query = f"{topic} created:>{since_date}"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{GITHUB_API}/search/repositories",
            headers=_get_headers(),
            params={
                "q": query,
                "sort": "stars",
                "order": "desc",
                "per_page": limit,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    results = []
    for repo in data.get("items", [])[:limit]:
        results.append({
            "name": repo["full_name"],
            "description": repo.get("description", ""),
            "url": repo["html_url"],
            "stars": repo["stargazers_count"],
            "language": repo.get("language", ""),
            "created_at": repo["created_at"],
            "topics": repo.get("topics", []),
        })

    return results


@mcp.tool()
async def get_repo_readme(repo_full_name: str) -> str:
    """
    Fetch the README content of a GitHub repo.

    Args:
        repo_full_name: Full repo name (e.g. 'langchain-ai/langgraph')

    Returns:
        README content as text (truncated to 3000 chars)
    """
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{GITHUB_API}/repos/{repo_full_name}/readme",
            headers={**_get_headers(), "Accept": "application/vnd.github.v3.raw"},
        )
        if resp.status_code == 404:
            return "No README found."
        resp.raise_for_status()

    content = resp.text
    return content[:3000] + ("..." if len(content) > 3000 else "")


if __name__ == "__main__":
    mcp.run(transport="stdio")
