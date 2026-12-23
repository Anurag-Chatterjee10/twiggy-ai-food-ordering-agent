from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Dish, Restaurant, User
from app.security.guardrails import is_restaurant_currently_open, validate_dish_for_user
from app.services.eta_service import calculate_delivery_fee, calculate_travel_minutes
from app.utils.allergen_normalizer import normalize_city

def _serialize_dish(dish: Dish, allowed: bool = True, blocked_reason: str | None = None, eta_minutes: int | None = None, delivery_fee: int | None = None) -> dict:
    payload = {"dish_id": dish.id, "restaurant_id": dish.restaurant_id, "name": dish.name, "price": dish.price, "veg_type": dish.veg_type, "is_veg": dish.is_veg, "contains_egg": dish.contains_egg, "jain_friendly": dish.jain_friendly, "spice_level": dish.spice_level, "allergens": dish.allergens or [], "prep_time_minutes": dish.prep_time_minutes, "rating": dish.rating, "allowed": allowed, "blocked_reason": blocked_reason}
    if eta_minutes is not None:
        payload["estimated_eta_minutes"] = eta_minutes
    if delivery_fee is not None:
        payload["delivery_fee"] = delivery_fee
        payload["total_with_delivery"] = dish.price + delivery_fee
    return payload

def search_restaurants(db: Session, user: User, query: str | None = None, cuisine: str | None = None, vegetarian: bool | None = None, jain: bool | None = None, max_price: int | None = None, min_rating: float | None = None, max_eta: int | None = None, min_spice: int | None = None, max_spice: int | None = None, exclude_allergens: list[str] | None = None, open_now: bool = True, city: str | None = None) -> list[dict]:
    target_city = normalize_city(city or user.city)
    q_stmt = db.query(Restaurant).filter(func.lower(Restaurant.city) == target_city.lower())
    if cuisine:
        q_stmt = q_stmt.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))
    if min_rating is not None:
        q_stmt = q_stmt.filter(Restaurant.rating >= min_rating)
    restaurants = [r for r in q_stmt.all() if (not open_now or is_restaurant_currently_open(r))]
    if not restaurants:
        return []
    all_dishes = db.query(Dish).filter(Dish.restaurant_id.in_([r.id for r in restaurants]), Dish.is_available.is_(True)).all()
    dishes_by_rest: dict[str, list[Dish]] = {}
    for d in all_dishes:
        dishes_by_rest.setdefault(d.restaurant_id, []).append(d)
    req_diet = "jain" if jain else ("veg" if vegetarian else None)
    q_lower = query.strip().lower() if query and query.strip() else None
    has_dish_filter = any(x is not None for x in (q_lower, max_price, min_spice, max_spice, max_eta, req_diet))
    results: list[tuple[int, float, int, dict]] = []
    for r in restaurants:
        dist_km, travel_min = calculate_travel_minutes(user, r)
        rest_match = bool(q_lower and (q_lower in r.name.lower() or q_lower in r.cuisine.lower()))
        safe_dishes: list[tuple[int, float, dict]] = []
        for d in dishes_by_rest.get(r.id, []):
            if validate_dish_for_user(d, r, user, extra_allergens=exclude_allergens, request_diet=req_diet) is not None:
                continue
            dish_eta = d.prep_time_minutes + travel_min
            if max_price is not None and d.price > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            if max_eta is not None and dish_eta > max_eta:
                continue
            dish_match = bool(q_lower and q_lower in d.name.lower())
            if q_lower and not (dish_match or rest_match):
                continue
            fee = calculate_delivery_fee(dist_km, d.price)
            safe_dishes.append((1 if dish_match else 0, d.rating, _serialize_dish(d, allowed=True, eta_minutes=dish_eta, delivery_fee=fee)))
        if not safe_dishes and (has_dish_filter or bool(user.allergens or exclude_allergens or user.diet != "nonveg")):
            continue
        safe_dishes.sort(key=lambda x: (-x[0], -x[1]))
        top_dishes = [item[2] for item in safe_dishes[:3]]
        est_eta = top_dishes[0]["estimated_eta_minutes"] if top_dishes else (15 + travel_min)
        match_score = 2 if any(x[0] == 1 for x in safe_dishes) else (1 if rest_match else 0)
        results.append((match_score, r.rating, est_eta, {"restaurant_id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine, "rating": r.rating, "is_open": is_restaurant_currently_open(r), "open_hours": r.open_hours_raw, "distance_km": dist_km, "travel_minutes": travel_min, "estimated_eta_minutes": est_eta, "matching_dishes": top_dishes}))
    results.sort(key=lambda x: (-x[0], -x[1], x[2]))
    return [item[3] for item in results[:5]]

def get_restaurant_menu(db: Session, user: User, restaurant_id: str, exclude_allergens: list[str] | None = None) -> dict | None:
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        return None
    dist_km, travel_min = calculate_travel_minutes(user, rest)
    dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id).order_by(Dish.id).all()
    serialized = []
    for d in dishes:
        err = validate_dish_for_user(d, rest, user, extra_allergens=exclude_allergens)
        fee = calculate_delivery_fee(dist_km, d.price)
        serialized.append(_serialize_dish(d, allowed=(err is None), blocked_reason=(err["message"] if err else None), eta_minutes=d.prep_time_minutes + travel_min, delivery_fee=fee))
    return {"restaurant_id": rest.id, "name": rest.name, "city": rest.city, "cuisine": rest.cuisine, "rating": rest.rating, "is_open": is_restaurant_currently_open(rest), "open_hours": rest.open_hours_raw, "distance_km": dist_km, "travel_minutes": travel_min, "dishes": serialized}
