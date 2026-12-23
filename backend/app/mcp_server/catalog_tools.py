from app.database import SessionLocal
from app.mcp_server.compat import Context, ToolError, tool_annotations
from app.services import cart_service, restaurant_service

def register_catalog_tools(mcp, get_user_fn):
    @mcp.tool(name="search_restaurants", annotations=tool_annotations(read_only=True))
    def search_restaurants(ctx: Context, query: str | None = None, cuisine: str | None = None, vegetarian: bool | None = None, jain: bool | None = None, max_price: int | None = None, min_rating: float | None = None, max_eta: int | None = None, min_spice: int | None = None, max_spice: int | None = None, exclude_allergens: list[str] | None = None, city: str | None = None) -> dict:
        """Search open restaurants and safe matching dishes in the user's city."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            rows = restaurant_service.search_restaurants(db, user, query=query, cuisine=cuisine, vegetarian=vegetarian, jain=jain, max_price=max_price, min_rating=min_rating, max_eta=max_eta, min_spice=min_spice, max_spice=max_spice, exclude_allergens=exclude_allergens, open_now=True, city=city)
            return {"restaurants": rows, "count": len(rows)}

    @mcp.tool(name="get_menu", annotations=tool_annotations(read_only=True))
    def get_menu(ctx: Context, restaurant_id: str, exclude_allergens: list[str] | None = None) -> dict:
        """Get a restaurant's menu with per-dish diet/allergen safety flags."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            menu = restaurant_service.get_restaurant_menu(db, user, restaurant_id, exclude_allergens=exclude_allergens)
            if not menu:
                raise ToolError(f"RESTAURANT_NOT_FOUND: Restaurant '{restaurant_id}' does not exist.")
            return menu

    @mcp.tool(name="add_to_cart")
    def add_to_cart(ctx: Context, dish_id: str, quantity: int = 1, mode: str = "add", replace_cart: bool = False, max_total_budget: int | None = None, exclude_allergens: list[str] | None = None) -> dict:
        """Add or update a dish in the user's cart. Use mode='set' and quantity=0 to remove."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            res = cart_service.add_or_update_cart_item(db, user, dish_id, quantity, mode, replace_cart, max_total_budget, exclude_allergens)
            if not res["success"]:
                raise ToolError(f"{res['error']}: {res['message']}")
            return res["cart"]

    @mcp.tool(name="view_cart", annotations=tool_annotations(read_only=True))
    def view_cart(ctx: Context) -> dict:
        """View the user's current cart, pricing breakdown, ETA, and warnings."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            return cart_service.serialize_cart(db, user, cart_service.get_or_create_cart(db, user))
