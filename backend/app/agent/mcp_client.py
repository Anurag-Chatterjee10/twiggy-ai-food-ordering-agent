import json
import time
import httpx
from app.mcp_server.server import mcp_asgi_app

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

def _parse_mcp_response(res: httpx.Response) -> dict:
    if "application/json" in res.headers.get("content-type", ""):
        return res.json()
    for line in res.text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    raise ValueError(f"Unparseable MCP payload ({res.status_code}): {res.text[:200]}")

async def _mcp_rpc(user_token: str, method: str, params: dict | None = None, req_id: int = 1) -> dict:
    headers = {**MCP_HEADERS, "Authorization": f"Bearer {user_token}"}
    transport = httpx.ASGITransport(app=mcp_asgi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://mcp.internal", timeout=30.0) as client:
        res = await client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}})
        res.raise_for_status()
        return _parse_mcp_response(res)

async def list_mcp_tools(user_token: str) -> list[dict]:
    payload = await _mcp_rpc(user_token, "tools/list")
    openai_tools = []
    for t in payload["result"]["tools"]:
        schema = t.get("inputSchema") or {"type": "object", "properties": {}}
        openai_tools.append({"type": "function", "function": {"name": t["name"], "description": t.get("description") or "", "parameters": schema}})
    return openai_tools

async def call_mcp_tool(user_token: str, name: str, arguments: dict) -> dict:
    t0 = time.monotonic()
    payload = await _mcp_rpc(user_token, "tools/call", {"name": name, "arguments": arguments})
    duration_ms = int((time.monotonic() - t0) * 1000)
    result = payload.get("result") or {}
    if result.get("isError"):
        msg = result.get("content", [{}])[0].get("text", "Tool call failed")
        return {"ok": False, "error": msg, "data": None, "duration_ms": duration_ms}
    structured = result.get("structuredContent")
    if structured is None:
        raw_text = result.get("content", [{}])[0].get("text", "{}")
        try:
            structured = json.loads(raw_text)
        except Exception:
            structured = {"text": raw_text}
    return {"ok": True, "error": None, "data": structured, "duration_ms": duration_ms}
