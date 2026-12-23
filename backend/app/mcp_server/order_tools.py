from app.database import SessionLocal
from app.mcp_server.compat import Context, ToolError, tool_annotations
from app.services import order_service

def register_order_tools(mcp, get_user_fn):
    @mcp.tool(name="preview_order")
    def preview_order(ctx: Context) -> dict:
        """Validate the cart and generate a single-use 5-minute confirmation_id required before place_order."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            res = order_service.preview_order(db, user)
            if not res["success"]:
                raise ToolError(f"{res['error']}: {res['message']}")
            return res

    @mcp.tool(name="place_order", annotations=tool_annotations(destructive=True))
    def place_order(ctx: Context, confirmation_id: str, acknowledge_high_value: bool = False) -> dict:
        """Place an order using a valid confirmation_id from preview_order."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            res = order_service.place_order(db, user, confirmation_id, acknowledge_high_value)
            if not res["success"]:
                raise ToolError(f"{res['error']}: {res['message']}")
            return res["order"]

    @mcp.tool(name="track_order", annotations=tool_annotations(read_only=True))
    def track_order(ctx: Context, order_id: str | None = None) -> dict:
        """Track an order's live status (defaults to the user's most recent order)."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            res = order_service.track_order(db, user, order_id)
            if not res["success"]:
                raise ToolError(f"{res['error']}: {res['message']}")
            return res["order"]

    @mcp.tool(name="cancel_order", annotations=tool_annotations(destructive=True))
    def cancel_order(ctx: Context, order_id: str) -> dict:
        """Cancel an order if it belongs to the user and is still PLACED or ACCEPTED."""
        with SessionLocal() as db:
            user = get_user_fn(ctx, db)
            res = order_service.cancel_order(db, user, order_id)
            if not res["success"]:
                raise ToolError(f"{res['error']}: {res['message']}")
            return res["order"]
