"""Tests run without internet: Gemini and Telegram are replaced with fakes.
Run:  python -m pytest -q
"""
import json
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from gonogo import analyzer, config, scoring

HERE = Path(__file__).parent
FAKE = json.loads((HERE / "fake_ai_output.json").read_text(encoding="utf-8"))
TODAY = date(2026, 11, 26)


def fake(**changes):
    data = json.loads(json.dumps(FAKE))
    data.update(changes)
    return data


# ---------- decision rules ----------
def test_gaps_give_go_with_conditions():
    r = scoring.decide(fake(), TODAY)
    assert r["decision"] == "GO WITH CONDITIONS"
    assert r["fit_score"] == 70 and r["days_left"] == 19 and r["urgency"] == "OK"
    assert r["actions"][0] == "Confirm bank guarantee with finance"


def test_mandatory_not_met_is_no_go():
    data = fake()
    data["checklist"][2]["status"] = "not met"   # messy AI spelling is fine
    r = scoring.decide(data, TODAY)
    assert r["decision"] == "NO-GO" and len(r["hard_fails"]) == 1


def test_all_met_is_go_and_warns_when_close():
    data = fake(key_dates={"submission_deadline": "2026-11-27 12:00"})
    for c in data["checklist"]:
        c["status"] = "met"
    r = scoring.decide(data, TODAY)
    assert r["decision"] == "GO" and "1 day(s) left" in r["reason"]


def test_expired_and_missing_date():
    assert scoring.decide(fake(key_dates={"submission_deadline": "2026-11-01"}), TODAY)["decision"] == "NO-GO"
    r = scoring.decide(fake(key_dates={"submission_deadline": "Not found"}), TODAY)
    assert r["days_left"] is None and r["urgency"] == "Check date manually"


def test_parse_json_handles_code_fences():
    assert analyzer.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(analyzer.AIError):
        analyzer.parse_json("sorry, no json")


# ---------- full flow: form -> AI (fake) -> decision -> Excel ----------
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_FILE", tmp_path / "results.xlsx")
    monkeypatch.setattr(analyzer, "analyze", lambda *a, **k: (fake(), "fake-model"))
    import app as app_module
    monkeypatch.setattr(app_module.notify, "send", lambda text: True)
    app_module.app.testing = True
    return app_module.app.test_client()


def test_upload_saves_to_excel(client):
    pdf = HERE / "sample.pdf"
    with pdf.open("rb") as f:
        res = client.post("/analyze", data={"tender_pdf": (f, "tender.pdf"), "tender_name": "Portal",
                                            "language": "English"}, content_type="multipart/form-data")
    html = res.get_data(as_text=True)
    assert res.status_code == 200 and "GO WITH CONDITIONS" in html and "70%" in html

    wb = load_workbook(config.RESULTS_FILE)
    tenders, checklist = wb["Tenders"], wb["Checklist"]
    row = {h.value: c.value for h, c in zip(tenders[1], tenders[2])}
    assert row["decision"] == "GO WITH CONDITIONS" and row["fit_score"] == 70 and row["model"] == "fake-model"
    assert checklist.max_row - 1 == len(FAKE["checklist"]) + len(FAKE["disqualification_risks"])


def test_rejects_non_pdf(client):
    from io import BytesIO
    res = client.post("/analyze", data={"tender_pdf": (BytesIO(b"hi"), "notes.txt")}, content_type="multipart/form-data")
    assert res.status_code == 400 and "upload a PDF" in res.get_data(as_text=True)


def test_knowledge_file_loads():
    from gonogo import knowledge
    if not config.KNOWLEDGE_FILE.exists():
        pytest.skip("private knowledge file not present")
    kb = knowledge.load_knowledge(config.KNOWLEDGE_FILE)
    assert "## COMPANY PROFILE" in kb and "## TEAM" in kb
