"""Link rules. We only READ the text of a link: nothing here ever opens,
fetches or resolves it (no network code is imported).

Flow: find link-like pieces in the text -> split each into parts -> each rule
looks at the parts and returns a Flag or None.
"""
import ipaddress
import re
from collections import namedtuple
from urllib.parse import urlsplit

from flags import Flag

Parsed = namedtuple("Parsed", "text scheme host has_userinfo")

# ---- Data lists (edit here, not in the rules) ------------------------------

# Public URL shorteners. Company shorteners (amzn.to etc.) are left out.
SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy",
    "ow.ly", "shorturl.at", "tiny.cc", "rebrand.ly", "bl.ink", "s.id",
    "v.gd", "t.ly", "buff.ly",
}

# Brand -> (words that name it, official domains).
# Domains below were checked on 2026-12-11 by loading each site (see README).
# Banks are moving to *.bank.in, so both old and .bank.in names are listed.
# A genuine domain missing here causes a false alarm: re-check before the demo.
BRANDS = {
    "SBI": (["sbi"], ["sbi.co.in", "onlinesbi.sbi",
                      "sbicard.com", "sbilife.co.in", "sbimf.com", "sbi",
                      "sbi.bank.in"]),
    "HDFC Bank": (["hdfc"], ["hdfcbank.com", "hdfc.com", "hdfclife.com",
                             "hdfcergo.com", "hdfcsec.com", "hdfcfund.com",
                             "hdfc.bank.in"]),
    "ICICI Bank": (["icici"], ["icicibank.com", "icicidirect.com",
                               "icicilombard.com", "iciciprulife.com",
                               "icicipruamc.com", "icici.bank.in"]),
    "Axis Bank": (["axisbank"], ["axisbank.com", "axismf.com",
                                 "axisdirect.in", "axis.bank.in"]),
    "Kotak": (["kotak"], ["kotak.com", "kotaksecurities.com", "kotak.bank.in"]),
    "Paytm": (["paytm"], ["paytm.com", "paytmmall.com", "paytmpayments.com"]),
    "PhonePe": (["phonepe"], ["phonepe.com"]),
    "IRCTC": (["irctc"], ["irctc.co.in"]),
    # Govt transport / e-Challan: fake traffic-fine links are a common scam.
    # Real services sit under parivahan.gov.in; state transport sites use
    # gov.in / nic.in, which only government bodies can register.
    "Parivahan (e-Challan)": (["parivahan", "mparivahan", "echallan"],
                              ["parivahan.gov.in", "gov.in", "nic.in"]),
    "Amazon": (["amazon"], ["amazon.in", "amazon.com", "amazonpay.in",
                            "amazonaws.com"]),
}
_SUFFIXES = ("", "bank", "net", "online", "card", "pay", "secure", "kyc",
             "login", "care", "india")

# Only these endings count for scheme-less text like "bit.ly/x". Keeps
# "Your SBI.Please call" from being read as a web address.
_TLDS = ("com|in|co|net|org|info|xyz|top|online|site|club|live|shop|link|app|"
         "bank|sbi|gov|edu|ly|to|me|cc|io|ru|cn|tk|ml|ga|cf|gq|icu|vip|work|"
         "click|support|store|tech|biz|us|uk|digital")

# Known shorteners are matched by exact name, whatever their ending
# (shorturl.at, rb.gy, s.id ...), so they don't depend on the _TLDS list.
_SHORT_HOSTS = "|".join(re.escape(h) for h in sorted(SHORTENERS))

_URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']+"                       # with scheme / www
    r"|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?/[^\s<>\"']*"      # bare IP + path
    r"|(?:(?<![a-z0-9.-])(?:" + _SHORT_HOSTS + r")"            # known shorteners
    r"|\b(?:[a-z0-9-]+\.)+(?:" + _TLDS + r"))"                 # or bare domain
    r"(?![a-z0-9-])(?:[/:?#][^\s<>\"']*)?",
    re.IGNORECASE,
)
_TRAILING = ".,;:!?)]}'\""


# ---- Finding and splitting links -------------------------------------------

def parse_url(raw):
    """Split one link into parts, or None if it can't be read."""
    explicit = "://" in raw
    try:
        parts = urlsplit(raw if explicit else "//" + raw)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if not host:
        return None
    scheme = parts.scheme.lower() if explicit else ""
    return Parsed(raw, scheme, host, "@" in parts.netloc and explicit)


def parse_urls(text):
    found = (m.group(0).rstrip(_TRAILING) for m in _URL_RE.finditer(text))
    return [p for p in map(parse_url, found) if p]


# ---- Rules: list of Parsed in, Flag or None out ----------------------------

def _flag(flag_id, url, reason):
    return Flag(flag_id, url.text, reason)


def shortened_link(urls):
    for u in urls:
        if u.host in SHORTENERS:
            return _flag("shortened_link", u, "Hides where the link really goes.")
    return None


def _is_ip(host):
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    return bool(re.fullmatch(r"\d{8,10}|0x[0-9a-f]+", host))  # decimal / hex IPs


def ip_link(urls):
    for u in urls:
        if _is_ip(u.host):
            return _flag("ip_link", u,
                         "Real sites use a name, not a raw number address.")
    return None


def at_in_link(urls):
    for u in urls:
        if u.has_userinfo:
            return _flag("at_in_link", u,
                         "Everything before the @ is ignored: the link really "
                         "goes to the part after it.")
    return None


def no_https(urls):
    for u in urls:
        if u.scheme == "http":
            return _flag("no_https", u,
                         "Not encrypted. Don't type anything private here.")
    return None


# -- lookalike_domain --

_HOMOGLYPH_A = [("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l"), ("3", "e"), ("5", "s")]
_HOMOGLYPH_B = _HOMOGLYPH_A[:3] + [("1", "i")] + _HOMOGLYPH_A[4:]


def _variants(token):
    out = {token}
    for table in (_HOMOGLYPH_A, _HOMOGLYPH_B):
        t = token
        for old, new in table:
            t = t.replace(old, new)
        out.add(t)
    return out


def _distance_le_1(a, b):
    """True if a can become b with one edit (insert, delete, swap, transpose)."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) <= 1:
            return True
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _is_official(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)


def _imitates(host, names):
    targets = {n + s for n in names for s in _SUFFIXES}
    for label in host.split("."):
        tokens = label.split("-")
        pieces = tokens + [a + b for a, b in zip(tokens, tokens[1:])]  # "axis-bank"
        for piece in pieces:
            for v in _variants(piece):
                if v in targets:
                    return True
                # brand glued to other words ("mparivahanhelps"): only for
                # names of 5+ letters, so "sbi" inside an ordinary word is fine
                if any(len(n) >= 5 and n in v for n in names):
                    return True
                # typo catching only for longer names, so "kodak" != "kotak"
                if len(v) >= 7 and any(len(t) >= 7 and _distance_le_1(v, t)
                                       for t in targets):
                    return True
    return False


def lookalike_domain(urls):
    for u in urls:
        for brand, (names, official) in BRANDS.items():
            if not _is_official(u.host, official) and _imitates(u.host, names):
                return _flag("lookalike_domain", u,
                             f"Looks like {brand}'s website but is not its "
                             "official address.")
    return None


# -- risky_ending --
# Endings that are very cheap to register and common in scam campaigns.
# Weak flag only: some honest sites use them too.
RISKY_ENDINGS = {
    "xyz", "top", "icu", "digital", "tk", "ml", "ga", "cf", "gq", "click",
    "vip", "work", "buzz", "cyou", "sbs", "cfd", "rest", "monster", "lol",
    "online", "site", "support",
}


def risky_ending(urls):
    for u in urls:
        if not _is_ip(u.host) and u.host.rsplit(".", 1)[-1] in RISKY_ENDINGS:
            return _flag("risky_ending", u,
                         f"Ends in .{u.host.rsplit('.', 1)[-1]}, a cheap web "
                         "address ending that scammers often use.")
    return None


# Government-only endings: anyone else cannot register these.
GOVT_DOMAINS = ("gov.in", "nic.in")


def is_official(host):
    """True if host belongs to a known brand or to the government."""
    return (_is_official(host, GOVT_DOMAINS)
            or any(_is_official(host, off) for _, off in BRANDS.values()))


LINK_RULES = [lookalike_domain, shortened_link, ip_link, at_in_link, no_https,
              risky_ending]


def check_link_rules(urls):
    return [f for rule in LINK_RULES if (f := rule(urls))]
