"""Message rules. Each rule is one small function: text in, Flag or None out.

`match` is always copied exactly from the user's text, so the frontend can
highlight it. Rules only read text: they never open links or store anything.
"""
import re

from flags import Flag
from links import is_official, parse_urls

_F = re.IGNORECASE


def _first(patterns, text):
    """Return the earliest regex match among patterns, or None."""
    found = [m for p in patterns if (m := p.search(text))]
    return min(found, key=lambda m: m.start()) if found else None


def _rule(flag_id, reason, patterns):
    compiled = [re.compile(p, _F) for p in patterns]

    def rule(text):
        m = _first(compiled, text)
        return Flag(flag_id, m.group(0), reason) if m else None

    rule.__name__ = flag_id
    return rule


# --- Weak flags (2 points) -------------------------------------------------

urgency = _rule(
    "urgency",
    "Rushes you so you don't stop to check.",
    [
        r"\bexpir(?:es|ing|ed)\s+(?:today|tonight|in\s+\d+\s+(?:hours?|minutes?))\b",
        r"\burgent(?:ly)?\b",
        r"\bact\s+now\b",
        r"\blast\s+chance\b",
        r"\bturant\b",                                  # Hinglish: "right away"
        r"\b24\s+ghante\s+(?:mein|me)\b",              # Hinglish: "within 24 hours"
        r"\bwithin\s+\d+\s+hours?\b",
        # "immediately" only when it pushes you to act (not "call us if unsure")
        r"\b(?:verify|update|pay|click|respond|complete|share|send)\w*\b[^.!?\n]{0,40}\bimmediately\b",
    ],
)

threat = _rule(
    "threat",
    "Scares you into acting. Real banks and offices don't threaten by SMS.",
    [
        r"\b(?:will|shall)\s+be\s+(?:permanently\s+)?(?:blocked|suspended|disconnected|deactivated|closed|frozen|terminated)\b",
        r"\b(?:band|block|blocked|suspend)\s+ho\s+jay(?:ega|enga|egi)\b",  # Hinglish
        r"\blegal\s+action\b",
        r"\barrest(?:ed)?\b",
        r"\bcase\s+(?:will\s+be\s+)?filed\b",
    ],
)

prize_bait = _rule(
    "prize_bait",
    "Promises a prize or reward you never signed up for.",
    [
        r"\byou(?:'ve|\s+have)\s+won\b",
        r"\blucky\s+draw\b",
        r"\blottery\b",
        r"\bjeet\s+(?:liya|gaye|chuke)\s+hain?\b",     # Hinglish: "you have won"
        r"\bclaim\s+your\s+(?:prize|reward|gift|winnings|refund)\b",
        r"\bcongratulations\b[^.!?\n]{0,60}\b(?:won|winner|selected)\b",
    ],
)

# Money words that, next to a link, mean "pay through this link".
_PAY_WORDS = [re.compile(p, _F) for p in (
    r"\bpay\s+(?:here|now|immediately|today|online\s+here|via\s+(?:the\s+|this\s+)?link|at\s+(?:the|this)\s+link)\b",
    r"\b(?:e-?)?challan\b",
    r"\b(?:traffic\s+)?fine\s+(?:amount|of|rs\.?|inr|₹)",
    r"\bfine\s+(?:rs\.?|inr|₹)\s*[\d,]+",
    r"\bpenalty\b",
    r"\b(?:pending|outstanding|unpaid|overdue)\s+(?:bill|payment|amount|dues?|fine)\b",
    r"\brefund\b",
    r"\bcustoms\s+(?:duty|fee|charges?)\b",
)]


def pay_via_link(text):
    """Asks for money (fine, bill, refund...) AND gives a link that isn't an
    official address we know. Real offices ask you to pay in their own app or
    site, which you open yourself."""
    unknown = [u for u in parse_urls(text) if not is_official(u.host)]
    if not unknown:
        return None
    m = _first(_PAY_WORDS, text)
    if not m:
        return None
    return Flag("pay_via_link", m.group(0),
                "Asks you to pay a fine, bill or refund through a link. Pay only "
                "in the official app or website that you open yourself.")


# --- Strong flag (5 points) ------------------------------------------------

_SECRET = r"(?:otp|upi\s*pin|pin(?!\s*code)|cvv|password|passcode)"
_REQUEST_PATTERNS = [re.compile(p, _F) for p in (
    # share/send/tell/... [your|the|this] OTP
    rf"\b(?:share|send|tell|give|provide|forward|read\s+out|confirm|verify|ask\s+for)\s+(?:me\s+|us\s+)?(?:(?:your|the|this|ur)\s+)?{_SECRET}\b",
    # "enter your PIN" (needs "your": "Enter OTP 4821 to log in" is normal)
    rf"\b(?:enter|type)\s+your\s+{_SECRET}\b",
    rf"\breply\s+with\s+(?:your\s+)?{_SECRET}\b",
    # Hinglish: "OTP batao / bhejo / share karo" (words must be adjacent, so
    # the warning "OTP kisi ko mat batao" is not matched)
    rf"\b{_SECRET}\s+(?:batao|bataiye|bataye|bhejo|bhejiye|share\s+karo|share\s+kijiye)\b",
)]
# Warnings like "Never share your OTP" contain the same words, so we skip a
# match if a negation appears earlier in the same sentence.
_NEGATION = re.compile(
    r"\b(?:never|not|don'?t|dont|no\s+one|nobody|won'?t|will\s+not|mat|nahi|nahin|kabhi)\b", _F
)


def _negated(text, start):
    sentence_start = max(text.rfind(c, 0, start) for c in ".!?\n") + 1
    return bool(_NEGATION.search(text[sentence_start:start]))


def asks_secret(text):
    for pattern in _REQUEST_PATTERNS:
        for m in pattern.finditer(text):
            if not _negated(text, m.start()):
                return Flag(
                    "asks_secret", m.group(0),
                    "Asks for an OTP, PIN or password. Genuine firms never do.",
                )
    return None


MESSAGE_RULES = [asks_secret, urgency, threat, prize_bait, pay_via_link]


def check_message_rules(text):
    """Run every rule; return the list of Flags found (one per rule)."""
    return [f for rule in MESSAGE_RULES if (f := rule(text))]
