"""Small, dependency-free helpers shared across the app."""
from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime, timezone


def utcnow() -> datetime:
    """Naive UTC timestamp (SQLite friendly)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def normalize_answer(value: str) -> str:
    """Normalize a typed answer for forgiving comparison.

    Lower-cases, normalizes unicode, removes most punctuation and collapses
    whitespace. Word-order answers with Japanese spaces also compare cleanly.
    """
    if value is None:
        return ""
    value = unicodedata.normalize("NFKC", str(value)).strip().lower()
    value = re.sub(r"[.!?¿¡,;:\"'«»“”‘’…]", "", value)
    value = re.sub(r"\s+", " ", value)
    return value


def answer_matches(given: str, accepted: list[str] | tuple[str, ...] | str) -> bool:
    if isinstance(accepted, str):
        accepted = [accepted]
    normalized_given = normalize_answer(given)
    if not normalized_given:
        return False
    return any(normalized_given == normalize_answer(candidate) for candidate in accepted if candidate)


def level_from_xp(total_xp: int) -> int:
    """Level 1 at 0 XP. Each level n costs 50 * (n - 1) XP more than the last."""
    total_xp = max(0, int(total_xp or 0))
    # xp threshold for level L (1-indexed) = 50 * (L-1) * L / 2 * 2? Keep it
    # approachable: L2 @ 100, L3 @ 300, L4 @ 600, L5 @ 1000.
    level = int((1 + math.sqrt(1 + (8 * total_xp / 100))) / 2)
    return max(1, level)


def xp_for_level(level: int) -> int:
    """Cumulative XP required to reach a level."""
    return max(0, int(100 * (level - 1) * level / 2))


def level_progress(total_xp: int) -> dict:
    total_xp = max(0, int(total_xp or 0))
    level = level_from_xp(total_xp)
    current_floor = xp_for_level(level)
    next_ceiling = xp_for_level(level + 1)
    span = max(1, next_ceiling - current_floor)
    percent = min(100, round(((total_xp - current_floor) / span) * 100))
    return {
        "level": level,
        "title": level_title(level),
        "current": total_xp,
        "floor": current_floor,
        "next": next_ceiling,
        "into_level": total_xp - current_floor,
        "needed": next_ceiling - total_xp,
        "percent": percent,
    }


LEVEL_TITLES = [
    (1, "Hatchling"),
    (3, "Curious Chick"),
    (5, "Wanderer"),
    (8, "Explorer"),
    (12, "Word Collector"),
    (16, "Scholar"),
    (22, "Polyglot"),
    (30, "Dodo Legend"),
]


def level_title(level: int) -> str:
    title = "Hatchling"
    for minimum, label in LEVEL_TITLES:
        if level >= minimum:
            title = label
    return title


def next_level_title(level: int) -> str | None:
    for minimum, label in LEVEL_TITLES:
        if level < minimum:
            return label
    return None


def streak_status(last_activity: date | None, today: date, freezes: int = 0) -> dict:
    """Pure streak calculation used by services and tests.

    Returns whether activity today should increment, keep, or reset a streak,
    and how many streak freezes would be consumed.
    """
    if last_activity is None:
        return {"action": "start", "streak_delta": 0, "freezes_used": 0}
    if last_activity >= today:
        return {"action": "keep", "streak_delta": 0, "freezes_used": 0}
    gap = (today - last_activity).days
    if gap == 1:
        return {"action": "extend", "streak_delta": 1, "freezes_used": 0}
    missing_days = gap - 1
    if freezes >= missing_days:
        return {"action": "freeze", "streak_delta": 1, "freezes_used": missing_days}
    return {"action": "reset", "streak_delta": 0, "freezes_used": 0}
