import re
from app.utils.allergen_normalizer import ALLERGEN_SYNONYMS

BUDGET_RE = re.compile(r"(?:under|below|within|max|budget(?:\s+of)?)\s*(?:rs\.?|inr|₹)?\s*(\d{2,5})", re.IGNORECASE)
ALLERGEN_NEG_RE = re.compile(r"(?:no|without|avoid|allergic to|free of|bina)\s+([a-z][a-z\s]{1,28}?)(?:[,.;!?]|\band\b|\bunder\b|\bthat\b|\bi\b|$)", re.IGNORECASE)

def update_conversation_constraints(state: dict, user_message: str) -> dict:
    budget_match = BUDGET_RE.search(user_message)
    if budget_match:
        new_budget = int(budget_match.group(1))
        if new_budget > 0:
            prev = state.get("active_budget")
            state["active_budget"] = min(prev, new_budget) if prev else new_budget
    found: set[str] = set(state.get("extra_allergens") or [])
    for match in ALLERGEN_NEG_RE.finditer(user_message):
        phrase = match.group(1).strip().lower()
        if phrase in ALLERGEN_SYNONYMS:
            found.update(ALLERGEN_SYNONYMS[phrase])
        for word in phrase.split():
            if word in ALLERGEN_SYNONYMS:
                found.update(ALLERGEN_SYNONYMS[word])
    state["extra_allergens"] = sorted(found)
    return state
