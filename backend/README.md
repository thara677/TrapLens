# TrapLens backend

Flask API that checks a message or link for scam warning signs.

## Setup (Windows PowerShell)
    cd backend
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python app.py          # http://127.0.0.1:5000
    python -m pytest       # run tests

## Status
- Messages: text rules (`messages.py`) plus link rules on any link inside them.
- Links: link rules (`links.py`). Scoring is in `scoring.py`.
- QR: `POST /api/check-qr` (`qr.py`) decodes the image in memory and reads `upi://pay` details.
- Before the demo, verify the official bank domains in `BRANDS` (`links.py`).

## Check the rules on examples
    python evaluate.py     # reads ../data/examples.csv (type, content, label)
Prints scams caught, false alarms, and each miss with its flags.

## Optional classifier experiment
    python ml.py           # TF-IDF + logistic regression, numpy only
Cross-validated comparison against the rules. It is not used by the API.

## Privacy
Pasted text is never stored or logged, and links are never opened.
