"""MCP search server: web search tool. Provider switch: SEARCH_PROVIDER=ddg|brave."""
import os
import json

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("search-server")


@mcp.tool()
def search(query: str, max_results: int = 8) -> str:
    """Search the web for the given query. Returns a JSON list of results with title, url and snippet."""
    provider = os.environ.get("SEARCH_PROVIDER", "ddg").lower()
    if provider == "brave":
        key = os.environ.get("BRAVE_API_KEY", "")
        r = httpx.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": max_results},
            headers={"X-Subscription-Token": key, "Accept": "application/json"},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        items = [
            {
                "title": x.get("title"),
                "url": x.get("url"),
                "snippet": x.get("description"),
            }
            for x in data.get("web", {}).get("results", [])
        ]
    else:
        from ddgs import DDGS

        with DDGS() as d:
            rows = list(d.text(query, max_results=max_results))
        items = [
            {
                "title": x.get("title"),
                "url": x.get("href") or x.get("url"),
                "snippet": x.get("body"),
            }
            for x in rows
        ]
    return json.dumps(items, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")