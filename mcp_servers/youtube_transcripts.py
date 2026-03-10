"""
MCP Server: YouTube Transcripts
Fetches transcripts from AI YouTube videos.
Transport: stdio
"""

from youtube_transcript_api import YouTubeTranscriptApi
from fastmcp import FastMCP

mcp = FastMCP("youtube-transcripts", instructions="Fetch and search AI video transcripts from YouTube")

# Popular AI YouTube channels (for reference / suggested searches)
AI_CHANNELS = [
    "AI Explained",
    "Two Minute Papers",
    "Yannic Kilcher",
    "AI Jason",
    "Matt Wolfe",
    "The AI Advantage",
]


@mcp.tool()
async def get_video_transcript(video_id: str, max_chars: int = 5000) -> dict:
    """
    Fetch transcript from a YouTube video.

    Args:
        video_id: YouTube video ID (e.g. 'dQw4w9WgXcQ')
        max_chars: Maximum characters to return from transcript

    Returns:
        Dict with: video_id, transcript text, duration_seconds
    """
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
    except Exception as e:
        return {
            "video_id": video_id,
            "error": f"Could not fetch transcript: {str(e)}",
            "transcript": "",
            "duration_seconds": 0,
        }

    # Combine all transcript segments
    full_text = " ".join(entry["text"] for entry in transcript_list)
    duration = max((entry["start"] + entry.get("duration", 0)) for entry in transcript_list) if transcript_list else 0

    # Truncate if needed
    if len(full_text) > max_chars:
        full_text = full_text[:max_chars] + "..."

    return {
        "video_id": video_id,
        "transcript": full_text,
        "duration_seconds": round(duration),
        "url": f"https://www.youtube.com/watch?v={video_id}",
    }


@mcp.tool()
async def get_transcript_summary_chunks(video_id: str, chunk_size: int = 1000) -> list[dict]:
    """
    Get transcript broken into time-stamped chunks for easier processing.

    Args:
        video_id: YouTube video ID
        chunk_size: Approximate characters per chunk

    Returns:
        List of dicts with: start_time, end_time, text
    """
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
    except Exception as e:
        return [{"error": f"Could not fetch transcript: {str(e)}"}]

    chunks = []
    current_chunk = {"start_time": 0, "text": "", "end_time": 0}

    for entry in transcript_list:
        current_chunk["text"] += " " + entry["text"]
        current_chunk["end_time"] = entry["start"] + entry.get("duration", 0)

        if len(current_chunk["text"]) >= chunk_size:
            current_chunk["text"] = current_chunk["text"].strip()
            chunks.append(current_chunk)
            current_chunk = {
                "start_time": entry["start"] + entry.get("duration", 0),
                "text": "",
                "end_time": 0,
            }

    # Don't forget the last chunk
    if current_chunk["text"].strip():
        current_chunk["text"] = current_chunk["text"].strip()
        chunks.append(current_chunk)

    return chunks


if __name__ == "__main__":
    mcp.run(transport="stdio")
