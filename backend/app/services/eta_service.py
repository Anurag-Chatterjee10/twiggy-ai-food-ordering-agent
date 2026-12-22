import math
from app.models import Restaurant, User

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

def calculate_travel_minutes(user: User, restaurant: Restaurant) -> tuple[float, int]:
    dist_km = haversine_km(user.latitude, user.longitude, restaurant.latitude, restaurant.longitude)
    travel_min = max(3, math.ceil((dist_km / 20.0) * 60))
    return dist_km, travel_min

def calculate_delivery_fee(dist_km: float, subtotal: int) -> int:
    if subtotal <= 0:
        return 0
    if dist_km <= 3.0:
        return 20
    if dist_km <= 7.0:
        return 35
    return 45

def calculate_eta_minutes(prep_minutes_list: list[int], user: User, restaurant: Restaurant) -> tuple[int, int, int, float]:
    dist_km, travel_min = calculate_travel_minutes(user, restaurant)
    prep_min = max(prep_minutes_list) if prep_minutes_list else 15
    return prep_min, travel_min, prep_min + travel_min, dist_km
