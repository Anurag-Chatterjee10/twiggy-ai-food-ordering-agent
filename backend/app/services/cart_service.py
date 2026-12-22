import uuid
from sqlalchemy.orm import Session
from app.models import Cart, CartItem, Dish, Restaurant, User
from app.security.guardrails import effective_allergens, validate_budget, validate_dish_for_user
from app.services.eta_service import calculate_delivery_fee, calculate_eta_minutes

def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if not cart:
        cart = Cart(id=f"cart_{uuid.uuid4().hex[:20]}", user_id=user.id, extra_allergens=[])
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart

def serialize_cart(db: Session, user: User, cart: Cart) -> dict:
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if not items:
        if cart.restaurant_id is not None:
            cart.restaurant_id = None
            db.commit()
        return {"cart_id": cart.id, "restaurant_id": None, "restaurant_name": None, "items": [], "subtotal": 0, "delivery_fee": 0, "total_amount": 0, "estimated_eta_minutes": 0, "active_budget": min([b for b in (user.default_budget, cart.max_total) if b]) if (user.default_budget or cart.max_total) else None, "effective_allergens": sorted(effective_allergens(user, cart)), "warnings": []}
    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    dishes = {d.id: d for d in db.query(Dish).filter(Dish.id.in_([i.dish_id for i in items])).all()}
    subtotal = 0
    prep_list = []
    out_items = []
    warnings = []
    for item in items:
        d = dishes.get(item.dish_id)
        if not d:
            continue
        line_total = d.price * item.quantity
        subtotal += line_total
        prep_list.append(d.prep_time_minutes)
        if rest:
            err = validate_dish_for_user(d, rest, user, cart)
            if err:
                warnings.append(err["message"])
        out_items.append({"item_id": item.id, "dish_id": d.id, "name": d.name, "quantity": item.quantity, "unit_price": d.price, "line_total": line_total, "spice_level": d.spice_level, "veg_type": d.veg_type, "jain_friendly": d.jain_friendly})
    prep_min, travel_min, eta_min, dist_km = calculate_eta_minutes(prep_list, user, rest) if rest else (15, 10, 25, 2.0)
    delivery_fee = calculate_delivery_fee(dist_km, subtotal)
    total_amount = subtotal + delivery_fee
    limits = [b for b in (user.default_budget, cart.max_total) if b is not None and b > 0]
    active_budget = min(limits) if limits else None
    if active_budget and total_amount > active_budget:
        warnings.append(f"Cart total ₹{total_amount} exceeds budget ₹{active_budget}.")
    return {"cart_id": cart.id, "restaurant_id": rest.id if rest else None, "restaurant_name": rest.name if rest else None, "items": out_items, "subtotal": subtotal, "delivery_fee": delivery_fee, "total_amount": total_amount, "prep_minutes": prep_min, "travel_minutes": travel_min, "estimated_eta_minutes": eta_min, "active_budget": active_budget, "effective_allergens": sorted(effective_allergens(user, cart)), "warnings": warnings}

def add_or_update_cart_item(db: Session, user: User, dish_id: str, quantity: int = 1, mode: str = "add", replace_cart: bool = False, max_total_budget: int | None = None, exclude_allergens: list[str] | None = None) -> dict:
    if mode not in {"add", "set"}:
        return {"success": False, "error": "INVALID_MODE", "message": "mode must be 'add' or 'set'."}
    if quantity < 0 or quantity > 20:
        return {"success": False, "error": "INVALID_QUANTITY", "message": "quantity must be between 0 and 20."}
    cart = get_or_create_cart(db, user)
    if max_total_budget is not None and max_total_budget > 0:
        cart.max_total = min(cart.max_total, max_total_budget) if cart.max_total else max_total_budget
    if exclude_allergens:
        cart.extra_allergens = sorted(effective_allergens(user, cart, exclude_allergens))
    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        return {"success": False, "error": "DISH_NOT_FOUND", "message": f"Dish '{dish_id}' not found."}
    rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not rest:
        return {"success": False, "error": "RESTAURANT_NOT_FOUND", "message": "Restaurant not found."}
    existing_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    existing_item = next((i for i in existing_items if i.dish_id == dish.id), None)
    if mode == "set" and quantity == 0:
        if existing_item:
            db.delete(existing_item)
            db.flush()
        if not db.query(CartItem).filter(CartItem.cart_id == cart.id).first():
            cart.restaurant_id = None
            cart.max_total = None
            cart.extra_allergens = []
        db.commit()
        return {"success": True, "cart": serialize_cart(db, user, cart)}
    err = validate_dish_for_user(dish, rest, user, cart, exclude_allergens)
    if err:
        return {"success": False, "error": err["code"], "message": err["message"]}
    if existing_items and cart.restaurant_id and cart.restaurant_id != rest.id:
        if not replace_cart:
            old_rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
            return {"success": False, "error": "DIFFERENT_RESTAURANT", "message": f"Cart already has items from '{old_rest.name if old_rest else cart.restaurant_id}'. Pass replace_cart=True to switch to '{rest.name}'."}
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        existing_items = []
        existing_item = None
    new_qty = quantity if mode == "set" else ((existing_item.quantity if existing_item else 0) + quantity)
    if new_qty <= 0 or new_qty > 20:
        return {"success": False, "error": "INVALID_QUANTITY", "message": "Resulting item quantity must be between 1 and 20."}
    sim_subtotal = sum((new_qty * dish.price if i.dish_id == dish.id else i.quantity * i.unit_price) for i in existing_items)
    if not existing_item:
        sim_subtotal += new_qty * dish.price
    _, _, _, dist_km = calculate_eta_minutes([dish.prep_time_minutes], user, rest)
    sim_total = sim_subtotal + calculate_delivery_fee(dist_km, sim_subtotal)
    cur_state = serialize_cart(db, user, cart)
    budget_err = validate_budget(sim_total, cur_state["total_amount"], user, cart.max_total)
    if budget_err:
        return {"success": False, "error": budget_err["code"], "message": budget_err["message"], "details": budget_err}
    cart.restaurant_id = rest.id
    if existing_item:
        existing_item.quantity = new_qty
        existing_item.unit_price = dish.price
    else:
        db.add(CartItem(id=f"ci_{uuid.uuid4().hex[:20]}", cart_id=cart.id, dish_id=dish.id, quantity=new_qty, unit_price=dish.price))
    db.commit()
    return {"success": True, "cart": serialize_cart(db, user, cart)}
