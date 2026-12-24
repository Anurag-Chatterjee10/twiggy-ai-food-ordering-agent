import asyncio, json, uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.agent.genie import run_genie_turn
from app.database import SessionLocal, get_db
from app.models import Conversation, ConversationMessage, Order, User
from app.security.authentication import bearer_scheme, get_current_user, resolve_user_from_token
from app.services.context_service import get_weather_time_context
from app.services.order_service import serialize_order

router = APIRouter(tags=["agent"])

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None

def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

@router.post("/api/agent/chat")
async def chat_with_genie(payload: ChatRequest, creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    if not creds or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing bearer token")
    raw_token = creds.credentials
    with SessionLocal() as db:
        user = resolve_user_from_token(db, raw_token)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        conv = None
        if payload.conversation_id:
            conv = db.query(Conversation).filter(Conversation.id == payload.conversation_id, Conversation.user_id == user.id).first()
        if not conv:
            conv = Conversation(id=f"conv_{uuid.uuid4().hex[:20]}", user_id=user.id, state_json={}, turn_count=0)
            db.add(conv)
            db.commit()
            db.refresh(conv)
        conv_id, user_id = conv.id, user.id

    async def event_stream():
        try:
            async for ev, data in run_genie_turn(user_id, raw_token, conv_id, payload.message.strip()):
                yield _sse(ev, data)
        except Exception as exc:
            yield _sse("error", {"message": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@router.get("/api/agent/conversations/{conversation_id}")
def get_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.query(ConversationMessage).filter(ConversationMessage.conversation_id == conv.id).order_by(ConversationMessage.created_at).all()
    return {"conversation_id": conv.id, "turn_count": conv.turn_count, "messages": [{"id": m.id, "role": m.role, "content": m.content, "tool_trace": m.tool_trace_json, "created_at": m.created_at.isoformat()} for m in msgs]}

@router.get("/api/orders/{order_id}/stream")
async def stream_order_status(order_id: str, token: str | None = Query(default=None), max_events: int = Query(default=30, ge=1, le=120), poll_seconds: float = Query(default=4.0, ge=0.05, le=15.0), creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    raw_token = creds.credentials if creds else (token or "")
    with SessionLocal() as db:
        user = resolve_user_from_token(db, raw_token)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        uid = user.id

    async def order_stream():
        last_status = None
        for step in range(max_events):
            with SessionLocal() as db:
                o = db.query(Order).filter(Order.id == order_id, Order.user_id == uid).first()
                if not o:
                    break
                data = serialize_order(db, o)
            if data["status"] != last_status or step == 0:
                last_status = data["status"]
                yield _sse("order_status", data)
            if data["status"] in {"DELIVERED", "CANCELLED"}:
                break
            await asyncio.sleep(poll_seconds)

    return StreamingResponse(order_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

@router.get("/api/context/suggestions")
def get_suggestions_context(user: User = Depends(get_current_user)):
    return get_weather_time_context(user)
