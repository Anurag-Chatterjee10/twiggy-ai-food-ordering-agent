"""Tests for new user account creation, profile normalization, and login."""
import uuid
from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models import User

client = TestClient(app)


def _cleanup_user(email: str) -> None:
    with SessionLocal() as db:
        db.query(User).filter(User.email == email).delete()
        db.commit()


def test_create_new_account_duplicate_guard_and_login():
    email = f"new_user_{uuid.uuid4().hex[:10]}@example.com"
    payload = {
        "name": "Anurag Test",
        "email": email,
        "password": "Password123!",
        "city": "Bengaluru",
        "address": "Indiranagar, Bengaluru",
        "diet": "nonveg",
        "allergens": ["groundnut"],
        "default_budget": 500,
    }
    try:
        res = client.post("/api/auth/signup", json=payload)
        assert res.status_code == 201, res.text
        data = res.json()
        assert data["token"]
        assert data["user"]["email"] == email
        assert data["user"]["allergens"] == ["peanut"]
        assert data["user"]["default_budget"] == 500

        dup = client.post("/api/auth/signup", json=payload)
        assert dup.status_code == 409

        login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        assert login.status_code == 200
        assert login.json()["token"]
    finally:
        _cleanup_user(email)


def test_account_creation_rejects_short_password_and_unknown_city():
    short_pw = client.post(
        "/api/auth/signup",
        json={
            "name": "Short Pass",
            "email": f"short_{uuid.uuid4().hex[:8]}@example.com",
            "password": "123",
            "city": "Bengaluru",
            "diet": "veg",
        },
    )
    assert short_pw.status_code == 422

    bad_city = client.post(
        "/api/auth/signup",
        json={
            "name": "Unknown City",
            "email": f"city_{uuid.uuid4().hex[:8]}@example.com",
            "password": "Password123!",
            "city": "Atlantis",
            "diet": "veg",
        },
    )
    assert bad_city.status_code == 400
