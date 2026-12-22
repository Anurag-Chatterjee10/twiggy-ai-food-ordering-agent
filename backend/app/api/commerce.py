from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import CartItem, Order, User
from app.security.authentication import get_current_user
from app.services.cart_service import add_or_update_cart_item, get_or_create_cart, serialize_cart
from app.services.order_service import cancel_order, place_order, preview_order, serialize_order, track_order
from app.services.restaurant_service import get_restaurant_menu, search_restaurants

router = APIRouter(tags=["commerce"])

class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=0, le=20)
    mode: str = "add"
    replace_cart: bool = False
    max_total_budget: int | None = None
    exclude_allergens: list[str] | None = None

class PatchCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=20)

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    acknowledge_high_value: bool = False

@router.get("/api/restaurants")
def list_restaurants(query: str | None = None, cuisine: str | None = None, vegetarian: bool | None = None, jain: bool | None = None, max_price: int | None = None, min_rating: float | None = None, max_eta: int | None = None, min_spice: int | None = None, max_spice: int | None = None, exclude_allergens: list[str] | None = Query(default=None), open_now: bool = True, city: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"restaurants": search_restaurants(db, user, query=query, cuisine=cuisine, vegetarian=vegetarian, jain=jain, max_price=max_price, min_rating=min_rating, max_eta=max_eta, min_spice=min_spice, max_spice=max_spice, exclude_allergens=exclude_allergens, open_now=open_now, city=city)}

@router.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(restaurant_id: str, exclude_allergens: list[str] | None = Query(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    menu = get_restaurant_menu(db, user, restaurant_id, exclude_allergens=exclude_allergens)
    if not menu:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return menu

@router.get("/api/cart")
def view_user_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_cart(db, user, get_or_create_cart(db, user))

@router.post("/api/cart/items")
def add_cart_item(payload: AddCartItemRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = add_or_update_cart_item(db, user, payload.dish_id, payload.quantity, payload.mode, payload.replace_cart, payload.max_total_budget, payload.exclude_allergens)
    if not res["success"]:
        raise HTTPException(status_code=400, detail=res)
    return res["cart"]

@router.patch("/api/cart/items/{item_id}")
def patch_cart_item(item_id: str, payload: PatchCartItemRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = get_or_create_cart(db, user)
    ci = db.query(CartItem).filter(CartItem.id == item_id, CartItem.cart_id == cart.id).first()
    if not ci:
        raise HTTPException(status_code=404, detail="Cart item not found")
    res = add_or_update_cart_item(db, user, ci.dish_id, payload.quantity, mode="set")
    if not res["success"]:
        raise HTTPException(status_code=400, detail=res)
    return res["cart"]

@router.delete("/api/cart/items/{item_id}")
def delete_cart_item(item_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = get_or_create_cart(db, user)
    ci = db.query(CartItem).filter(CartItem.id == item_id, CartItem.cart_id == cart.id).first()
    if not ci:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return add_or_update_cart_item(db, user, ci.dish_id, 0, mode="set")["cart"]

@router.post("/api/orders/preview")
def create_order_preview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = preview_order(db, user)
    if not res["success"]:
        raise HTTPException(status_code=400, detail=res)
    return res

@router.post("/api/orders")
def submit_order(payload: PlaceOrderRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = place_order(db, user, payload.confirmation_id, payload.acknowledge_high_value)
    if not res["success"]:
        raise HTTPException(status_code=400, detail=res)
    return res["order"]

@router.get("/api/orders")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.placed_at.desc()).all()
    return {"orders": [serialize_order(db, o) for o in orders]}

@router.get("/api/orders/{order_id}")
def get_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = track_order(db, user, order_id)
    if not res["success"]:
        raise HTTPException(status_code=404, detail=res)
    return res["order"]

@router.post("/api/orders/{order_id}/cancel")
def cancel_user_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = cancel_order(db, user, order_id)
    if not res["success"]:
        raise HTTPException(status_code=400, detail=res)
    return res["order"]
