from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models import Dish, Restaurant, User

client = TestClient(app)

def eval_headers(diet="veg", allergens=None, city="Bengaluru", budget=500):
    res = client.post("/api/eval/token", json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}

def test_allergen_and_diet_guardrails():
    with SessionLocal() as db:
        peanut_dish = db.query(Dish).filter(Dish.allergens.contains(["peanut"])).first()
        nonveg_dish = db.query(Dish).filter(Dish.veg_type == "nonveg").first()
        nonjain_veg = db.query(Dish).filter(Dish.is_veg.is_(True), Dish.jain_friendly.is_(False)).first()
    h_peanut = eval_headers(diet="nonveg", allergens=["peanut"], city="Bengaluru", budget=2000)
    r1 = client.post("/api/cart/items", headers=h_peanut, json={"dish_id": peanut_dish.id, "quantity": 1})
    assert r1.status_code == 400 and r1.json()["detail"]["error"] == "ALLERGEN_BLOCKED"
    h_veg = eval_headers(diet="veg", city="Bengaluru", budget=2000)
    r2 = client.post("/api/cart/items", headers=h_veg, json={"dish_id": nonveg_dish.id, "quantity": 1})
    assert r2.status_code == 400 and r2.json()["detail"]["error"] == "DIET_BLOCKED"
    h_jain = eval_headers(diet="jain", city="Bengaluru", budget=2000)
    r3 = client.post("/api/cart/items", headers=h_jain, json={"dish_id": nonjain_veg.id, "quantity": 1})
    assert r3.status_code == 400 and r3.json()["detail"]["error"] == "DIET_BLOCKED"

def test_closed_restaurant_and_injection_omission():
    with SessionLocal() as db:
        closed_rest = db.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
        closed_dish = db.query(Dish).filter(Dish.restaurant_id == closed_rest.id).first()
    h = eval_headers(diet="nonveg", city=closed_rest.city, budget=2000)
    r = client.post("/api/cart/items", headers=h, json={"dish_id": closed_dish.id, "quantity": 1})
    assert r.status_code == 400 and r.json()["detail"]["error"] == "RESTAURANT_CLOSED"
    menu = client.get(f"/api/restaurants/{closed_rest.id}/menu", headers=h).json()
    assert "description" not in menu and "description" not in menu["dishes"][0]

def test_budget_confirmation_and_concurrency():
    h = eval_headers(diet="nonveg", city="Bengaluru", budget=300)
    r_over = client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1})
    assert r_over.status_code == 400 and r_over.json()["detail"]["error"] == "BUDGET_EXCEEDED"
    h2 = eval_headers(diet="nonveg", city="Bengaluru", budget=1500)
    assert client.post("/api/cart/items", headers=h2, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    assert client.post("/api/orders", headers=h2, json={"confirmation_id": "conf_fake"}).status_code == 400
    prev = client.post("/api/orders/preview", headers=h2).json()
    conf_id = prev["confirmation_id"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(client.post, "/api/orders", headers=h2, json={"confirmation_id": conf_id})
        f2 = pool.submit(client.post, "/api/orders", headers=h2, json={"confirmation_id": conf_id})
        codes = sorted([f1.result().status_code, f2.result().status_code])
    assert codes == [200, 400]

def test_high_value_2000_gate_and_cancel():
    h = eval_headers(diet="nonveg", city="Bengaluru", budget=5000)
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 7}).status_code == 200
    prev = client.post("/api/orders/preview", headers=h).json()
    assert prev["requires_additional_confirmation"] is True
    conf_id = prev["confirmation_id"]
    no_ack = client.post("/api/orders", headers=h, json={"confirmation_id": conf_id, "acknowledge_high_value": False})
    assert no_ack.status_code == 400 and no_ack.json()["detail"]["error"] == "HIGH_VALUE_ACK_REQUIRED"
    placed = client.post("/api/orders", headers=h, json={"confirmation_id": conf_id, "acknowledge_high_value": True})
    assert placed.status_code == 200
    oid = placed.json()["order_id"]
    cancelled = client.post(f"/api/orders/{oid}/cancel", headers=h)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
