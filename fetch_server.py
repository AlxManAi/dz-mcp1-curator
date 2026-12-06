"""MCP fetch server: reads a web page and returns its readable text."""
import re
import html

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("fetch-server")


def _to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t]+", " ", raw)
    raw = re.sub(r"\n\s*\n+", "\n", raw)
    return raw.strip()


@mcp.tool()
def fetch(url: str, max_chars: int = 4000) -> str:
    """Fetch a web page by URL and return its readable text content."""
    r = httpx.get(
        url,
        timeout=30,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; MCP-curator/1.0)"},
    )
    r.raise_for_status()
    return _to_text(r.text)[:max_chars]


if __name__ == "__main__":
    mcp.run(transport="stdio")