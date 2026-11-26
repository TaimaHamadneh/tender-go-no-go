"""Reads the company workbook (Profile, Past Projects, Certifications, Team) into one text block."""
from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

TABS = ["Profile", "Past Projects", "Certifications", "Team"]


def _clean(v) -> str:
    return "" if v is None else str(v).strip()


def _rows(ws) -> list[dict]:
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [_clean(h) for h in rows[0]]
    out = []
    for r in rows[1:]:
        rec = {h: _clean(v) for h, v in zip(headers, r) if h}
        if any(rec.values()):
            out.append(rec)
    return out


def load_knowledge(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Company knowledge file not found: {path}")
    wb = load_workbook(path, read_only=True, data_only=True)
    missing = [t for t in TABS if t not in wb.sheetnames]
    if missing:
        raise ValueError(f"Missing tabs in {path.name}: {', '.join(missing)}")

    profile = _rows(wb["Profile"])
    if not profile:
        raise ValueError("The Profile tab is empty.")

    parts = ["## COMPANY PROFILE", "\n".join(f"- {r.get('field', '')}: {r.get('value', '')}" for r in profile)]
    for tab in TABS[1:]:
        rows = _rows(wb[tab])
        lines = [f"{i}. " + " | ".join(f"{k}: {v}" for k, v in r.items() if v) for i, r in enumerate(rows, 1)]
        parts += [f"## {tab.upper()} ({len(rows)})", "\n".join(lines)]
    wb.close()
    return "\n\n".join(parts)
