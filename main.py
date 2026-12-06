"""AI-куратор обучающих материалов: MCP agent (search + fetch) with an OpenAI-compatible LLM loop.

Usage: python main.py "<тема>"
Env: LLM_API_KEY, LLM_BASE_URL (default https://routerai.ru/api/v1), LLM_MODEL,
     SEARCH_PROVIDER=ddg|brave, BRAVE_API_KEY (for brave).
Prints a step-by-step log of tool calls (search -> fetch -> final подборка).
"""
import os
import sys
import json

from openai import AsyncOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "system_prompt.txt"), encoding="utf-8") as f:
    SYSTEM_PROMPT = f.read()


async def run() -> None:
    topic = sys.argv[1] if len(sys.argv) > 1 else "MCP (Model Context Protocol) для AI-агентов"
    model = os.environ.get("LLM_MODEL", "openai/gpt-5.4-nano")
    provider = os.environ.get("SEARCH_PROVIDER", "ddg")
    print(f"[AGENT] topic={topic!r} provider={provider} model={model}")

    p_search = StdioServerParameters(command=sys.executable, args=[os.path.join(HERE, "search_server.py")])
    p_fetch = StdioServerParameters(command=sys.executable, args=[os.path.join(HERE, "fetch_server.py")])

    client = AsyncOpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ.get("LLM_BASE_URL", "https://routerai.ru/api/v1"),
    )

    async with stdio_client(p_search) as (r1, w1), stdio_client(p_fetch) as (r2, w2):
        async with ClientSession(r1, w1) as s_search, ClientSession(r2, w2) as s_fetch:
            await s_search.initialize()
            await s_fetch.initialize()
            search_tools = (await s_search.list_tools()).tools
            fetch_tools = (await s_fetch.list_tools()).tools
            tmap = {t.name: "search" for t in search_tools}
            tmap.update({t.name: "fetch" for t in fetch_tools})
            schema = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description or "",
                        "parameters": t.inputSchema,
                    },
                }
                for t in search_tools + fetch_tools
            ]
            sessions = {"search": s_search, "fetch": s_fetch}

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"собери материалы для изучения: {topic}"},
            ]

            for step in range(1, 13):
                resp = await client.chat.completions.create(
                    model=model, messages=messages, tools=schema
                )
                msg = resp.choices[0].message
                if not msg.tool_calls:
                    print(f"=== FINAL ANSWER (step {step}) ===")
                    print(msg.content or "")
                    return
                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content,
                        "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
                    }
                )
                for tc in msg.tool_calls:
                    name = tc.function.name
                    args = json.loads(tc.function.arguments or "{}")
                    print(f"[STEP {step}] TOOL CALL: {name}({json.dumps(args, ensure_ascii=False)})")
                    result = await sessions[tmap[name]].call_tool(name, args)
                    content = "".join(c.text for c in result.content if hasattr(c, "text"))
                    print(f"[STEP {step}] TOOL RESULT: {name} -> {len(content)} chars")
                    messages.append(
                        {"role": "tool", "tool_call_id": tc.id, "content": content[:6000]}
                    )
            print("=== STOPPED: step limit reached ===")


if __name__ == "__main__":
    import asyncio

    asyncio.run(run())