import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.config import settings
from app.models import Order, OrderEvent

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
STAGE_THRESHOLDS_MIN = [("ACCEPTED", 0.5), ("PREPARING", 1.5), ("OUT_FOR_DELIVERY", 4.0), ("DELIVERED", 7.0)]

def advance_order_status(db: Session, order: Order) -> Order:
    if order.status in {"DELIVERED", "CANCELLED"}:
        return order
    now = datetime.now(timezone.utc)
    placed = order.placed_at if order.placed_at.tzinfo else order.placed_at.replace(tzinfo=timezone.utc)
    elapsed_min = ((now - placed).total_seconds() / 60.0) * max(0.1, settings.SIM_SPEED)
    target = "PLACED"
    for stage, mins in STAGE_THRESHOLDS_MIN:
        if elapsed_min >= mins:
            target = stage
    if STAGES.index(target) > STAGES.index(order.status):
        existing_statuses = {e.status for e in db.query(OrderEvent).filter(OrderEvent.order_id == order.id).all()}
        for stage in STAGES[STAGES.index(order.status) + 1 : STAGES.index(target) + 1]:
            if stage not in existing_statuses:
                db.add(OrderEvent(id=f"ev_{uuid.uuid4().hex[:20]}", order_id=order.id, status=stage, note=f"Order moved to {stage}", occurred_at=now))
        order.status = target
        db.commit()
        db.refresh(order)
    return order
