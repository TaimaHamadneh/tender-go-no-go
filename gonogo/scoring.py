"""Go / No-Go rules. The AI only matches requirements; this code makes the decision,
so the same tender always gets the same answer."""
from __future__ import annotations

from datetime import date, datetime

STATUSES = ("met", "partial", "not_met", "unknown")
ICONS = {"GO": "🟢", "GO WITH CONDITIONS": "🟡", "NO-GO": "🔴"}
STATUS_LABEL = {"met": "✅ Met", "partial": "🟠 Partial", "not_met": "❌ Not met", "unknown": "❔ Unknown"}


def _norm_status(s) -> str:
    s = str(s or "unknown").strip().lower().replace("-", "_").replace(" ", "_")
    return s if s in STATUSES else "unknown"


def _is_true(v) -> bool:
    return v is True or str(v).strip().lower() == "true"


def days_left(deadline: str, today: date) -> int | None:
    """Deadline like 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM'. None if not a valid date."""
    try:
        d = datetime.strptime(str(deadline).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
    return (d - today).days


def urgency(days: int | None) -> str:
    if days is None:
        return "Check date manually"
    if days < 0:
        return "Expired"
    return "Urgent" if days <= 6 else "Soon" if days <= 14 else "OK"


def decide(ai: dict, today: date) -> dict:
    items = [c for c in (ai.get("checklist") or []) if isinstance(c, dict) and c.get("item")]
    for c in items:
        c["status"] = _norm_status(c.get("status"))
        c["mandatory"] = _is_true(c.get("mandatory"))
        c["status_label"] = STATUS_LABEL[c["status"]]

    total = len(items)
    count = {s: sum(c["status"] == s for c in items) for s in STATUSES}
    fit = round((count["met"] + 0.5 * count["partial"]) / total * 100) if total else 0
    hard_fails = [c for c in items if c["mandatory"] and c["status"] == "not_met"]

    deadline = (ai.get("key_dates") or {}).get("submission_deadline", "")
    days = days_left(deadline, today)

    if not total:
        decision, reason = "NO-GO", "No requirements found – review manually."
    elif days is not None and days < 0:
        decision, reason = "NO-GO", "The deadline has passed."
    elif hard_fails:
        decision, reason = "NO-GO", f"{len(hard_fails)} mandatory requirement(s) not met."
    elif fit < 50:
        decision, reason = "NO-GO", f"Fit score {fit}% is below 50%."
    elif fit < 80 or count["not_met"] or count["unknown"] or count["partial"]:
        decision, reason = "GO WITH CONDITIONS", f"Fit {fit}% – close the gaps before bidding."
    else:
        decision, reason = "GO", f"Fit {fit}% and no gaps found."
    if days is not None and 0 <= days < 3:
        reason += f" Only {days} day(s) left!"

    order = {"not_met": 0, "unknown": 1, "partial": 2, "met": 3}
    gaps = sorted((c for c in items if c["status"] != "met"),
                  key=lambda c: (not c["mandatory"], order[c["status"]]))
    actions = list(dict.fromkeys(str(c.get("action", "")).strip() for c in gaps if str(c.get("action", "")).strip()))[:5]

    return {
        "decision": decision, "icon": ICONS[decision], "reason": reason, "fit_score": fit,
        "counts": count, "total": total, "checklist": items,
        "hard_fails": hard_fails, "gaps": [c for c in gaps if c not in hard_fails],
        "actions": actions, "deadline": deadline, "days_left": days, "urgency": urgency(days),
    }
