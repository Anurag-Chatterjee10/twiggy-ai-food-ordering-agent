from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.datastructures import Headers
from app.database import SessionLocal
from app.mcp_server.catalog_tools import register_catalog_tools
from app.mcp_server.compat import Context, ToolError, create_mcp_and_app
from app.mcp_server.order_tools import register_order_tools
from app.models import User
from app.security.authentication import resolve_user_from_token

mcp, _build_http_app = create_mcp_and_app("Twiggy MCP")

def _get_user(ctx: Context, db: Session) -> User:
    req = getattr(getattr(ctx, "request_context", None), "request", None)
    user_id = getattr(getattr(req, "state", None), "user_id", None)
    if user_id:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            return user
    headers = getattr(ctx, "headers", None) or (req.headers if req else {})
    auth_header = headers.get("authorization") or headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        user = resolve_user_from_token(db, auth_header[7:].strip())
        if user:
            return user
    raise ToolError("UNAUTHORIZED: Invalid or missing bearer token.")

register_catalog_tools(mcp, _get_user)
register_order_tools(mcp, _get_user)
_raw_mcp_app = _build_http_app()

class MCPBearerAuthApp:
    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").startswith("/mcp"):
            auth = Headers(scope=scope).get("authorization", "")
            if not auth.lower().startswith("bearer "):
                await JSONResponse(status_code=401, content={"detail": "Missing bearer token"})(scope, receive, send)
                return
            with SessionLocal() as db:
                user = resolve_user_from_token(db, auth[7:].strip())
            if not user:
                await JSONResponse(status_code=401, content={"detail": "Invalid or expired bearer token"})(scope, receive, send)
                return
            scope.setdefault("state", {})["user_id"] = user.id
        await self.asgi_app(scope, receive, send)

mcp_asgi_app = MCPBearerAuthApp(_raw_mcp_app)
