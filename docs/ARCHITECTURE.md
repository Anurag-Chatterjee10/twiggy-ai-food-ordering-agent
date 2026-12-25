# Twiggy AI ? System Architecture

## 1. High-Level Architecture
One FastAPI backend serves the REST Commerce API, the remote Streamable HTTP MCP server (`/mcp`), and the Genie SSE agent from a **single shared service and guardrail layer** backed by Neon PostgreSQL.

```mermaid
flowchart LR
  UI[React + Vite Genie Web App] -->|REST + SSE| API[FastAPI Backend]
  EXT[Claude / Cursor / MCP Inspector] -->|Streamable HTTP + Bearer| MCP[/mcp ASGI App]
  API -->|Agent Loop + MCP Client| MCP
  API --> SVC[Shared Commerce Services & Guardrails]
  MCP --> SVC
  SVC --> DB[(Neon PostgreSQL)]
  API -->|Tool Calling| LLM[Gemini / Groq LLM]
```

## 2. Shared Service Layer & Per-User Auth
- **Opaque Bearer Tokens:** `POST /api/auth/signup`, `/login`, and `/api/eval/token` generate 32-byte random tokens stored strictly as **SHA-256 hashes** in `auth_tokens`. Passwords use **Argon2** (`pwdlib`).
- **Zero User-ID Spoofing:** Both FastAPI's `get_current_user` and `/mcp`'s `MCPBearerAuthApp` resolve `User` strictly from the Bearer token. Every cart, order, confirmation, and conversation query filters by `user_id == current_user.id`.
- **Zero-Redirect `/mcp` Mount:** `mcp_asgi_app` is mounted at `/` after FastAPI's `/api/*` routers so `POST /mcp` returns `200 OK` directly without a `307` trailing-slash redirect that strips `Authorization` headers.

## 3. Code-Level Guardrail Matrix (`app/security/guardrails.py`)
| Guardrail | Enforcement Point | Error Code |
| :--- | :--- | :--- |
| Diet Lock (`jain > veg > eggetarian > nonveg`) | Search, Menu, Cart, Preview, Place | `DIET_BLOCKED` |
| Allergen Union + Unverified Fail-Safe | Search, Menu, Cart, Preview, Place | `ALLERGEN_BLOCKED` / `ALLERGEN_UNVERIFIED` |
| Budget Ceiling (`min(default_budget, cart_budget)`) | Cart (`sim_total`), Preview, Place | `BUDGET_EXCEEDED` |
| Open Hours (IST `Asia/Kolkata` + `is_open`) | Search, Cart, Preview, Place | `RESTAURANT_CLOSED` |
| Prompt Injection Isolation | `description` omitted from all tool/API outputs + `<tool_data>` delimiters | Ignored in code |
| Single-Use Cart-Hashed Confirmation | `place_order` (`SELECT ... FOR UPDATE` + SHA-256 `cart_fingerprint`) | `CONFIRMATION_INVALID` / `USED` / `EXPIRED` / `CART_CHANGED` |
| High-Value `> ?2,000` Gate | `place_order` + Genie 2-turn `evaluate_place_gate` | `HIGH_VALUE_ACK_REQUIRED` |

## 4. Checkout Confirmation State Machine
```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> awaiting_first_approval: preview_order() succeeds
  awaiting_first_approval --> idle: add_to_cart() modifies cart / expires
  awaiting_first_approval --> placed: explicit "yes" (total <= ?2,000)
  awaiting_first_approval --> awaiting_second_approval: explicit "yes" (total > ?2,000)
  awaiting_second_approval --> placed: second explicit "yes" on next turn
  placed --> idle: reset_approval_state()
```

## 5. ETA & Order Simulator Formulas
- **Distance & Travel:** Haversine distance d (km) between user and restaurant coordinates; travel_min = max(3, ceil((d / 20.0) * 60)).
- **ETA:** max(prep_time_minutes) + travel_min (parallel kitchen prep).
- **Simulator:** elapsed_min = ((now - placed_at) / 60) * SIM_SPEED, advancing `PLACED -> ACCEPTED (0.5m) -> PREPARING (1.5m) -> OUT_FOR_DELIVERY (4.0m) -> DELIVERED (7.0m)` on demand and persisting each transition to `order_events`.

## 6. Data Model (12 PostgreSQL Tables)
- **Auth & Users:** `users` (diet, allergens JSONB, default_budget, city/coordinates) and `auth_tokens` (SHA-256 hashed bearer tokens with expiry/revocation).
- **Catalog:** `restaurants` (city, cuisine, rating, coordinates, `opening_hours` JSONB, `is_open`) and `dishes` (price, `veg_type`, `jain_friendly`, spice 0-5, normalized allergens JSONB, `allergen_data_verified`, prep time).
- **Cart & Checkout:** `carts` (one active single-restaurant cart per user), `cart_items`, and `order_confirmations` (single-use 5-minute token bound to a SHA-256 `cart_fingerprint`).
- **Orders & Tracking:** `orders`, `order_items`, and `order_events` (persisted lifecycle history).
- **Agent Memory:** `conversations` (`state_json` for conversational budget/allergens/approval state) and `conversation_messages` (turns and tool traces).

## 7. Architectural Trade-offs
- **Deterministic Python Guardrails vs. Prompt-Only Rules:** Enforcing diet, allergen, budget, open-hours, and confirmation gates in Python guarantees 0 safety violations even under prompt injection, trading minor flexibility for strict correctness.
- **Single Shared Service Layer vs. Separate MCP Service:** Serving REST, `/mcp`, and the Genie agent from one codebase prevents guardrail drift across entry points while keeping free-tier deployment simple.
- **Stateless HTTP `/mcp` vs. In-Memory Sessions:** Resolving bearer tokens per request avoids session loss on cloud restarts at the cost of a lightweight indexed DB lookup.
- **On-Demand Order Simulator vs. Background Queue:** Computing lifecycle progress from elapsed time removes the need for a separate Redis/Celery worker while still logging every transition to `order_events`.
