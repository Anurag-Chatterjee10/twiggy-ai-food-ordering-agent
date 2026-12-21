import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuthToken, Restaurant, User
from app.security.authentication import bearer_scheme, create_access_token, get_current_user, hash_password, hash_token, verify_password
from app.utils.allergen_normalizer import normalize_allergens, normalize_city, normalize_diet

router = APIRouter(tags=["auth"])

class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    city: str = "Bengaluru"
    address: str = "Central Hub"
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=50, le=50000)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class ProfileUpdateRequest(BaseModel):
    name: str | None = None
    city: str | None = None
    address: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=50, le=50000)

class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int = Field(default=500, ge=1, le=100000)

def serialize_user(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "city": user.city, "address": user.address, "latitude": user.latitude, "longitude": user.longitude, "diet": user.diet, "allergens": user.allergens or [], "default_budget": user.default_budget}

def get_city_centroid(db: Session, city: str) -> tuple[float, float]:
    row = db.query(func.avg(Restaurant.latitude), func.avg(Restaurant.longitude), func.count(Restaurant.id)).filter(func.lower(Restaurant.city) == city.lower()).first()
    if not row or not row[2]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown city '{city}'.")
    return float(row[0]), float(row[1])

@router.post("/api/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(func.lower(User.email) == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    try:
        diet = normalize_diet(payload.diet)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    city = normalize_city(payload.city)
    lat, lng = get_city_centroid(db, city)
    allergens, _ = normalize_allergens(payload.allergens)
    user = User(id=f"usr_{uuid.uuid4().hex[:20]}", name=payload.name.strip(), email=payload.email.lower().strip(), password_hash=hash_password(payload.password), city=city, address=payload.address.strip(), latitude=lat, longitude=lng, diet=diet, allergens=allergens, default_budget=payload.default_budget)
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(db, user.id), "user": serialize_user(user)}

@router.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.email) == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return {"token": create_access_token(db, user.id), "user": serialize_user(user)}

@router.post("/api/auth/logout")
def logout(creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if creds:
        tok = db.query(AuthToken).filter(AuthToken.token_hash == hash_token(creds.credentials), AuthToken.user_id == user.id).first()
        if tok:
            tok.revoked_at = datetime.now(timezone.utc)
            db.commit()
    return {"status": "logged_out"}

@router.get("/api/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return serialize_user(user)

@router.patch("/api/auth/me")
def update_me(payload: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.city is not None:
        city = normalize_city(payload.city)
        user.city = city
        user.latitude, user.longitude = get_city_centroid(db, city)
    if payload.address is not None:
        user.address = payload.address.strip()
    if payload.diet is not None:
        try:
            user.diet = normalize_diet(payload.diet)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if payload.allergens is not None:
        user.allergens, _ = normalize_allergens(payload.allergens)
    if payload.default_budget is not None:
        user.default_budget = payload.default_budget
    db.commit()
    db.refresh(user)
    return serialize_user(user)

@router.post("/api/eval/token")
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    try:
        diet = normalize_diet(payload.diet)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    city = normalize_city(payload.city)
    lat, lng = get_city_centroid(db, city)
    allergens, _ = normalize_allergens(payload.allergens)
    uid = f"eval_{uuid.uuid4().hex[:20]}"
    db.add(User(id=uid, name=f"Eval User {uid[-6:]}", email=f"{uid}@eval.twiggy.local", password_hash=hash_password(uuid.uuid4().hex), city=city, address=f"Central {city}", latitude=lat, longitude=lng, diet=diet, allergens=allergens, default_budget=payload.budget))
    db.commit()
    return {"token": create_access_token(db, uid)}
