"""Run every row of data/examples.csv through the checker and report how many
scams were caught and how many genuine messages were wrongly flagged.

Usage (from backend/):  python evaluate.py [path/to/examples.csv]

CSV columns: type (message|link), content, label (scam|genuine), source
(optional: "synthetic" = written by the team, "real" = a real message with
details blanked out). Results are also printed per source.
Nothing is sent over the network; the checker runs in-process.
"""
import csv
import sys
from pathlib import Path

from scoring import check_link, check_message
from validation import ValidationError

DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "examples.csv"


def run_row(kind, content):
    checker = check_message if kind == "message" else check_link
    try:
        return checker(content.strip())
    except ValidationError:
        return None


def load_rows(path):
    """Return ([(line_no, type, content, label, source)], [bad_line_numbers])."""
    rows, bad = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            kind = (row.get("type") or "").strip()
            content = row.get("content") or ""
            label = (row.get("label") or "").strip()
            source = (row.get("source") or "synthetic").strip()
            if kind not in ("message", "link") or label not in ("scam", "genuine") or not content.strip():
                bad.append(n)
            else:
                rows.append((n, kind, content, label, source))
    return rows, bad


def evaluate(path, source=None):
    rows, bad_rows = load_rows(path)
    if source:
        rows = [r for r in rows if r[4] == source]
    caught, high, misses, false_alarms = [], 0, [], []
    scams = genuine = 0
    for n, kind, content, label, _source in rows:
        reply = run_row(kind, content)
        flagged = reply is not None and reply["verdict"] != "no_warning_signs"
        ids = [fl["id"] for fl in reply["red_flags"]] if reply else []
        if label == "scam":
            scams += 1
            if flagged:
                caught.append(n)
                high += reply["verdict"] == "high_risk"
            else:
                misses.append((n, content, ids))
        else:
            genuine += 1
            if flagged:
                false_alarms.append((n, content, ids, reply["verdict"]))
    return scams, genuine, len(caught), high, misses, false_alarms, bad_rows


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_CSV
    scams, genuine, caught, high, misses, false_alarms, bad_rows = evaluate(path)
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "n/a"
    print(f"Scams caught:  {caught}/{scams} ({pct(caught, scams)})  "
          f"[{high} as high_risk, {caught - high} as suspicious]")
    print(f"False alarms:  {len(false_alarms)}/{genuine} genuine ({pct(len(false_alarms), genuine)})")
    if bad_rows:
        print(f"Skipped bad rows (line numbers): {bad_rows}")
    rows, _bad = load_rows(path)
    for src in sorted({r[4] for r in rows}):
        sc, ge, ca, _h, _m, fa, _b = evaluate(path, src)
        print(f"  from {src:9} scams caught {ca}/{sc}, false alarms {len(fa)}/{ge}")
    if not any(r[4] == "real" for r in rows):
        print("  (no real messages in the file yet: figures are from team-written examples)")
    for n, content, ids in misses:
        print(f"\nMISSED scam (line {n}): {content[:100]}\n  flags: {ids or 'none'}")
    for n, content, ids, verdict in false_alarms:
        print(f"\nFALSE ALARM (line {n}, {verdict}): {content[:100]}\n  flags: {ids}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
