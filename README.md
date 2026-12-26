# Twiggy AI - Commerce API, Remote MCP Server & Genie Ordering Agent

Twiggy is a full-stack AI food-ordering platform built for **India AI Open (Round 2)**:
- **Twiggy Commerce API** (`FastAPI` + `Neon PostgreSQL`): Auth, user profiles, 120 restaurants, 3,000 dishes, Haversine ETA, DB-backed carts, atomic checkout, and a live order simulator.
- **Remote Streamable HTTP MCP Server** (`/mcp`): Per-user Bearer authentication exposing all 8 required tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **Genie Web App** (`React + Vite + Tailwind CSS`): Streaming SSE chat over the same `/mcp` tools, collapsible tool traces, live DB-synced cart, real-time SSE order tracker, Hinglish support, and Web Speech voice ordering.

## Live URLs
- **Genie Web App (Vercel):** `https://twiggy-ai-food-ordering-agent.vercel.app`
- **Backend API & MCP Endpoint (Render):** `https://twiggy-ai-backend.onrender.com` (MCP at `/mcp`, Health at `/api/health`)

## Local Setup

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1 | Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Fill in DATABASE_URL, SECRET_KEY, LLM_API_KEY
python -m app.data.seed_data
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
cp .env.example .env   # VITE_API_URL=http://localhost:8000
npm run dev
```

## Environment Variables (`backend/.env.example`)
| Variable | Purpose |
| :--- | :--- |
| `DATABASE_URL` | Neon PostgreSQL connection string (`postgresql+psycopg://...sslmode=require`) |
| `SECRET_KEY` | Random 32+ char backend secret |
| `LLM_PROVIDER` | `gemini` (default) or `groq` |
| `LLM_API_KEY` | Google AI Studio or Groq API key |
| `LLM_MODEL` | `gemini-3.1-flash-lite` (with automatic fallback) |
| `FRONTEND_URL` | Allowed CORS origin (`http://localhost:5173` or Vercel URL) |
| `APP_URL` | Backend base URL |
| `SIM_SPEED` | Order simulator speed multiplier (`1` default, `5` for live demos) |

## Dataset Seed Report (`python -m app.data.seed_data`)
Idempotent PostgreSQL bulk upsert (`ON CONFLICT DO UPDATE`  running twice creates 0 duplicates):
- **Restaurants received / imported:** `120 / 120` (Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai)
- **Dishes received / imported:** `3,000 / 3,000`
- **Invalid / orphan / missing-allergen records:** `0 / 0 / 0`
- **Prompt injections detected & isolated:** `3` (omitted from all API & MCP tool responses)

## Demo Test Accounts (Password: `Password123!`)
| Persona | Email | Profile |
| :--- | :--- | :--- |
| Aarav Sharma | `veg.peanut@twiggy.demo` | Bengaluru | Veg | No `peanut` | Budget Rs.500 |
| Diya Mehta | `jain@twiggy.demo` | Mumbai | Jain |. Budget Rs.600 |
| Rohan Nair | `nonveg@twiggy.demo` | Chennai  Non-Veg | No `shellfish` | Budget Rs.800 |

## Getting a Test Bearer Token & Connecting via MCP

### 1. Generate an Isolated Eval Token
```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Returns `{"token": "..."}`. Use `Authorization: Bearer <token>` on `/mcp`.

### 2. MCP Inspector / Claude Desktop (`mcp-remote`)
- **MCP Inspector:** Run `npx @modelcontextprotocol/inspector`, pick **Streamable HTTP**, enter `http://localhost:8000/mcp` (or your deployed `/mcp` URL), and add header `Authorization: Bearer <token>`.
- **Claude Desktop (`claude_desktop_config.json`):**
```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://twiggy-ai-backend.onrender.com/mcp", "--header", "Authorization: Bearer <token>"]
    }
  }
}
```

## Feature Checklist
- **Mandatory (M1?M6):** Auth & Profiles (`M1`), Commerce API & Simulator (`M2`), Streamable HTTP `/mcp` with 8 typed tools (`M3`), Multi-turn Genie Agent (`M4`), Code-level Guardrails (`M5`), Automated 25-intent Evals (`M6`)  **All Complete**.
- **Good to Have (G1?G3):** SSE streaming with collapsible tool traces (`G1`), Past-order preference memory (`G2`), Live SSE order status tracker (`G3`)  **All Complete**.
- **Bonus (Live):** Hinglish ordering & confirmation (`haan`, `kar do`, `teekha`) + Web Speech API voice input & readout (`en-IN`) + Live Weather & IST Time-of-Day suggestions (Open-Meteo).

## Automated Evaluation Results (`python -m evaluations.run_evals --limit 25`)
Evaluated with an independent PostgreSQL violation checker (`evaluations/metrics.py`, `temperature=0`, fixed `NOW_OVERRIDE`):

| Metric | Baseline (Run 1) | After Fix (Final) |
| :--- | :--- | :--- |
| **Task Success Rate** | 16 / 25 (64.0%) | **24 / 25 (96.0%)** |
| **Constraint Violations** | 0 | **0** |
| **Avg Tool Calls / Intent** | 4.20 | **2.92** |
| **Median / p95 Latency** | 14,906 ms / 75,671 ms | **29,155 ms / 55,311 ms** |
| **Total Tokens (In / Out)** | 453,143 / 4,776 | **292,262 / 4,610** |
| **Estimated Cost (25 intents)** | $0.03542 | **$0.02330** |

### Documented Eval Failure & Code Fix
- **Failure (Intents `#01, #08, #13, #14, #16, #21, #22`):** On Turn 2 (`"yes"`), `build_system_prompt()` did not surface `pending_confirmation_id`, so Genie called `preview_order` again. That overwrote `preview_turn = current_turn`, causing `evaluate_place_gate()` to block `place_order` with `PREVIEW_REQUIRED_FIRST` and loop until `MAX_TOOL_STEPS = 8`. Additionally, `search_restaurants` omitted `total_with_delivery`, causing budget retries on `#20`.
- **Fix:** Preserved `preview_turn` on unchanged re-previews in `app/agent/confirmation.py`, surfaced `pending_confirmation_id` + live cart summary in `app/agent/prompts.py`, and exposed `delivery_fee` + `total_with_delivery` in `app/services/restaurant_service.py`. Task success jumped from **64.0% -> 96.0%** with **0 violations** (the single remaining miss, `#15`, is an honest refusal because Delhi has no Chicken Biryani in the catalog).

## Known Limitations & Trust Boundaries
- **External MCP Clients (`acknowledge_high_value`):** Inside Genie, a server-side two-turn state machine enforces two explicit human `"yes"` replies for orders `> 2,000`. External MCP clients (Claude Desktop, eval harnesses) pass `acknowledge_high_value: true` programmatically as a protocol acknowledgement and are responsible for obtaining human consent first.
- **Free-Tier Cold Starts:** Neon Postgres scales to zero after 5 min idle (mitigated via `pool_pre_ping=True`, `pool_recycle=180`, and TCP keepalives).

## AI Usage Log
- **AI Tools Used:** Gemini (design discussions, boilerplate generation, debugging, and documentation) plus Gemini / Groq LLMs for the live Genie ordering agent.
- **Assisted Areas:** Generating FastAPI/React/Vite UI scaffolding, initial MCP tool wrappers, pytest setup boilerplate, and resolving Render/Vercel deployment configuration issues (UTF-8 BOM, CORS origins, and Windows-only dependency markers).
- **Direct Engineering & Verification:** Designed and verified the deterministic Python guardrails (diet, allergen, budget, and open-hours enforcement), the server-side checkout confirmation state machine, and the independent PostgreSQL evaluation checker; debugged the Turn-2 `preview_order` re-trigger failure that raised automated evaluation accuracy from **64.0% (16/25)** to **96.0% (24/25)** with **0 safety violations**.
