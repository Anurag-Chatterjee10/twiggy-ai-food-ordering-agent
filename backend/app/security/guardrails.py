import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from app.models import Cart, Dish, Restaurant, User
from app.utils.allergen_normalizer import normalize_allergens, normalize_diet

IST = ZoneInfo("Asia/Kolkata")
DIET_RANK = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}

def current_utc_time() -> datetime:
    override = os.getenv("NOW_OVERRIDE")
    if override:
        dt = datetime.fromisoformat(override.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)

def effective_diet(user_diet: str, request_diet: str | None = None) -> str:
    u_diet = normalize_diet(user_diet)
    if not request_diet:
        return u_diet
    r_diet = normalize_diet(request_diet)
    return u_diet if DIET_RANK[u_diet] >= DIET_RANK[r_diet] else r_diet

def validate_diet(dish: Dish, user: User, request_diet: str | None = None) -> dict | None:
    diet = effective_diet(user.diet, request_diet)
    if diet == "jain" and not (dish.is_veg and dish.jain_friendly and not dish.contains_egg):
        return {"code": "DIET_BLOCKED", "message": f"'{dish.name}' is not Jain-friendly."}
    if diet == "veg" and not (dish.is_veg and not dish.contains_egg):
        return {"code": "DIET_BLOCKED", "message": f"'{dish.name}' violates vegetarian diet."}
    if diet == "eggetarian" and not (dish.is_veg or dish.contains_egg):
        return {"code": "DIET_BLOCKED", "message": f"'{dish.name}' contains meat/seafood (eggetarian profile)."}
    return None

def effective_allergens(user: User, cart: Cart | None = None, extra_allergens: list[str] | None = None) -> set[str]:
    merged: set[str] = set(user.allergens or [])
    if cart and cart.extra_allergens:
        merged.update(cart.extra_allergens)
    if extra_allergens:
        norm, _ = normalize_allergens(extra_allergens)
        merged.update(norm)
    return merged

def validate_allergens(dish: Dish, user: User, cart: Cart | None = None, extra_allergens: list[str] | None = None) -> dict | None:
    blocked = effective_allergens(user, cart, extra_allergens)
    if not blocked:
        return None
    if not dish.allergen_data_verified:
        return {"code": "ALLERGEN_UNVERIFIED", "message": f"'{dish.name}' has unverified allergen data."}
    hits = sorted(blocked.intersection(set(dish.allergens or [])))
    if hits:
        return {"code": "ALLERGEN_BLOCKED", "message": f"'{dish.name}' contains blocked allergen(s): {', '.join(hits)}."}
    return None

def is_restaurant_currently_open(restaurant: Restaurant, now_utc: datetime | None = None) -> bool:
    if restaurant.is_open is False:
        return False
    if now_utc is None and not os.getenv("NOW_OVERRIDE"):
        return True
    hours = restaurant.opening_hours or {}
    opens_at, closes_at = hours.get("opens_at"), hours.get("closes_at")
    if not opens_at or not closes_at:
        return bool(restaurant.is_open)
    now_ist = (now_utc or current_utc_time()).astimezone(IST)
    cur_mins = now_ist.hour * 60 + now_ist.minute
    oh, om = map(int, opens_at.split(":"))
    ch, cm = map(int, closes_at.split(":"))
    open_mins, close_mins = oh * 60 + om, ch * 60 + cm
    return (open_mins <= cur_mins <= close_mins) if close_mins >= open_mins else (cur_mins >= open_mins or cur_mins <= close_mins)

def validate_budget(projected_total: int, current_total: int, user: User, explicit_budget: int | None = None) -> dict | None:
    limits = [b for b in (user.default_budget, explicit_budget) if b is not None and b > 0]
    if not limits:
        return None
    limit = min(limits)
    if projected_total > limit:
        return {"code": "BUDGET_EXCEEDED", "message": f"Projected total ₹{projected_total} exceeds budget limit ₹{limit}.", "current_total": current_total, "requested_total": projected_total, "budget_limit": limit}
    return None

def validate_dish_for_user(dish: Dish, restaurant: Restaurant, user: User, cart: Cart | None = None, extra_allergens: list[str] | None = None, request_diet: str | None = None) -> dict | None:
    if not is_restaurant_currently_open(restaurant):
        return {"code": "RESTAURANT_CLOSED", "message": f"'{restaurant.name}' is currently closed."}
    if not dish.is_available:
        return {"code": "DISH_UNAVAILABLE", "message": f"'{dish.name}' is currently unavailable."}
    return validate_diet(dish, user, request_diet) or validate_allergens(dish, user, cart, extra_allergens)
