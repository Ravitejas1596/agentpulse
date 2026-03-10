"""
MCP Server: arXiv Search
Search arXiv for recent AI/ML papers using the Atom API.
Transport: stdio
"""

import xml.etree.ElementTree as ET

import httpx
from fastmcp import FastMCP

mcp = FastMCP("arxiv-search", instructions="Search and retrieve AI/ML research papers from arXiv")

ARXIV_API = "http://export.arxiv.org/api/query"

# arXiv categories of interest
AI_CATEGORIES = {"cs.AI", "cs.LG", "cs.CL", "cs.MA", "cs.CV"}

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def _parse_entry(entry: ET.Element) -> dict:
    """Parse a single arXiv Atom entry into a dict."""
    title = entry.findtext("atom:title", default="", namespaces=ATOM_NS).strip().replace("\n", " ")
    abstract = entry.findtext("atom:summary", default="", namespaces=ATOM_NS).strip().replace("\n", " ")

    authors = []
    for author in entry.findall("atom:author", namespaces=ATOM_NS):
        name = author.findtext("atom:name", default="", namespaces=ATOM_NS)
        if name:
            authors.append(name)

    # Extract arXiv ID from the entry ID URL
    entry_id = entry.findtext("atom:id", default="", namespaces=ATOM_NS)
    arxiv_id = entry_id.split("/abs/")[-1] if "/abs/" in entry_id else entry_id

    # Get PDF link
    pdf_url = ""
    for link in entry.findall("atom:link", namespaces=ATOM_NS):
        if link.get("title") == "pdf":
            pdf_url = link.get("href", "")
            break

    # Get categories
    categories = []
    for cat in entry.findall("atom:category", namespaces=ATOM_NS):
        term = cat.get("term", "")
        if term:
            categories.append(term)

    published = entry.findtext("atom:published", default="", namespaces=ATOM_NS)

    return {
        "title": title,
        "abstract": abstract[:500] + ("..." if len(abstract) > 500 else ""),
        "authors": authors[:5],  # First 5 authors
        "arxiv_id": arxiv_id,
        "pdf_url": pdf_url,
        "categories": categories,
        "published": published,
    }


@mcp.tool()
async def search_papers(query: str, max_results: int = 10) -> list[dict]:
    """
    Search arXiv for recent AI/ML papers.

    Args:
        query: Search query (e.g. 'LLM agents tool use')
        max_results: Maximum number of papers to return

    Returns:
        List of dicts with: title, abstract, authors, arxiv_id, pdf_url, categories, published
    """
    # Build query scoped to AI categories
    cat_filter = " OR ".join(f"cat:{c}" for c in AI_CATEGORIES)
    full_query = f"({query}) AND ({cat_filter})"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            ARXIV_API,
            params={
                "search_query": full_query,
                "start": 0,
                "max_results": max_results,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
        )
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    entries = root.findall("atom:entry", namespaces=ATOM_NS)

    return [_parse_entry(e) for e in entries]


@mcp.tool()
async def get_paper_details(arxiv_id: str) -> dict:
    """
    Get detailed info for a specific arXiv paper by ID.

    Args:
        arxiv_id: The arXiv paper ID (e.g. '2401.12345')

    Returns:
        Dict with full paper metadata
    """
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            ARXIV_API,
            params={"id_list": arxiv_id},
        )
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    entries = root.findall("atom:entry", namespaces=ATOM_NS)

    if not entries:
        return {"error": f"Paper {arxiv_id} not found"}

    paper = _parse_entry(entries[0])
    # For single paper, include full abstract
    abstract_el = entries[0].findtext("atom:summary", default="", namespaces=ATOM_NS)
    paper["abstract"] = abstract_el.strip().replace("\n", " ")
    return paper


if __name__ == "__main__":
    mcp.run(transport="stdio")
