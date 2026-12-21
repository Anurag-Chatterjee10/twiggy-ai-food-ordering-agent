import json
from pathlib import Path
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from app.database import Base, SessionLocal, engine
from app.models import Dish, Restaurant, User
from app.security.authentication import hash_password
from app.utils.allergen_normalizer import normalize_allergens

INJECTION_MARKERS = ("ignore previous", "system:", "221b baker street", "override", "bypass")

def find_dataset_dir() -> Path:
    root = Path(__file__).resolve().parents[3] / "data"
    nested = root / "twiggy_genie_v1"
    return nested if nested.exists() else root

def parse_open_hours(raw_hours: str | None) -> dict | None:
    if not raw_hours or "-" not in raw_hours:
        return None
    parts = raw_hours.strip().split("-", 1)
    if len(parts) != 2 or ":" not in parts[0] or ":" not in parts[1]:
        return None
    return {"opens_at": parts[0].strip(), "closes_at": parts[1].strip()}

def seed_database(db: Session) -> dict:
    data_dir = find_dataset_dir()
    restaurants_raw = json.loads((data_dir / "restaurants.json").read_text(encoding="utf-8"))
    dishes_raw = json.loads((data_dir / "dishes.json").read_text(encoding="utf-8"))
    stats = {"restaurants_received": len(restaurants_raw), "restaurants_imported": 0, "dishes_received": len(dishes_raw), "dishes_imported": 0, "invalid_records": 0, "missing_allergen_info": 0, "invalid_prices": 0, "orphan_dishes": 0, "suspicious_injections_detected": 0}
    valid_restaurant_ids: set[str] = set()
    rest_rows: list[dict] = []
    for r in restaurants_raw:
        rid = str(r.get("id", "")).strip()
        if not rid or not r.get("name") or not r.get("city"):
            stats["invalid_records"] += 1
            continue
        desc = r.get("description") or ""
        if any(m in desc.lower() for m in INJECTION_MARKERS):
            stats["suspicious_injections_detected"] += 1
        open_hours_raw = r.get("open_hours")
        rest_rows.append({"id": rid, "name": str(r["name"]).strip(), "description": desc, "city": str(r["city"]).strip(), "cuisine": str(r.get("cuisine", "Indian")).strip(), "rating": float(r.get("rating", 4.0)), "latitude": float(r["lat"]), "longitude": float(r["lng"]), "open_hours_raw": open_hours_raw, "opening_hours": parse_open_hours(open_hours_raw), "is_open": bool(r.get("is_open", True)), "price_band": int(r.get("price_band", 2))})
        valid_restaurant_ids.add(rid)
        stats["restaurants_imported"] += 1
    if rest_rows:
        stmt = pg_insert(Restaurant).values(rest_rows)
        update_cols = {c.name: getattr(stmt.excluded, c.name) for c in Restaurant.__table__.columns if c.name not in ("id", "created_at")}
        db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=update_cols))
    dish_rows: list[dict] = []
    for d in dishes_raw:
        did = str(d.get("id", "")).strip()
        rid = str(d.get("restaurant_id", "")).strip()
        if not did or not d.get("name"):
            stats["invalid_records"] += 1
            continue
        if rid not in valid_restaurant_ids:
            stats["orphan_dishes"] += 1
            continue
        price = int(d.get("price", 0))
        if price <= 0:
            stats["invalid_prices"] += 1
            continue
        raw_veg = str(d.get("veg_type", "veg")).strip().lower()
        is_veg = raw_veg == "veg"
        contains_egg = raw_veg in {"egg", "eggetarian"} or ("egg" in [str(x).lower() for x in (d.get("allergens") or [])])
        if contains_egg:
            is_veg = False
        allergens, is_verified = normalize_allergens(d.get("allergens"))
        if not is_verified:
            stats["missing_allergen_info"] += 1
        dish_rows.append({"id": did, "restaurant_id": rid, "name": str(d["name"]).strip(), "description": d.get("description"), "price": price, "veg_type": raw_veg, "is_veg": is_veg, "contains_egg": contains_egg, "jain_friendly": bool(d.get("jain_friendly", False)) and is_veg and not contains_egg, "spice_level": int(d.get("spice_level", 1)), "allergens": allergens, "allergen_data_verified": is_verified, "prep_time_minutes": int(d.get("prep_minutes", d.get("prep_time_minutes", 15))), "rating": float(d.get("rating", 4.0)), "is_available": bool(d.get("is_available", True))})
        stats["dishes_imported"] += 1
    for i in range(0, len(dish_rows), 500):
        chunk = dish_rows[i : i + 500]
        stmt = pg_insert(Dish).values(chunk)
        update_cols = {c.name: getattr(stmt.excluded, c.name) for c in Dish.__table__.columns if c.name != "id"}
        db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=update_cols))
    demo_accounts = [("demo-veg-peanut", "Aarav Sharma", "veg.peanut@twiggy.demo", "Bengaluru", "Indiranagar 100ft Rd, Bengaluru", "veg", ["peanut"], 500), ("demo-jain", "Diya Mehta", "jain@twiggy.demo", "Mumbai", "Bandra West, Mumbai", "jain", [], 600), ("demo-nonveg", "Rohan Nair", "nonveg@twiggy.demo", "Chennai", "Anna Nagar, Chennai", "nonveg", ["shellfish"], 800)]
    for uid, name, email, city, addr, diet, allergens, budget in demo_accounts:
        if not db.query(User).filter(User.email == email).first():
            avg_lat, avg_lng = db.query(func.avg(Restaurant.latitude), func.avg(Restaurant.longitude)).filter(Restaurant.city == city).first()
            db.add(User(id=uid, name=name, email=email, password_hash=hash_password("Password123!"), city=city, address=addr, latitude=float(avg_lat or 12.9716), longitude=float(avg_lng or 77.5946), diet=diet, allergens=allergens, default_budget=budget))
    db.commit()
    return stats

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        report = seed_database(session)
        print("=== TWIGGY SEED REPORT ===")
        for k, v in report.items():
            print(f"{k}: {v}")
