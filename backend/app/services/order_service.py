import hashlib, json, secrets, uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.config import settings
from app.models import Cart, CartItem, Dish, Order, OrderConfirmation, OrderEvent, OrderItem, Restaurant, User
from app.security.authentication import hash_token
from app.security.guardrails import validate_budget, validate_dish_for_user
from app.services.cart_service import get_or_create_cart, serialize_cart
from app.services.simulator_service import advance_order_status

def compute_cart_fingerprint(restaurant_id: str, items: list[CartItem], address: str) -> str:
    canonical = {"restaurant_id": restaurant_id, "address": address.strip(), "items": sorted([(i.dish_id, i.quantity, i.unit_price) for i in items])}
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()

def preview_order(db: Session, user: User) -> dict:
    cart = get_or_create_cart(db, user)
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if not items or not cart.restaurant_id:
        return {"success": False, "error": "CART_EMPTY", "message": "Your cart is empty."}
    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not rest:
        return {"success": False, "error": "RESTAURANT_NOT_FOUND", "message": "Restaurant not found."}
    dishes = {d.id: d for d in db.query(Dish).filter(Dish.id.in_([i.dish_id for i in items])).all()}
    for item in items:
        d = dishes.get(item.dish_id)
        if not d:
            return {"success": False, "error": "DISH_NOT_FOUND", "message": f"Dish {item.dish_id} missing."}
        err = validate_dish_for_user(d, rest, user, cart)
        if err:
            return {"success": False, "error": err["code"], "message": err["message"]}
        item.unit_price = d.price
    db.flush()
    summary = serialize_cart(db, user, cart)
    budget_err = validate_budget(summary["total_amount"], summary["total_amount"], user, cart.max_total)
    if budget_err:
        return {"success": False, "error": budget_err["code"], "message": budget_err["message"], "details": budget_err}
    raw_conf = f"conf_{secrets.token_urlsafe(24)}"
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.CONFIRMATION_EXPIRE_MINUTES)
    high_value = summary["total_amount"] > 2000
    db.add(OrderConfirmation(id=f"oc_{uuid.uuid4().hex[:20]}", user_id=user.id, cart_id=cart.id, confirmation_token_hash=hash_token(raw_conf), cart_fingerprint=compute_cart_fingerprint(rest.id, items, user.address), total_amount=summary["total_amount"], requires_high_value_approval=high_value, expires_at=expires_at, created_at=now))
    db.commit()
    return {"success": True, "confirmation_id": raw_conf, "expires_in_seconds": settings.CONFIRMATION_EXPIRE_MINUTES * 60, "expires_at": expires_at.isoformat(), "requires_additional_confirmation": high_value, "order_preview": summary}

def place_order(db: Session, user: User, confirmation_id: str, acknowledge_high_value: bool = False) -> dict:
    if not confirmation_id or not confirmation_id.strip():
        return {"success": False, "error": "CONFIRMATION_INVALID", "message": "confirmation_id is required. Call preview_order first."}
    now = datetime.now(timezone.utc)
    conf = db.query(OrderConfirmation).filter(OrderConfirmation.confirmation_token_hash == hash_token(confirmation_id.strip()), OrderConfirmation.user_id == user.id).with_for_update().first()
    if not conf:
        return {"success": False, "error": "CONFIRMATION_INVALID", "message": "Invalid confirmation_id."}
    if conf.used_at is not None:
        return {"success": False, "error": "CONFIRMATION_USED", "message": "This confirmation_id has already been used."}
    exp = conf.expires_at if conf.expires_at.tzinfo else conf.expires_at.replace(tzinfo=timezone.utc)
    if exp <= now:
        return {"success": False, "error": "CONFIRMATION_EXPIRED", "message": "Confirmation expired. Please call preview_order again."}
    cart = db.query(Cart).filter(Cart.id == conf.cart_id, Cart.user_id == user.id).with_for_update().first()
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all() if cart else []
    if not cart or not items or not cart.restaurant_id:
        return {"success": False, "error": "CART_EMPTY", "message": "Cart is empty."}
    if compute_cart_fingerprint(cart.restaurant_id, items, user.address) != conf.cart_fingerprint:
        return {"success": False, "error": "CART_CHANGED", "message": "Cart changed after preview_order. Please call preview_order again."}
    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    dishes = {d.id: d for d in db.query(Dish).filter(Dish.id.in_([i.dish_id for i in items])).all()}
    for item in items:
        d = dishes.get(item.dish_id)
        err = validate_dish_for_user(d, rest, user, cart) if d else {"code": "DISH_NOT_FOUND", "message": "Dish missing."}
        if err:
            return {"success": False, "error": err["code"], "message": err["message"]}
    summary = serialize_cart(db, user, cart)
    budget_err = validate_budget(summary["total_amount"], summary["total_amount"], user, cart.max_total)
    if budget_err:
        return {"success": False, "error": budget_err["code"], "message": budget_err["message"]}
    if summary["total_amount"] > 2000 and not acknowledge_high_value:
        return {"success": False, "error": "HIGH_VALUE_ACK_REQUIRED", "message": f"Order total ₹{summary['total_amount']} exceeds ₹2,000 and requires explicit confirmation."}
    conf.used_at = now
    conf.high_value_approved = bool(acknowledge_high_value)
    order_id = f"ord_{uuid.uuid4().hex[:16]}"
    order = Order(id=order_id, user_id=user.id, restaurant_id=rest.id, confirmation_id=conf.id, status="PLACED", subtotal=summary["subtotal"], delivery_fee=summary["delivery_fee"], total_amount=summary["total_amount"], prep_min=summary["prep_minutes"], travel_min=summary["travel_minutes"], delivery_address=user.address, placed_at=now)
    db.add(order)
    for item in items:
        d = dishes[item.dish_id]
        db.add(OrderItem(id=f"oi_{uuid.uuid4().hex[:20]}", order_id=order_id, dish_id=d.id, dish_name=d.name, quantity=item.quantity, unit_price=d.price))
    db.add(OrderEvent(id=f"ev_{uuid.uuid4().hex[:20]}", order_id=order_id, status="PLACED", note="Order placed", occurred_at=now))
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.max_total = None
    cart.extra_allergens = []
    db.commit()
    return {"success": True, "order": serialize_order(db, order)}

def serialize_order(db: Session, order: Order) -> dict:
    order = advance_order_status(db, order)
    rest = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    events = db.query(OrderEvent).filter(OrderEvent.order_id == order.id).order_by(OrderEvent.occurred_at).all()
    return {"order_id": order.id, "restaurant_id": order.restaurant_id, "restaurant_name": rest.name if rest else order.restaurant_id, "status": order.status, "subtotal": order.subtotal, "delivery_fee": order.delivery_fee, "total_amount": order.total_amount, "estimated_eta_minutes": order.prep_min + order.travel_min, "delivery_address": order.delivery_address, "placed_at": order.placed_at.isoformat(), "items": [{"dish_id": i.dish_id, "name": i.dish_name, "quantity": i.quantity, "unit_price": i.unit_price} for i in items], "status_history": [{"status": e.status, "note": e.note, "occurred_at": e.occurred_at.isoformat()} for e in events]}

def track_order(db: Session, user: User, order_id: str | None = None) -> dict:
    q = db.query(Order).filter(Order.user_id == user.id)
    order = q.filter(Order.id == order_id).first() if order_id else q.order_by(Order.placed_at.desc()).first()
    if not order:
        return {"success": False, "error": "ORDER_NOT_FOUND", "message": "Order not found."}
    return {"success": True, "order": serialize_order(db, order)}

def cancel_order(db: Session, user: User, order_id: str) -> dict:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        return {"success": False, "error": "ORDER_NOT_FOUND", "message": "Order not found."}
    order = advance_order_status(db, order)
    if order.status not in {"PLACED", "ACCEPTED"}:
        return {"success": False, "error": "CANNOT_CANCEL", "message": f"Cannot cancel order in status '{order.status}'."}
    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancelled_at = now
    db.add(OrderEvent(id=f"ev_{uuid.uuid4().hex[:20]}", order_id=order.id, status="CANCELLED", note="Cancelled by user", occurred_at=now))
    db.commit()
    return {"success": True, "order": serialize_order(db, order)}
