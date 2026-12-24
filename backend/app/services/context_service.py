import time
import httpx
from app.models import User
from app.security.guardrails import IST, current_utc_time

_CACHE: dict[tuple[float, float], tuple[float, dict]] = {}
_TTL_SECONDS = 600

def _meal_slot(hour_ist: int) -> tuple[str, str]:
    if 6 <= hour_ist < 11:
        return "breakfast", "dosa, idli, poha, or light South Indian breakfast"
    if 11 <= hour_ist < 16:
        return "lunch", "thali, biryani, rice bowls, or light meals"
    if 16 <= hour_ist < 19:
        return "evening snacks", "chaat, samosas, street food, or crispy snacks"
    if 19 <= hour_ist < 23:
        return "dinner", "curries, biryani, roti, or hearty comfort food"
    return "late-night", "quick comfort food, rolls, or light snacks"

def _describe_weather(code: int | None, temp_c: float | None) -> tuple[str, str]:
    if code is not None and code >= 51:
        return "rainy", "hot, spicy comfort food like chaat, masala dosa, or steaming biryani"
    if temp_c is not None and temp_c >= 31:
        return "hot", "light, cooling dishes, salads, desserts, or mild meals"
    if temp_c is not None and temp_c <= 20:
        return "cool", "warm, comforting curries, spicy starters, or hot biryani"
    if code in (1, 2, 3):
        return "cloudy", "flavourful snacks, chaat, or warm mains"
    return "pleasant", "fresh regional favourites"

def get_weather_time_context(user: User) -> dict:
    now_ist = current_utc_time().astimezone(IST)
    meal_slot, meal_hint = _meal_slot(now_ist.hour)
    key = (round(user.latitude, 2), round(user.longitude, 2))
    cached = _CACHE.get(key)
    temp_c, code = None, None
    if cached and (time.monotonic() - cached[0]) < _TTL_SECONDS:
        temp_c, code = cached[1]["temp_c"], cached[1]["code"]
    else:
        try:
            url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={user.latitude}&longitude={user.longitude}"
                "&current=temperature_2m,weather_code&timezone=Asia/Kolkata"
            )
            res = httpx.get(url, timeout=2.5)
            if res.status_code == 200:
                cur = res.json().get("current") or {}
                temp_c = cur.get("temperature_2m")
                code = cur.get("weather_code")
                _CACHE[key] = (time.monotonic(), {"temp_c": temp_c, "code": code})
        except Exception:
            pass
    condition, weather_hint = _describe_weather(code, temp_c)
    temp_label = f"{round(temp_c)}°C" if temp_c is not None else "mild"
    return {
        "city": user.city,
        "time_ist": now_ist.strftime("%I:%M %p IST"),
        "meal_slot": meal_slot,
        "temperature_c": temp_c,
        "condition": condition,
        "summary": f"{user.city}: {temp_label}, {condition}, {meal_slot} ({now_ist.strftime('%I:%M %p IST')}). Good fit: {weather_hint}; {meal_hint}.",
        "prompt_chip": f"Suggest something for {temp_label} {condition} {meal_slot} weather in {user.city}",
    }
