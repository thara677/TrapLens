import pytest
from links import (at_in_link, check_link_rules, ip_link, lookalike_domain,
                   no_https, parse_urls, risky_ending, shortened_link)


def hit(rule, text):
    f = rule(parse_urls(text))
    assert f is not None, text
    assert f.match in text  # exact text from the input
    return f


def miss(rule, text):
    assert rule(parse_urls(text)) is None, text


@pytest.mark.parametrize("text", [
    "bit.ly/xxxx", "https://tinyurl.com/abc", "Pay at t.co/Ab12 now",
    "http://cutt.ly/x",
])
def test_shortened_flags(text):
    hit(shortened_link, text)


@pytest.mark.parametrize("text", [
    "https://www.sbi.co.in/web", "https://github.com/x", "Call 1800 112 211",
    "https://bit.ly.example.org/",  # real host is example.org
])
def test_shortened_ignores_genuine(text):
    miss(shortened_link, text)


@pytest.mark.parametrize("text", [
    "http://192.168.4.5/login", "https://203.0.113.9:8080/pay",
    "visit 203.0.113.9/verify", "http://3232235777/x",
])
def test_ip_flags(text):
    hit(ip_link, text)


@pytest.mark.parametrize("text", [
    "https://example.com/1.2.3.4", "Version 1.2.3.4 installed",
    "Paid Rs 10.50 on 12.10.2025",
])
def test_ip_ignores_genuine(text):
    miss(ip_link, text)


def test_at_flags():
    f = hit(at_in_link, "http://www.sbi.co.in@evil.com/login")
    assert f.match == "http://www.sbi.co.in@evil.com/login"


@pytest.mark.parametrize("text", [
    "https://medium.com/@writer/post", "Mail me at ravi.k@gmail.com",
    "Write to john.doe@gmail.com",
])
def test_at_ignores_genuine(text):
    miss(at_in_link, text)


def test_no_https_flags_only_explicit_http():
    hit(no_https, "Open http://example.com/pay")
    miss(no_https, "Open https://example.com/pay")
    miss(no_https, "Open example.com/pay")  # scheme unknown: don't guess


@pytest.mark.parametrize("text", [
    "http://sbi-kyc-update.com", "https://sbi.co.in.verify-kyc.xyz",
    "https://hdfcbnak.com/login", "https://paytrn.com", "amaz0n-offers.in",
    "https://icici-bank-login.xyz", "https://axis-bank.in", "arnazon.in/deal",
    "https://hdfcbank.com.secure-login.top",
    "https://mparivahan.ldop.com/905065/",  # real fake traffic-fine SMS
    "https://echallan-parivahan.xyz/pay", "parivahan.gov.in.challan-pay.top",
    "https://mparivahanhelps.digital",  # real SMS: brand glued to another word
    "https://paytmrefundcare.in", "https://icicirewardpoints.top",
])
def test_lookalike_flags(text):
    hit(lookalike_domain, text)


@pytest.mark.parametrize("text", [
    "https://www.sbi.co.in/web/personal-banking", "https://onlinesbi.sbi",
    "https://bank.sbi", "https://sbicard.com/en", "https://netbanking.hdfcbank.com",
    "https://www.amazon.in/gp/help", "https://s3.amazonaws.com/f", "https://paytm.com",
    "https://maxis.com", "https://kodak.com", "https://example.com",
    "https://github.com", "https://www.irctc.co.in",
    "https://www.hdfc.bank.in/", "https://www.icici.bank.in", "https://www.axis.bank.in/sitemap",
    "https://www.kotak.bank.in", "https://onlinesbi.sbi.bank.in/",
    "https://echallan.parivahan.gov.in/index/accused-challan",
    "https://parivahan.gov.in/parivahan/", "https://vahan.parivahan.gov.in",
    "https://tnsta.gov.in", "https://morth.nic.in", "https://paytmmall.com",
    "https://lesbianrights.org", "https://subsidy.example.com",  # "sbi" inside words
    "Your SBI.Please call us",  # missing space after full stop
])
def test_lookalike_ignores_official_and_unrelated(text):
    miss(lookalike_domain, text)


def test_trailing_punctuation_is_not_part_of_the_match():
    assert parse_urls("Go to bit.ly/xxxx.")[0].text == "bit.ly/xxxx"
    assert parse_urls("(see https://a.com/x),")[0].text == "https://a.com/x"


def test_check_link_rules_collects_flags():
    ids = [f.id for f in check_link_rules(parse_urls("http://sbi-kyc.xyz/x"))]
    assert ids == ["lookalike_domain", "no_https", "risky_ending"]


@pytest.mark.parametrize("text", ["see shorturl.at/hjk12", "rb.gy/abc", "go to s.id/x.", "t.ly/Zz"])
def test_shorteners_with_unusual_endings_are_found(text):
    hit(shortened_link, text)


def test_shortener_name_inside_another_domain_is_not_matched():
    miss(shortened_link, "visit mybit.ly/x or notbit.ly")


@pytest.mark.parametrize("text", [
    "https://mparivahanhelps.digital", "win-prize.xyz/claim", "https://kyc-update.top/x",
    "http://refund-desk.icu", "https://my-parcel.online/track",
])
def test_risky_ending_flags(text):
    hit(risky_ending, text)


@pytest.mark.parametrize("text", [
    "https://www.sbi.co.in", "https://www.amazon.in/orders", "https://example.com",
    "https://www.incometax.gov.in", "https://meet.google.com/abc", "bit.ly/x",
    "https://topbank.com", "https://xyz.com",  # ending is .com, not .top/.xyz
])
def test_risky_ending_ignores_common_endings(text):
    miss(risky_ending, text)
