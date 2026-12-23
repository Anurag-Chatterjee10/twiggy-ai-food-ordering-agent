from mcp.types import ToolAnnotations

try:
    from mcp.server import MCPServer as BaseMCPServer
    from mcp.server.mcpserver import Context
    from mcp.server.mcpserver.exceptions import ToolError
    IS_MCP_V2 = True
except ImportError:
    from mcp.server.fastmcp import Context, FastMCP as BaseMCPServer
    ToolError = ValueError
    IS_MCP_V2 = False

try:
    from mcp.server.transport_security import TransportSecuritySettings
    _TRANSPORT_SECURITY = TransportSecuritySettings(enable_dns_rebinding_protection=False)
except Exception:
    _TRANSPORT_SECURITY = None

def tool_annotations(read_only: bool = False, destructive: bool = False) -> ToolAnnotations:
    if IS_MCP_V2:
        return ToolAnnotations(read_only_hint=read_only, destructive_hint=destructive)
    return ToolAnnotations(readOnlyHint=read_only, destructiveHint=destructive)

def create_mcp_and_app(name: str = "Twiggy MCP"):
    if IS_MCP_V2:
        server = BaseMCPServer(name)
        kwargs = {"streamable_http_path": "/mcp", "stateless_http": True}
        if _TRANSPORT_SECURITY is not None:
            kwargs["transport_security"] = _TRANSPORT_SECURITY
        return server, lambda: server.streamable_http_app(**kwargs)
    kwargs = {"stateless_http": True, "streamable_http_path": "/mcp"}
    if _TRANSPORT_SECURITY is not None:
        kwargs["transport_security"] = _TRANSPORT_SECURITY
    server = BaseMCPServer(name, **kwargs)
    return server, server.streamable_http_app
