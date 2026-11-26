# Tender Go / No-Go Advisor (Python + HTML)

Upload a tender PDF in a simple web form. The app tells you if Coretech should bid:
🟢 **GO**, 🟡 **GO WITH CONDITIONS** or 🔴 **NO-GO**, with the reasons and the next actions.

This is the code version of my n8n workflow *Tender Autopsy + Go / No-Go* (Days 9–14 of my 30 Days of Automation).

## How it works

```
HTML form (PDF) → Flask → read company knowledge (Excel)
               → Gemini reads the PDF + matches every requirement (backup model if the main one fails)
               → scoring.py decides with fixed rules
               → saved to Excel (Tenders + Checklist) · result page · Telegram (optional)
```

| Rule | Decision |
|---|---|
| A mandatory requirement is `not_met`, the deadline has passed, or fit < 50% | 🔴 NO-GO |
| Fit 50–79%, or any gap / unknown | 🟡 GO WITH CONDITIONS |
| Fit ≥ 80% and no gaps | 🟢 GO |

`fit = (met + 0.5 × partial) / total × 100`

The AI only reads and matches. The decision is plain code, so the same tender always gets the same answer.

## Project structure

```
app.py               web app (form, result page, Excel download)
gonogo/
  config.py          settings from .env
  knowledge.py       reads the company workbook
  analyzer.py        Gemini call with retry + backup model
  prompt.txt         the AI instructions
  scoring.py         Go / No-Go rules
  storage.py         saves results to Excel
  notify.py          Telegram message (optional)
templates/ static/   HTML + CSS
tests/               tests with a fake AI response (no internet needed)
samples/             two fictional tenders for testing
data/                private: company knowledge + results (gitignored)
```

## Setup (Mac)

```bash
cd ~/Downloads/tender-go-no-go
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then add your Gemini key(s)
```

Put the company workbook at `data/Coretech_Knowledge.xlsx`, with the tabs
`Profile` (field, value), `Past Projects`, `Certifications` and `Team`.

## Run

```bash
source .venv/bin/activate
python app.py
```

Open **http://127.0.0.1:5000**, upload a PDF, and wait 1–2 minutes.
Every result is saved to `data/tender_results.xlsx`.

## Test

```bash
python -m pytest -q
```

## Privacy

`.env` (API keys) and `data/` (company data and results) are in `.gitignore`, so they are never pushed to GitHub.
The app runs only on your own computer (127.0.0.1).
