# Demo script and judge Q&A

Start the app (see README), open http://127.0.0.1:5000. Results below were
produced by the current code.

## 3-minute demo
1. **Message, scam.** Paste:
   `SBI ALERT: Your account will be suspended. Verify immediately at http://sbi-kyc-update.com/login and share your OTP.`
   -> "Very likely a scam". Highlights the OTP request, urgency, threat,
   the fake SBI address and the missing https. Point at the highlighted text.
2. **Message, genuine.** Paste: `Your OTP is 482913. Never share it with anyone.`
   -> "No warning signs found". The same words as a scam, correctly not flagged.
3. **Link.** `https://www.sbi.co.in/web/personal-banking` -> no warning signs.
   Then `http://sbi-kyc-update.com/login` -> very likely a scam.
4. **QR.** Upload `data/demo/qr_scam_refund.png`, answer "Yes, I was told I
   would receive money" -> very likely a scam; shows payee and Rs. 4999.
   Then upload `data/demo/qr_genuine_shop.png` and answer "No" -> no warning signs.
   Say: scanning a QR only ever sends money out; you never scan to receive.

Note: the plan's example `Dear customer, your KYC expires today. bit.ly/xxxx`
scores "Be careful" (two weak flags), not "Very likely a scam". Use the SBI
message above for the big red result.

## 30-second pitch
Scams work by rushing you. TrapLens is the pause button: paste what you got,
and in a second it shows which exact words or parts look like a scam and what
to do next, in plain language. Every warning is a named rule you can read, so
nothing is a black box, and nothing you paste is stored.

## Likely questions
- **Why not machine learning?** We tested one (TF-IDF + logistic regression,
  `backend/ml.py`). On our examples it caught 1 extra scam out of 31 but
  added 8 false alarms out of 30 genuine messages. It also can't give a reason, and our screen must name one.
- **How accurate is it?** We don't claim a real-world accuracy figure. We have
  59 scenario tests (29 scam, 30 genuine) that we wrote from common scam types:
  27/29 scams flagged, 0/30 genuine messages flagged. They show the rules work
  as designed and guard against regressions. We also tested two real scam SMSes
  (fake traffic fines linking to `mparivahan.ldop.com` and
  `mparivahanhelps.digital`). Our first version missed both. Instead of
  patching each one, we added general rules: brand names hidden inside longer
  words, "pay a fine/bill/refund through a link", and cheap scam address
  endings like .digital. Both are now caught, a made-up fine scam with an
  unknown brand is flagged too, and the 30 genuine messages still raise no
  alarm. Every miss becomes a test so it can't come back. Real scam messages are hard to
  collect (privacy), so a real-world accuracy number would need a larger
  study. `python evaluate.py` reports results per source (synthetic or real).
- **What does it miss?** Scams with no trigger wording ("Hi Mum, new number,
  send money"), fake job offers, and most Hinglish. Said openly in the README.
- **Privacy?** Nothing stored or logged; links never opened; QR images decoded
  in memory; replies marked no-store.
- **Why a QR "expecting money" question?** A shop QR is a normal payment. It
  is only a red flag if you were told you would receive money.
- **The scam QR with "No" shows no warning signs?** Correct: it is a valid
  payment request. The app shows payee and amount so the user can check them.
- **Could a scammer fool the lookalike check?** Yes, with a brand we don't
  list. The list is small and checked by hand; adding a brand is one line.
- **Why `no_warning_signs` and not "safe"?** We only know what we looked for.

## Before presenting
- [ ] Run the demo once on the machine you will present from.
- [ ] Re-check bank domains in `backend/links.py` (banks are moving to `.bank.in`).
- [ ] If you add any real messages (source = real), re-run `python evaluate.py` and update the Q&A.
