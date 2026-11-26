"""Saves every analysis to an Excel workbook with two tabs: Tenders and Checklist."""
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

TENDER_COLS = ["tender_id", "uploaded", "tender_name", "title", "reference", "issuer", "submission_deadline",
               "clarification_deadline", "days_left", "urgency", "bid_bond", "evaluation", "decision",
               "fit_score", "met", "partial", "not_met", "unknown", "mandatory_items", "risk_count",
               "next_actions", "fit_summary", "file_name", "model"]
CHECK_COLS = ["tender_id", "category", "item", "mandatory", "page", "quote", "coretech_status",
              "evidence", "gap", "action", "status", "owner", "notes"]
FILL = {"GO": "C6EFCE", "GO WITH CONDITIONS": "FFEB9C", "NO-GO": "FFC7CE"}


def _open(path: Path):
    if path.exists():
        return load_workbook(path)
    wb = Workbook()
    for i, (name, cols) in enumerate([("Tenders", TENDER_COLS), ("Checklist", CHECK_COLS)]):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = name
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F")
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 18
    path.parent.mkdir(parents=True, exist_ok=True)
    return wb


def save(path: Path, tender_id: str, uploaded: str, form: dict, ai: dict, result: dict, model: str) -> None:
    wb = _open(path)
    info, dates = ai.get("tender_info") or {}, ai.get("key_dates") or {}
    c = result["counts"]
    row = {
        "tender_id": tender_id, "uploaded": uploaded, "tender_name": form.get("tender_name", ""),
        "title": info.get("title", ""), "reference": info.get("reference", ""), "issuer": info.get("issuer", ""),
        "submission_deadline": dates.get("submission_deadline", ""),
        "clarification_deadline": dates.get("clarification_deadline", ""),
        "days_left": "" if result["days_left"] is None else result["days_left"], "urgency": result["urgency"],
        "bid_bond": ai.get("bid_bond", ""), "evaluation": (ai.get("evaluation") or {}).get("method", ""),
        "decision": result["decision"], "fit_score": result["fit_score"],
        "met": c["met"], "partial": c["partial"], "not_met": c["not_met"], "unknown": c["unknown"],
        "mandatory_items": sum(x["mandatory"] for x in result["checklist"]),
        "risk_count": len(ai.get("disqualification_risks") or []),
        "next_actions": " | ".join(result["actions"]), "fit_summary": ai.get("fit_summary", ""),
        "file_name": form.get("file_name", ""), "model": model,
    }
    ws = wb["Tenders"]
    ws.append([row[k] for k in TENDER_COLS])
    ws.cell(ws.max_row, TENDER_COLS.index("decision") + 1).fill = PatternFill("solid", fgColor=FILL[result["decision"]])

    ck = wb["Checklist"]
    for item in result["checklist"]:
        ck.append([tender_id, item.get("category", ""), item.get("item", ""), "Yes" if item["mandatory"] else "No",
                   item.get("page", ""), item.get("quote", ""), item["status_label"], item.get("evidence", ""),
                   item.get("gap", ""), item.get("action", ""), "Not started", "", ""])
    for risk in ai.get("disqualification_risks") or []:
        ck.append([tender_id, "⚠️ Risk", risk.get("risk", ""), "Yes", risk.get("page", ""), risk.get("quote", ""),
                   "", "", "", "", "Not started", "", ""])
    for r in ck.iter_rows(min_row=2):
        for cell in r:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    try:
        wb.save(path)
    except PermissionError as e:
        raise PermissionError(f"Close {path.name} in Excel and try again.") from e
