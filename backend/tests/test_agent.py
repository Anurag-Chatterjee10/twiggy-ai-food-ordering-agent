import json
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.agent import genie
from app.agent.confirmation import evaluate_place_gate, on_preview_created
from app.agent.constraints import update_conversation_constraints

def parse_sse(text: str) -> list[tuple[str, dict]]:
    events, ev = [], None
    for line in text.splitlines():
        if line.startswith("event: "):
            ev = line[7:].strip()
        elif line.startswith("data: ") and ev:
            events.append((ev, json.loads(line[6:])))
            ev = None
    return events

def test_constraints_and_two_step_high_value_gate():
    st = update_conversation_constraints({}, "Order spicy food under ₹300, no groundnuts please")
    assert st["active_budget"] == 300 and st["extra_allergens"] == ["peanut"]
    exp = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    on_preview_created(st, {"confirmation_id": "conf_1", "expires_at": exp, "requires_additional_confirmation": True}, current_turn=1)
    assert evaluate_place_gate(st, "yes", 1)[1] == "PREVIEW_REQUIRED_FIRST"
    assert evaluate_place_gate(st, "yes but remove naan", 2)[1] == "EXPLICIT_YES_REQUIRED"
    assert evaluate_place_gate(st, "yes", 2) == (False, "SECOND_APPROVAL_REQUIRED_ABOVE_2000", False)
    assert evaluate_place_gate(st, "haan", 3) == (True, None, True)

def test_genie_sse_multiturn_and_order_stream(agent_client: TestClient, monkeypatch):
    tok = agent_client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000}).json()["token"]
    hdrs = {"Authorization": f"Bearer {tok}"}
    scripted = iter([
        {"content": "", "tool_calls": [{"id": "c1", "function": {"name": "add_to_cart", "arguments": '{"dish_id":"D0001","quantity":1}'}}], "input_tokens": 50, "output_tokens": 20},
        {"content": "", "tool_calls": [{"id": "c2", "function": {"name": "preview_order", "arguments": "{}"}}], "input_tokens": 60, "output_tokens": 15},
        {"content": "Preview ready: 1x Mysore Masala Dosa. Reply yes to confirm.", "tool_calls": [], "input_tokens": 70, "output_tokens": 18},
        {"content": "", "tool_calls": [{"id": "c3", "function": {"name": "place_order", "arguments": '{"confirmation_id":"llm_fake_id"}'}}], "input_tokens": 80, "output_tokens": 15},
        {"content": "Order placed!", "tool_calls": [], "input_tokens": 90, "output_tokens": 10},
    ])
    async def fake_llm(messages, tools):
        return next(scripted)
    monkeypatch.setattr(genie, "call_llm", fake_llm)
    r1 = agent_client.post("/api/agent/chat", headers=hdrs, json={"message": "Add D0001 and preview"})
    assert r1.status_code == 200
    evs1 = parse_sse(r1.text)
    conv_id = next(d["conversation_id"] for e, d in evs1 if e == "done")
    assert any(e == "order_preview" for e, _ in evs1)
    r2 = agent_client.post("/api/agent/chat", headers=hdrs, json={"message": "yes", "conversation_id": conv_id})
    evs2 = parse_sse(r2.text)
    order_id = next(d["order_id"] for e, d in evs2 if e == "order_placed")
    stream_res = agent_client.get(f"/api/orders/{order_id}/stream?token={tok}&max_events=1&poll_seconds=0.05")
    assert stream_res.status_code == 200 and any(e == "order_status" for e, _ in parse_sse(stream_res.text))
