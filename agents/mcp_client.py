"""
MCP Client Configuration
Sets up MultiServerMCPClient connecting all 8 MCP servers to LangChain agents.
"""

import sys
from pathlib import Path

# Server script paths
SERVERS_DIR = Path(__file__).parent.parent / "mcp_servers"

# MCP server configurations for langchain-mcp-adapters
MCP_SERVER_CONFIGS = {
    "github-trends": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "github_trends.py")],
        "transport": "stdio",
    },
    "arxiv-search": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "arxiv_search.py")],
        "transport": "stdio",
    },
    "hacker-news": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "hacker_news.py")],
        "transport": "stdio",
    },
    "youtube-transcripts": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "youtube_transcripts.py")],
        "transport": "stdio",
    },
    "substack-scraper": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "substack_scraper.py")],
        "transport": "stdio",
    },
    "reddit-posts": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "reddit_posts.py")],
        "transport": "stdio",
    },
    "user-memory": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "user_memory.py")],
        "transport": "stdio",
    },
    "quiz-bank": {
        "command": sys.executable,
        "args": [str(SERVERS_DIR / "quiz_bank.py")],
        "transport": "stdio",
    },
}


def get_mcp_config() -> dict:
    """Return the MCP server configuration dict for MultiServerMCPClient."""
    return {"mcpServers": MCP_SERVER_CONFIGS}
