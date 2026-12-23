import asyncio
import httpx
from app.config import settings

RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
GEMINI_FALLBACKS = ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-3.5-flash-lite")

def _chat_endpoint() -> str:
    if settings.LLM_PROVIDER.strip().lower() == "groq":
        return "https://api.groq.com/openai/v1/chat/completions"
    return "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

def _candidate_models() -> list[str]:
    models = [settings.LLM_MODEL]
    if settings.LLM_PROVIDER.strip().lower() == "gemini":
        for alt in GEMINI_FALLBACKS:
            if alt not in models:
                models.append(alt)
    return models

async def call_llm(messages: list[dict], tools: list[dict]) -> dict:
    if not settings.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not configured in backend/.env")
    headers = {"Authorization": f"Bearer {settings.LLM_API_KEY}", "Content-Type": "application/json"}
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=25.0) as client:
        for rnd in range(2):
            for model in _candidate_models():
                body = {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto", "temperature": 0}
                try:
                    res = await client.post(_chat_endpoint(), headers=headers, json=body)
                except httpx.HTTPError as exc:
                    errors.append(f"{model}: {type(exc).__name__}")
                    continue
                if res.status_code < 400:
                    data = res.json()
                    msg = data["choices"][0]["message"]
                    usage = data.get("usage") or {}
                    return {
                        "content": msg.get("content") or "",
                        "tool_calls": msg.get("tool_calls") or [],
                        "input_tokens": int(usage.get("prompt_tokens", 0)),
                        "output_tokens": int(usage.get("completion_tokens", 0)),
                    }
                errors.append(f"{model}: HTTP {res.status_code}")
                if res.status_code not in (RETRYABLE_STATUSES | {404}):
                    raise RuntimeError(f"LLM API error {res.status_code} ({model}): {res.text[:200]}")
            if rnd == 0:
                await asyncio.sleep(4.0)
    raise RuntimeError(f"LLM failed after retries ({', '.join(errors[-6:])})")
