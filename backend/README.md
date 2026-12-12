# TrapLens backend

Flask API that checks a message, link or UPI QR code for scam warning signs,
says why, and says what to do next. It also serves `../frontend/`, so the whole
app runs from one address.

## Setup (Windows PowerShell)
    cd backend
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python app.py          # open http://127.0.0.1:5000
    python -m pytest       # run all tests

## API
| Call | Body | Notes |
|---|---|---|
| `POST /api/check` | JSON `{"type": "message"\|"link", "content": "..."}` | max 5000 characters |
| `POST /api/check-qr` | form: `image` (PNG/JPEG), `expecting_money` (`yes`\|`no`) | max 5 MB |

Reply fields: `input_type`, `verdict` (`high_risk`, `suspicious`,
`no_warning_signs`), `checked_text`, `red_flags` (`id`, `match`, `reason`),
`next_steps`, `qr` (`payee_id`, `payee_name`, `amount` as a number or `null`).
Errors are HTTP 400/413 with `{"error": "..."}`. For a UPI QR, `input_type` is
`"qr"` and `next_steps` leaves out `dont_click` (nothing to tap).

## How it is organised
| File | Job |
|---|---|
| `app.py` | Web only: parse, validate, call, reply |
| `validation.py`, `config.py` | Input checks and limits |
| `messages.py` | Message rules (urgency, threat, prize bait, asks for OTP/PIN, pay through a link) |
| `links.py` | Link rules (shortener, lookalike domain, raw IP, `@`, no https, risky ending like .xyz) |
| `qr.py` | QR decoding, UPI details, the "QR pays out" rule |
| `scoring.py` | Points -> verdict (strong 5, weak 2; 5+ high, 2-4 suspicious) |
| `evaluate.py` | Runs `../data/examples.csv`: scams caught, false alarms |
| `ml.py` | Optional TF-IDF + logistic regression experiment (not used by the API) |

Every rule is a small function with its own tests, including genuine messages
that must not be flagged.

## Checking the rules on examples
    python evaluate.py     # reads ../data/examples.csv (type, content, label)
    python ml.py           # cross-validated comparison with the classifier
`examples.csv` holds 59 team-written scenario rows (`source` = `synthetic`), so
the numbers show the rules work as designed, not real-world accuracy. It also
holds 2 real scam SMSes (`source` = `real`, fake traffic fines, personal details
blanked). Both were missed by the first version. We then added Parivahan to the
brand list, matched brand names glued to other words (`mparivahanhelps`), and
added two general rules that need no brand list: `pay_via_link` (asks for a
fine/bill/refund and gives a non-official link) and `risky_ending` (.xyz,
.top, .digital...). Both real SMSes are now caught; these figures are not an
unbiased test, because the fixes were made after seeing them. Add real
messages (blank out names, numbers, accounts) with `source` = `real`; results
are reported per source.

## Privacy
Pasted text and images are never stored or logged, and links are never opened
(no network code in the rules). QR images are decoded in memory only. Error
replies never repeat what the user sent. Debug mode is off.

## Known limits (say these out loud)
- Rules read wording, so scams with no trigger words are missed (for example
  "Hi Mum, new number, send money" or fake job offers). The contract has no
  flag id for these.
- Hinglish support is a handful of phrases, not full coverage.
- "No warning signs" never means "safe".
- Lookalike detection only knows the brands in `BRANDS` (`links.py`);
  `pay_via_link` and `risky_ending` give a weaker warning for unknown brands. Official
  domains there were checked by loading each site on 2026-12-11. Banks are
  moving to `*.bank.in`, so re-check before the demo. A genuine domain missing
  from the list causes a false alarm.
- QR reading handles rotation, noise, dim light and small QR codes in big
  photos; it fails when blur is about half a QR square wide or worse.
