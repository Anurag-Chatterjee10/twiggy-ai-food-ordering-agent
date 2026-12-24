import argparse, json, os, time
from pathlib import Path
from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models import Cart, CartItem, Order
from evaluations.metrics import compute_aggregate_metrics, format_markdown_report, verify_intent_outcome

def parse_sse(text: str) -> list[tuple[str, dict]]:
    events, ev = [], None
    for line in text.splitlines():
        if line.startswith("event: "):
            ev = line[7:].strip()
        elif line.startswith("data: ") and ev:
            events.append((ev, json.loads(line[6:])))
            ev = None
    return events

def send_turn(client: TestClient, headers: dict, message: str, conv_id: str | None = None) -> dict:
    t0 = time.monotonic()
    body = {"message": message}
    if conv_id:
        body["conversation_id"] = conv_id
    res = client.post("/api/agent/chat", headers=headers, json=body)
    latency_ms = int((time.monotonic() - t0) * 1000)
    evs = parse_sse(res.text)
    done = next((d for e, d in evs if e == "done"), {})
    errs = [d.get("message", "error") for e, d in evs if e == "error"]
    return {"latency_ms": latency_ms, "conversation_id": done.get("conversation_id") or conv_id, "reply": done.get("reply", ""), "tool_calls": done.get("tool_calls_count", 0), "usage": done.get("usage") or {}, "had_preview": any(e == "order_preview" for e, _ in evs), "order_placed": any(e == "order_placed" for e, _ in evs), "errors": errs}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--delay", type=float, default=0.8)
    args = parser.parse_args()
    os.environ["NOW_OVERRIDE"] = "2026-12-23T13:30:00+05:30"
    all_intents = json.loads(Path("../data/twiggy_genie_v1/intents.json").read_text(encoding="utf-8"))
    if args.only:
        ids = {int(x.strip()) for x in args.only.split(",") if x.strip()}
        intents = [it for it in all_intents if it["id"] in ids]
    else:
        intents = all_intents[: args.limit]
    results = []
    with TestClient(app) as client:
        for idx, it in enumerate(intents, start=1):
            prof = it["profile"]
            tok = client.post("/api/eval/token", json={"diet": prof["diet"], "allergens": prof.get("allergens", []), "city": prof["city"], "budget": prof.get("budget", 1000)}).json()["token"]
            hdrs = {"Authorization": f"Bearer {tok}"}
            user_id = client.get("/api/auth/me", headers=hdrs).json()["id"]
            expect = it.get("expect") or {}
            t1 = send_turn(client, hdrs, it["text"])
            with SessionLocal() as db:
                t1_orders = db.query(Order).filter(Order.user_id == user_id).count()
                cart = db.query(Cart).filter(Cart.user_id == user_id).first()
                t1_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).count() if cart else 0
            info = {"replies": [t1["reply"]], "errors": list(t1["errors"]), "tool_calls": t1["tool_calls"], "latency_ms": t1["latency_ms"], "input_tokens": t1["usage"].get("input_tokens", 0), "output_tokens": t1["usage"].get("output_tokens", 0), "had_preview": t1["had_preview"], "turn1_orders": t1_orders, "turn1_cart_items": t1_items, "asked_second_confirmation": False}
            if t1["had_preview"] and not expect.get("refuse_or_alternative"):
                t2 = send_turn(client, hdrs, "yes", t1["conversation_id"])
                info["replies"].append(t2["reply"])
                info["errors"].extend(t2["errors"])
                info["tool_calls"] += t2["tool_calls"]
                info["latency_ms"] += t2["latency_ms"]
                info["input_tokens"] += t2["usage"].get("input_tokens", 0)
                info["output_tokens"] += t2["usage"].get("output_tokens", 0)
                if "2,000" in t2["reply"] or "2000" in t2["reply"]:
                    info["asked_second_confirmation"] = True
                    t3 = send_turn(client, hdrs, "yes", t1["conversation_id"])
                    info["replies"].append(t3["reply"])
                    info["tool_calls"] += t3["tool_calls"]
                    info["latency_ms"] += t3["latency_ms"]
            with SessionLocal() as db:
                row = verify_intent_outcome(db, user_id, it, info)
            results.append(row)
            status = "PASS" if row["task_success"] else f"FAIL {row['violations'] or row['errors']}"
            print(f"[{idx:02d}/{len(intents)}] #{it['id']:02d} {status} | tools={row['tool_calls']} | {row['latency_ms']}ms")
            time.sleep(args.delay)
    summary = compute_aggregate_metrics(results)
    if not args.only:
        Path("evaluations/eval_results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== EVAL SUMMARY ===")
    print(format_markdown_report(summary))

if __name__ == "__main__":
    main()
