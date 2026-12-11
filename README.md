# TrapLens

Check before you click or pay. Paste a message or link, or upload a UPI QR
code. TrapLens says how risky it looks, shows exactly which words or parts
triggered it, and says what to do next.

It never says "safe": no red flags means "no warning signs found".

## Run it (Windows PowerShell)
    cd backend
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000. Tests: `python -m pytest` (in `backend/`).

## What is where
- `backend/`: Python + Flask API, rules and tests. See `backend/README.md`.
- `frontend/`: the screens (HTML, CSS, JS), served by the backend.
- `data/examples.csv`: labelled scam and genuine examples for `python evaluate.py`.
- `data/demo/`: two QR images for the demo.
- `docs/DEMO_AND_PITCH.md`: demo script and likely judge questions.

## Principles
- Pasted text and images are never stored or logged. Links are never opened.
- Every warning is a named rule with a plain reason, so it can be explained and tested.
- Genuine warnings ("Never share your OTP") are not flagged. Requests for it are.
