import uuid
from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models import User

client = TestClient(app)

def cleanup_email(email: str):
    with SessionLocal() as db:
        db.query(User).filter(User.email == email).delete()
        db.commit()

def test_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "healthy", "database": "connected"}

def test_signup_login_logout_flow():
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    try:
        signup_res = client.post("/api/auth/signup", json={"name": "Test User", "email": email, "password": "StrongPassword123", "city": "Bengaluru", "address": "HSR Layout", "diet": "veg", "allergens": ["groundnut"], "default_budget": 450})
        assert signup_res.status_code == 201
        token = signup_res.json()["token"]
        assert signup_res.json()["user"]["allergens"] == ["peanut"]
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    finally:
        cleanup_email(email)

def test_eval_token_and_normalization():
    res = client.post("/api/eval/token", json={"diet": "non-veg", "allergens": ["groundnut", "shellfish"], "city": "Bangalore", "budget": 300})
    assert res.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {res.json()['token']}"})
    assert me.status_code == 200
    profile = me.json()
    assert profile["diet"] == "nonveg"
    assert profile["city"] == "Bengaluru"
    assert profile["allergens"] == ["peanut", "shellfish"]
    assert profile["default_budget"] == 300
    cleanup_email(profile["email"])

def test_rejects_missing_or_invalid_token():
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid_token_123"}).status_code == 401
