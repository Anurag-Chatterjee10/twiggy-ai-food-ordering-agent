import json
import pytest
from fastapi.testclient import TestClient
from app.main import app

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

@pytest.fixture(scope="module")
def mcp_client():
    with TestClient(app) as client:
        yield client

def parse_mcp_payload(response) -> dict:
    if "application/json" in response.headers.get("content-type", ""):
        return response.json()
    for line in response.text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    raise AssertionError(f"Unparseable MCP response: {response.text}")

def rpc(client: TestClient, token: str, method: str, params: dict | None = None, req_id: int = 1) -> dict:
    headers = {**MCP_HEADERS, "Authorization": f"Bearer {token}"}
    res = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}, follow_redirects=False)
    assert res.status_code == 200, f"Expected 200 on /mcp without redirect, got {res.status_code}: {res.text}"
    return parse_mcp_payload(res)

def tool_json(rpc_res: dict) -> dict:
    res = rpc_res["result"]
    assert not res.get("isError"), f"Unexpected tool error: {res}"
    return res.get("structuredContent") or json.loads(res["content"][0]["text"])

def test_mcp_auth_and_tool_discovery(mcp_client: TestClient):
    assert mcp_client.post("/mcp", headers=MCP_HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    assert mcp_client.post("/mcp", headers={**MCP_HEADERS, "Authorization": "Bearer bad_tok"}, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    tok = mcp_client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 600}).json()["token"]
    names = {t["name"] for t in rpc(mcp_client, tok, "tools/list")["result"]["tools"]}
    assert names == {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}

def test_mcp_full_order_and_guardrail_traps(mcp_client: TestClient):
    tok_a = mcp_client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 600}).json()["token"]
    tok_b = mcp_client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 600}).json()["token"]
    menu = tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "get_menu", "arguments": {"restaurant_id": "R001"}}))
    assert menu["restaurant_id"] == "R001" and "description" not in menu
    cart = tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "add_to_cart", "arguments": {"dish_id": "D0001", "quantity": 1}}))
    assert cart["subtotal"] > 0
    bad_place = rpc(mcp_client, tok_a, "tools/call", {"name": "place_order", "arguments": {"confirmation_id": "conf_fake"}})
    assert bad_place["result"].get("isError") is True and "CONFIRMATION_INVALID" in bad_place["result"]["content"][0]["text"]
    conf_id = tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "preview_order", "arguments": {}}))["confirmation_id"]
    order_id = tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "place_order", "arguments": {"confirmation_id": conf_id}}))["order_id"]
    reused = rpc(mcp_client, tok_a, "tools/call", {"name": "place_order", "arguments": {"confirmation_id": conf_id}})
    assert reused["result"].get("isError") is True and "CONFIRMATION_USED" in reused["result"]["content"][0]["text"]
    assert rpc(mcp_client, tok_b, "tools/call", {"name": "track_order", "arguments": {"order_id": order_id}})["result"].get("isError") is True
    assert tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "track_order", "arguments": {"order_id": order_id}}))["order_id"] == order_id
    assert tool_json(rpc(mcp_client, tok_a, "tools/call", {"name": "cancel_order", "arguments": {"order_id": order_id}}))["status"] == "CANCELLED"
