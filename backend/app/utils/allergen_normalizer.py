from typing import Any

ALLERGEN_SYNONYMS: dict[str, list[str]] = {
    "peanut": ["peanut"], "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"],
    "nuts": ["peanut", "tree_nut"], "nut": ["peanut", "tree_nut"],
    "tree_nut": ["tree_nut"], "tree_nuts": ["tree_nut"], "treenut": ["tree_nut"],
    "cashew": ["tree_nut"], "cashews": ["tree_nut"], "almond": ["tree_nut"], "almonds": ["tree_nut"],
    "walnut": ["tree_nut"], "walnuts": ["tree_nut"], "pistachio": ["tree_nut"], "hazelnut": ["tree_nut"],
    "dairy": ["dairy"], "milk": ["dairy"], "paneer": ["dairy"], "ghee": ["dairy"],
    "butter": ["dairy"], "cream": ["dairy"], "cheese": ["dairy"], "curd": ["dairy"], "yogurt": ["dairy"], "whey": ["dairy"], "lactose": ["dairy"],
    "soy": ["soy"], "soya": ["soy"], "soybean": ["soy"], "tofu": ["soy"],
    "gluten": ["gluten"], "wheat": ["gluten"], "maida": ["gluten"], "barley": ["gluten"],
    "egg": ["egg"], "eggs": ["egg"],
    "shellfish": ["shellfish"], "prawn": ["shellfish"], "prawns": ["shellfish"], "shrimp": ["shellfish"], "crab": ["shellfish"], "lobster": ["shellfish"],
    "fish": ["fish"], "sesame": ["sesame"], "til": ["sesame"], "mustard": ["mustard"],
}

DIET_ALIASES: dict[str, str] = {
    "veg": "veg", "vegetarian": "veg", "jain": "jain", "eggetarian": "eggetarian", "egg": "eggetarian",
    "nonveg": "nonveg", "non-veg": "nonveg", "non_veg": "nonveg", "non vegetarian": "nonveg",
}

CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
    "delhi": "Delhi", "new delhi": "Delhi", "hyderabad": "Hyderabad", "pune": "Pune", "poona": "Pune",
    "chennai": "Chennai", "madras": "Chennai",
}

def normalize_diet(raw_diet: str | None) -> str:
    if not raw_diet:
        return "veg"
    cleaned = raw_diet.strip().lower()
    if cleaned not in DIET_ALIASES:
        raise ValueError(f"Unsupported diet '{raw_diet}'. Expected one of: veg, jain, eggetarian, nonveg.")
    return DIET_ALIASES[cleaned]

def normalize_city(raw_city: str | None) -> str:
    if not raw_city or not raw_city.strip():
        return "Bengaluru"
    cleaned = raw_city.strip()
    return CITY_ALIASES.get(cleaned.lower(), cleaned)

def normalize_allergens(raw: Any) -> tuple[list[str], bool]:
    if raw is None:
        return [], False
    items: list[str] = []
    if isinstance(raw, list):
        items = [str(x).strip().lower() for x in raw if x is not None and str(x).strip()]
    elif isinstance(raw, str):
        s = raw.strip().lower()
        if s in {"unknown", "unverified", "null", "n/a", "?"}:
            return [], False
        if s in {"", "none", "nil", "[]"}:
            return [], True
        sep = ";" if ";" in s else ","
        items = [part.strip() for part in s.split(sep) if part.strip()]
    else:
        return [], False
    canonical: set[str] = set()
    for token in items:
        if token in {"unknown", "unverified"}:
            return [], False
        if token in {"none", "nil"}:
            continue
        mapped = ALLERGEN_SYNONYMS.get(token)
        if mapped:
            canonical.update(mapped)
        else:
            canonical.add(token.replace(" ", "_"))
    return sorted(canonical), True
