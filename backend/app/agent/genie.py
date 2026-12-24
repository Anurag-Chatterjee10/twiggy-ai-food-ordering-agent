import json, uuid
from collections.abc import AsyncGenerator
from sqlalchemy.orm import Session
from app.agent.confirmation import evaluate_place_gate, on_preview_created, reset_approval_state
from app.agent.constraints import update_conversation_constraints
from app.agent.llm_client import call_llm
from app.agent.mcp_client import call_mcp_tool, list_mcp_tools
from app.agent.prompts import build_system_prompt
from app.database import SessionLocal
from app.models import Conversation, ConversationMessage, Order, OrderItem, Restaurant, User
from app.services.cart_service import get_or_create_cart, serialize_cart
from app.services.context_service import get_weather_time_context

MAX_TOOL_STEPS = 8

def _scrub_args(args: dict) -> dict:
    return {k: ("***" if "token" in k.lower() else v) for k, v in args.items()}

def _recent_order_summaries(db: Session, user: User) -> list[str]:
    orders = db.query(Order).filter(Order.user_id == user.id, Order.status != "CANCELLED").order_by(Order.placed_at.desc()).limit(2).all()
    out = []
    for o in orders:
        rest = db.query(Restaurant).filter(Restaurant.id == o.restaurant_id).first()
        items = [f"{i.quantity}x {i.dish_name}" for i in db.query(OrderItem).filter(OrderItem.order_id == o.id).all()]
        out.append(f"{rest.name if rest else o.restaurant_id}: {', '.join(items)} (₹{o.total_amount})")
    return out

def _cart_summary(db: Session, user: User) -> str:
    c = serialize_cart(db, user, get_or_create_cart(db, user))
    if not c["items"]:
        return "Empty"
    items = ", ".join(f"{i['quantity']}x {i['name']} (₹{i['line_total']})" for i in c["items"])
    return f"{c['restaurant_name']}: {items} | delivery ₹{c['delivery_fee']} | total ₹{c['total_amount']}"

async def run_genie_turn(user_id: str, user_token: str, conv_id: str, user_message: str) -> AsyncGenerator[tuple[str, dict], None]:
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
        conv.turn_count = (conv.turn_count or 0) + 1
        current_turn = conv.turn_count
        state = update_conversation_constraints(dict(conv.state_json or {}), user_message)
        conv.state_json = dict(state)
        db.add(ConversationMessage(id=f"msg_{uuid.uuid4().hex[:20]}", conversation_id=conv.id, role="user", content=user_message))
        db.commit()
        history_rows = db.query(ConversationMessage).filter(ConversationMessage.conversation_id == conv.id).order_by(ConversationMessage.created_at.desc()).limit(12).all()
        messages = [{"role": "system", "content": build_system_prompt(user, state, _recent_order_summaries(db, user), _cart_summary(db, user), get_weather_time_context(user)['summary'])}]
        messages.extend([{"role": m.role, "content": m.content} for m in reversed(history_rows)])
    yield ("message_start", {"conversation_id": conv_id, "turn": current_turn})
    tools = await list_mcp_tools(user_token)
    tool_trace, usage, final_text, force_stop = [], {"input_tokens": 0, "output_tokens": 0}, "", False
    for _ in range(MAX_TOOL_STEPS):
        llm_res = await call_llm(messages, tools)
        usage["input_tokens"] += llm_res["input_tokens"]
        usage["output_tokens"] += llm_res["output_tokens"]
        tcalls = llm_res["tool_calls"]
        if not tcalls:
            final_text = llm_res["content"].strip() or "How can I help with your order?"
            break
        messages.append({"role": "assistant", "content": llm_res["content"] or None, "tool_calls": tcalls})
        for idx, tc in enumerate(tcalls):
            fn = tc.get("function") or {}
            name, tc_id = fn.get("name", ""), tc.get("id") or f"call_{idx}"
            raw_args = fn.get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            if name == "add_to_cart":
                if state.get("active_budget"):
                    cur_b = args.get("max_total_budget")
                    args["max_total_budget"] = min(cur_b, state["active_budget"]) if cur_b else state["active_budget"]
                if state.get("extra_allergens"):
                    args["exclude_allergens"] = sorted(set(args.get("exclude_allergens") or []) | set(state["extra_allergens"]))
            yield ("tool_call", {"name": name, "arguments": _scrub_args(args)})
            if name == "place_order":
                allowed, block_reason, ack_hv = evaluate_place_gate(state, user_message, current_turn)
                if not allowed:
                    tool_trace.append({"name": name, "status": "blocked", "error": block_reason, "duration_ms": 0})
                    yield ("tool_result", {"name": name, "status": "blocked", "summary": block_reason, "duration_ms": 0})
                    if block_reason == "SECOND_APPROVAL_REQUIRED_ABOVE_2000":
                        final_text = "This order exceeds ₹2,000. Please reply 'yes' one more time to confirm placing this high-value order."
                        force_stop = True
                        break
                    messages.append({"role": "tool", "tool_call_id": tc_id, "name": name, "content": f"<tool_data>{json.dumps({'error': block_reason})}</tool_data>"})
                    continue
                args["confirmation_id"] = state["pending_confirmation_id"]
                args["acknowledge_high_value"] = ack_hv
            res = await call_mcp_tool(user_token, name, args)
            status = "ok" if res["ok"] else "error"
            summary = "ok" if res["ok"] else str(res["error"])
            tool_trace.append({"name": name, "arguments": _scrub_args(args), "status": status, "error": res["error"], "duration_ms": res["duration_ms"]})
            yield ("tool_result", {"name": name, "status": status, "summary": summary[:180], "duration_ms": res["duration_ms"]})
            if res["ok"] and name == "add_to_cart":
                reset_approval_state(state)
                yield ("cart_updated", res["data"])
            elif res["ok"] and name == "preview_order":
                on_preview_created(state, res["data"], current_turn)
                yield ("order_preview", res["data"])
            elif res["ok"] and name == "place_order":
                reset_approval_state(state)
                state["active_budget"], state["extra_allergens"] = None, []
                yield ("order_placed", res["data"])
                with SessionLocal() as db:
                    u = db.query(User).filter(User.id == user_id).first()
                    if u:
                        yield ("cart_updated", serialize_cart(db, u, get_or_create_cart(db, u)))
            payload = res["data"] if res["ok"] else {"error": res["error"]}
            messages.append({"role": "tool", "tool_call_id": tc_id, "name": name, "content": f"<tool_data>{json.dumps(payload, ensure_ascii=False)}</tool_data>"})
        if force_stop:
            break
    if not final_text:
        final_text = "I reached the tool step limit for this turn. Please let me know how you'd like to continue."
    words = final_text.split(" ")
    for i in range(0, len(words), 6):
        chunk = " ".join(words[i : i + 6]) + (" " if i + 6 < len(words) else "")
        yield ("message_delta", {"delta": chunk})
    with SessionLocal() as db:
        conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
        if conv:
            conv.state_json = dict(state)
        db.add(ConversationMessage(id=f"msg_{uuid.uuid4().hex[:20]}", conversation_id=conv_id, role="assistant", content=final_text, tool_trace_json=tool_trace))
        db.commit()
    yield ("done", {"conversation_id": conv_id, "reply": final_text, "tool_calls_count": len(tool_trace), "usage": usage})
