"""Tender Go / No-Go Advisor – run with:  python app.py  then open http://127.0.0.1:5000"""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Flask, render_template, request, send_file

from gonogo import analyzer, config, knowledge, notify, scoring, storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(config.MAX_PDF_MB * 1024 * 1024) + 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html", max_mb=config.MAX_PDF_MB)


@app.post("/analyze")
def analyze():
    pdf = request.files.get("tender_pdf")
    form = {
        "tender_name": request.form.get("tender_name", "").strip(),
        "language": request.form.get("language", "English"),
        "notes": request.form.get("notes", ""),
        "file_name": pdf.filename if pdf else "",
    }
    try:
        if not pdf or not pdf.filename.lower().endswith(".pdf"):
            raise ValueError("Please upload a PDF file.")
        data = pdf.read()
        if len(data) > config.MAX_PDF_MB * 1024 * 1024:
            raise ValueError(f"File too large. Upload only the main sections (max {config.MAX_PDF_MB:g} MB).")

        kb = knowledge.load_knowledge(config.KNOWLEDGE_FILE)
        ai, model = analyzer.analyze(data, kb, form["language"], form["notes"])

        now = datetime.now(ZoneInfo(config.TIMEZONE))
        result = scoring.decide(ai, now.date())
        tender_id = "TND-" + now.strftime("%Y%m%d-%H%M%S")
        storage.save(config.RESULTS_FILE, tender_id, now.strftime("%Y-%m-%d %H:%M"), form, ai, result, model)

        title = (ai.get("tender_info") or {}).get("title") or form["tender_name"] or "Tender"
        sent = notify.send(notify.build_message(title, result, ai))
        return render_template("result.html", ai=ai, r=result, title=title, tender_id=tender_id,
                               model=model, telegram=sent, form=form)
    except Exception as e:  # show a friendly error page instead of a crash
        logging.exception("Analysis failed")
        return render_template("index.html", max_mb=config.MAX_PDF_MB, error=str(e), form=form), 400


@app.get("/results.xlsx")
def download_results():
    if not config.RESULTS_FILE.exists():
        return "No results yet.", 404
    return send_file(config.RESULTS_FILE, as_attachment=True, download_name="tender_results.xlsx")


@app.errorhandler(413)
def too_large(_):
    return render_template("index.html", max_mb=config.MAX_PDF_MB,
                           error=f"File too large (max {config.MAX_PDF_MB:g} MB)."), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
