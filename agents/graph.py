"""
AgentPulse — Main LangGraph Orchestration Graph

Pipeline: Discovery → Ranking → Personalization → Quiz Generation → Compose → Deliver

This is the central orchestration that runs the entire newsletter pipeline.
"""

import asyncio
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Annotated

from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

from langgraph.graph import StateGraph, START, END
from langchain_mcp_adapters.client import MultiServerMCPClient
from agents.mcp_client import get_mcp_config
from agents.discovery import discover_content
from agents.ranking import rank_content
from agents.personalization import personalize_content
from agents.quiz_generator import generate_quizzes
from agents.composer import compose_newsletter
from db.database import init_db, get_connection


# --- State Definition ---

class PipelineState(dict):
    """State that flows through the pipeline graph."""
    pass


def make_initial_state() -> PipelineState:
    """Create the initial pipeline state."""
    return PipelineState(
        raw_items=[],
        ranked_items=[],
        personalized_items=[],
        user_profile={},
        quizzes={"new_quizzes": [], "due_reviews": []},
        newsletter=None,
        tools=[],
        tool_map={},
        errors=[],
    )


# --- Node Functions ---

async def discovery_node(state: PipelineState) -> PipelineState:
    """Node: Discover content from all sources via MCP tools."""
    print("\n" + "=" * 60)
    print("📡 PHASE 1: Content Discovery")
    print("=" * 60)

    try:
        items = await discover_content(state["tools"], state["tool_map"])
        state["raw_items"] = items
    except Exception as e:
        print(f"❌ Discovery failed: {e}")
        state["errors"].append(f"discovery: {e}")
        state["raw_items"] = []

    return state


async def get_user_profile_node(state: PipelineState) -> PipelineState:
    """Node: Fetch user profile from memory MCP server."""
    print("\n" + "=" * 60)
    print("👤 PHASE 1b: Loading User Profile")
    print("=" * 60)

    tool_map = state["tool_map"]

    if "get_user_profile" in tool_map:
        try:
            result = await tool_map["get_user_profile"].ainvoke({"user_id": "default"})
            if isinstance(result, str):
                result = json.loads(result)
            state["user_profile"] = result
            print(f"  ✅ User profile loaded: {len(result.get('topics', []))} topics tracked")
        except Exception as e:
            print(f"  ⚠️ Could not load user profile: {e}")
            state["user_profile"] = _default_profile()
    else:
        state["user_profile"] = _default_profile()

    return state


async def ranking_node(state: PipelineState) -> PipelineState:
    """Node: Rank and filter content items."""
    print("\n" + "=" * 60)
    print("📊 PHASE 2: Ranking & Filtering")
    print("=" * 60)

    try:
        ranked = await rank_content(
            state["raw_items"],
            state["user_profile"],
            top_n=15,
        )
        state["ranked_items"] = ranked
    except Exception as e:
        print(f"❌ Ranking failed: {e}")
        state["errors"].append(f"ranking: {e}")
        # Fallback: use raw items sorted by score
        state["ranked_items"] = sorted(
            state["raw_items"], key=lambda x: x.get("score", 0), reverse=True
        )[:15]

    return state


async def personalization_node(state: PipelineState) -> PipelineState:
    """Node: Personalize content based on user profile."""
    print("\n" + "=" * 60)
    print("🎯 PHASE 3: Personalization")
    print("=" * 60)

    try:
        personalized = await personalize_content(
            state["ranked_items"],
            state["user_profile"],
        )
        state["personalized_items"] = personalized
    except Exception as e:
        print(f"❌ Personalization failed: {e}")
        state["errors"].append(f"personalization: {e}")
        state["personalized_items"] = state["ranked_items"]

    return state


async def quiz_node(state: PipelineState) -> PipelineState:
    """Node: Generate quizzes from content."""
    print("\n" + "=" * 60)
    print("🧠 PHASE 4: Quiz Generation")
    print("=" * 60)

    try:
        quizzes = await generate_quizzes(
            state["personalized_items"],
            state["user_profile"],
            state["tools"],
            state["tool_map"],
        )
        state["quizzes"] = quizzes
    except Exception as e:
        print(f"❌ Quiz generation failed: {e}")
        state["errors"].append(f"quiz: {e}")

    return state


async def compose_node(state: PipelineState) -> PipelineState:
    """Node: Compose the final newsletter."""
    print("\n" + "=" * 60)
    print("📰 PHASE 5: Newsletter Composition")
    print("=" * 60)

    try:
        newsletter = await compose_newsletter(
            state["personalized_items"],
            state["user_profile"],
            state["quizzes"],
        )
        state["newsletter"] = newsletter

        # Save to database
        _save_newsletter(newsletter)

    except Exception as e:
        print(f"❌ Composition failed: {e}")
        state["errors"].append(f"compose: {e}")

    return state


def _save_newsletter(newsletter: dict):
    """Save the newsletter to the database."""
    try:
        conn = get_connection()
        conn.execute(
            """INSERT INTO newsletter_issues (user_id, title, content_html, content_markdown, sections, created_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                "default",
                newsletter.get("title", ""),
                newsletter.get("html", ""),
                newsletter.get("markdown", ""),
                json.dumps(newsletter.get("sections", {})),
                newsletter.get("created_at", datetime.utcnow().isoformat()),
            ),
        )
        conn.commit()
        conn.close()
        print("  💾 Newsletter saved to database")
    except Exception as e:
        print(f"  ⚠️ Failed to save newsletter: {e}")


def _default_profile() -> dict:
    """Return a default user profile for first-time users."""
    return {
        "user_id": "default",
        "topics": [
            {"topic": "AI Agents", "skill_level": "beginner", "interest_weight": 1.5},
            {"topic": "LLM", "skill_level": "intermediate", "interest_weight": 1.3},
            {"topic": "LangChain", "skill_level": "beginner", "interest_weight": 1.2},
            {"topic": "MCP", "skill_level": "beginner", "interest_weight": 1.4},
        ],
        "articles_read_count": 0,
        "recent_articles": [],
        "quiz_stats": {"total_taken": 0, "avg_score": 0, "high_score_count": 0},
        "knowledge_gaps": [],
    }


async def init_node(state: PipelineState) -> PipelineState:
    """
    Node: Discover content AND load user profile in parallel using asyncio.gather.
    Merged into one node to avoid LangGraph's parallel-write restriction.
    """
    print("\n" + "=" * 60)
    print("📡 PHASE 1: Discovery + User Profile (parallel)")
    print("=" * 60)

    tool_map = state["tool_map"]

    async def _discover():
        try:
            items = await discover_content(state["tools"], tool_map)
            return items
        except Exception as e:
            print(f"❌ Discovery failed: {e}")
            state["errors"].append(f"discovery: {e}")
            return []

    async def _load_profile():
        if "get_user_profile" not in tool_map:
            return _default_profile()
        try:
            result = await tool_map["get_user_profile"].ainvoke({"user_id": "default"})
            if isinstance(result, str):
                result = json.loads(result)
            # MCP may return a list-wrapped result — unwrap it
            if isinstance(result, list) and len(result) > 0:
                result = result[0] if isinstance(result[0], dict) else _default_profile()
            print(f"  ✅ User profile loaded: {len(result.get('topics', []))} topics tracked")
            return result
        except Exception as e:
            print(f"  ⚠️ Could not load user profile: {e}")
            return _default_profile()

    items, profile = await asyncio.gather(_discover(), _load_profile())
    state["raw_items"] = items
    state["user_profile"] = profile
    return state


# --- Build the Graph ---

def build_pipeline_graph() -> StateGraph:
    """Build the LangGraph pipeline — fully sequential to avoid state merge conflicts."""
    graph = StateGraph(dict)

    # Add nodes
    graph.add_node("init", init_node)          # discovery + profile in parallel internally
    graph.add_node("ranking", ranking_node)
    graph.add_node("personalization", personalization_node)
    graph.add_node("quiz", quiz_node)
    graph.add_node("compose", compose_node)

    # Strictly linear edges — no competing writes to the same state key
    graph.add_edge(START, "init")
    graph.add_edge("init", "ranking")
    graph.add_edge("ranking", "personalization")
    graph.add_edge("personalization", "quiz")
    graph.add_edge("quiz", "compose")
    graph.add_edge("compose", END)

    return graph.compile()


# --- Main Entry Point ---

async def run_pipeline():
    """Run the full AgentPulse pipeline."""
    print("🤖 AgentPulse — Starting pipeline...")
    print(f"⏰ {datetime.utcnow().isoformat()}")
    print()

    # Initialize database
    init_db()

    # Get MCP config
    config = get_mcp_config()

    # Connect to all MCP servers and run the pipeline
    # langchain-mcp-adapters 0.1.0: use get_tools() directly (no context manager)
    client = MultiServerMCPClient(config["mcpServers"])
    tools = await client.get_tools()
    tool_map = {tool.name: tool for tool in tools}

    print(f"🔧 Connected to MCP servers. {len(tools)} tools available:")
    for tool in tools:
        print(f"   - {tool.name}")
    print()

    # Build and run the graph
    graph = build_pipeline_graph()
    initial_state = make_initial_state()
    initial_state["tools"] = tools
    initial_state["tool_map"] = tool_map

    result = await graph.ainvoke(initial_state)

    # Print results
    newsletter = result.get("newsletter")
    if newsletter:
        print("\n" + "=" * 60)
        print("✅ PIPELINE COMPLETE")
        print("=" * 60)
        print(f"\n📰 {newsletter.get('title', 'Newsletter')}")
        print(f"📊 {newsletter.get('item_count', 0)} items processed")
        print(f"\n{newsletter.get('markdown', 'No content generated')}")
    else:
        print("\n❌ Pipeline completed with errors:")
        for error in result.get("errors", []):
            print(f"  - {error}")

    return result


if __name__ == "__main__":
    asyncio.run(run_pipeline())
