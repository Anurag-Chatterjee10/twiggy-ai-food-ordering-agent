from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    cuisine: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    open_hours_raw: Mapped[str | None] = mapped_column(String(32), nullable=True)
    opening_hours: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(String(64), ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    veg_type: Mapped[str] = mapped_column(String(32), nullable=False, default="veg")
    is_veg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    contains_egg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    allergens: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    allergen_data_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    prep_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
