"""Optional Telegram summary. Skipped when the token or chat id is missing."""
import html
import logging

import requests

from . import config

log = logging.getLogger(__name__)


def build_message(title: str, result: dict, ai: dict) -> str:
    e = html.escape
    c = result["counts"]
    lines = [
        f"{result['icon']} <b>{result['decision']}</b> · Fit score <b>{result['fit_score']}%</b>",
        f"✅{c['met']} 🟠{c['partial']} ❌{c['not_met']} ❔{c['unknown']} of {result['total']} requirements",
        f"💬 {e(result['reason'])}", "",
        f"📑 {e(title)}",
        f"📅 {e(result['deadline'] or 'Not found')}"
        + (f" ({result['days_left']} days left)" if result["days_left"] is not None else ""),
        f"💰 Bid bond: {e(str(ai.get('bid_bond') or '—'))}",
    ]
    if result["hard_fails"]:
        lines += ["", "<b>Deal breakers:</b>"] + [f"❌ {e(x['item'])}" for x in result["hard_fails"][:5]]
    if result["gaps"]:
        lines += ["", "<b>Gaps:</b>"] + [f"{x['status_label'].split()[0]} {e(x['item'])}" for x in result["gaps"][:5]]
    if result["actions"]:
        lines += ["", "<b>Next actions:</b>"] + [f"{i}. {e(a)}" for i, a in enumerate(result["actions"], 1)]
    return "\n".join(lines)[:4000]


def send(text: str) -> bool:
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                          json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}, timeout=20)
        r.raise_for_status()
        return True
    except requests.RequestException as e:
        log.warning("Telegram failed: %s", e)
        return False
