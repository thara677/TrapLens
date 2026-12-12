"""Turns flags into a verdict, next steps and the agreed reply format."""
from links import check_link_rules, parse_url, parse_urls
from messages import check_message_rules
from qr import parse_upi, qr_pays_out
from validation import ValidationError

STRONG_IDS = {"asks_secret", "lookalike_domain", "qr_pays_out"}
STRONG_POINTS = 5
WEAK_POINTS = 2


def score(flags):
    return sum(STRONG_POINTS if f.id in STRONG_IDS else WEAK_POINTS for f in flags)


def verdict_for(points):
    if points >= 5:
        return "high_risk"
    if points >= 2:
        return "suspicious"
    return "no_warning_signs"  # never "safe": we only know what we looked for


def next_steps_for(verdict, flags, is_payment_qr=False):
    if verdict == "no_warning_signs":
        return []
    # A UPI payment QR has no link to tap, so "don't click" would be confusing.
    steps = ["verify_official"] if is_payment_qr else ["dont_click", "verify_official"]
    if verdict == "high_risk":
        steps.append("report_1930")
    if any(f.id in ("prize_bait", "asks_secret", "lookalike_domain", "qr_pays_out",
                         "pay_via_link") for f in flags):
        steps.insert(0 if is_payment_qr else 1, "dont_pay")
    return steps


def build_reply(input_type, text, flags, qr=None):
    verdict = verdict_for(score(flags))
    return {
        "input_type": input_type,
        "verdict": verdict,
        "checked_text": text,
        "red_flags": [f._asdict() for f in flags],
        "next_steps": next_steps_for(verdict, flags, is_payment_qr=qr is not None),
        "qr": qr,
    }


def check_message(text):
    """Message rules, plus link rules on any link found inside the message."""
    flags = check_message_rules(text) + check_link_rules(parse_urls(text))
    return build_reply("message", text, flags)


def check_link(text):
    """Link rules only. The text must contain something that reads as a link."""
    urls = parse_urls(text)
    if not urls and " " not in text and "." in text:
        single = parse_url(text)
        urls = [single] if single and "." in single.host else []
    if not urls:
        raise ValidationError("That doesn't look like a link.")
    return build_reply("link", text, check_link_rules(urls))


def check_qr(text, expecting_money):
    """`text` is what was decoded from the QR picture."""
    upi = parse_upi(text)
    if upi:
        flag = qr_pays_out(text, expecting_money)
        return build_reply("qr", text, [flag] if flag else [], qr=upi)
    urls = parse_urls(text)  # a QR can also hold a plain web link
    if urls:
        return build_reply("qr", text, check_link_rules(urls))
    raise ValidationError("This QR has no UPI payment or link we can check.")
