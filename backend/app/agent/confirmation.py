import re
from datetime import datetime, timezone

YES_RE = re.compile(r"^\s*(yes|yep|yeah|yes please|confirm|confirm order|go ahead|place it|place order|ok confirm|haan|haan ji|kar do|order kar do)[\s.!]*$", re.IGNORECASE)

def reset_approval_state(state: dict) -> None:
    state["pending_confirmation_id"] = None
    state["preview_turn"] = None
    state["confirmation_expires_at"] = None
    state["requires_high_value_approval"] = False
    state["approval_stage"] = "idle"
    state["high_value_acknowledged"] = False

def on_preview_created(state: dict, preview: dict, current_turn: int) -> None:
    prev_turn = state.get("preview_turn")
    same_unmodified_preview = bool(state.get("pending_confirmation_id")) and prev_turn is not None and prev_turn < current_turn
    state["pending_confirmation_id"] = preview["confirmation_id"]
    state["confirmation_expires_at"] = preview["expires_at"]
    state["requires_high_value_approval"] = bool(preview.get("requires_additional_confirmation"))
    if not same_unmodified_preview:
        state["preview_turn"] = current_turn
        state["approval_stage"] = "awaiting_first_approval"
        state["high_value_acknowledged"] = False

def evaluate_place_gate(state: dict, user_message: str, current_turn: int) -> tuple[bool, str | None, bool]:
    pending_id = state.get("pending_confirmation_id")
    preview_turn = state.get("preview_turn")
    expires_at = state.get("confirmation_expires_at")
    stage = state.get("approval_stage", "idle")
    if not pending_id or preview_turn is None or preview_turn >= current_turn:
        return False, "PREVIEW_REQUIRED_FIRST", False
    if expires_at and datetime.fromisoformat(expires_at) <= datetime.now(timezone.utc):
        reset_approval_state(state)
        return False, "CONFIRMATION_EXPIRED", False
    if not YES_RE.match(user_message):
        return False, "EXPLICIT_YES_REQUIRED", False
    if stage == "awaiting_first_approval":
        if state.get("requires_high_value_approval"):
            state["approval_stage"] = "awaiting_second_approval"
            state["preview_turn"] = current_turn
            state["high_value_acknowledged"] = False
            return False, "SECOND_APPROVAL_REQUIRED_ABOVE_2000", False
        return True, None, False
    if stage == "awaiting_second_approval":
        state["high_value_acknowledged"] = True
        return True, None, True
    return False, "INVALID_APPROVAL_STATE", False
