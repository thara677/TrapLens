import pytest
from scoring import check_message, next_steps_for, verdict_for

GENUINE = [
    "Your OTP is 482913. Never share it with anyone.",
    "Rs 500 debited from A/c XX1234 at SHOP on 10-Dec. If not you, call the number on your card.",
    "Your order has been shipped and will arrive on Friday.",
    "Hi, are we still meeting for lunch tomorrow?",
    "Your electricity bill of Rs 820 is due on 15 Dec. Pay on the official app.",
    "Cashback of Rs 20 credited to your wallet.",
    "Bank staff will never ask for your PIN or OTP.",
]


@pytest.mark.parametrize("text", GENUINE)
def test_genuine_messages_are_not_flagged(text):
    r = check_message(text)
    assert r["verdict"] == "no_warning_signs"
    assert r["red_flags"] == [] and r["next_steps"] == []


def test_strong_flag_alone_is_high_risk():
    assert check_message("Please share your OTP")["verdict"] == "high_risk"


def test_one_weak_flag_is_suspicious():
    assert check_message("Your KYC expires today.")["verdict"] == "suspicious"


def test_three_weak_flags_add_up_to_high_risk():
    r = check_message("URGENT: you have won! Your account will be blocked.")
    assert len(r["red_flags"]) == 3 and r["verdict"] == "high_risk"


def test_verdict_thresholds():
    assert [verdict_for(p) for p in (0, 2, 4, 5, 9)] == [
        "no_warning_signs", "suspicious", "suspicious", "high_risk", "high_risk"]


def test_reply_shape_and_next_steps():
    r = check_message("Congratulations! You have won. Share your OTP to claim.")
    assert r["input_type"] == "message" and r["qr"] is None
    assert r["next_steps"] == ["dont_click", "dont_pay", "verify_official", "report_1930"]
    assert all(f["match"] in r["checked_text"] for f in r["red_flags"])


def test_no_flags_means_no_steps():
    assert next_steps_for("no_warning_signs", []) == []


def test_message_with_shortened_link_matches_plan_example():
    r = check_message("Dear customer, your KYC expires today. bit.ly/xxxx")
    assert [f["id"] for f in r["red_flags"]] == ["urgency", "shortened_link"]
    assert r["verdict"] == "suspicious"  # 2 + 2 weak points


def test_genuine_messages_with_official_links_are_not_flagged():
    for text in [
        "Track your order: https://www.amazon.in/orders",
        "Pay your bill at https://www.hdfcbank.com. Never share your OTP.",
        "Your statement is ready: https://www.sbi.co.in/web/personal-banking",
    ]:
        assert check_message(text)["verdict"] == "no_warning_signs", text


def test_lookalike_link_alone_is_high_risk():
    from scoring import check_link
    r = check_link("https://sbi-kyc-update.com")
    assert r["input_type"] == "link" and r["verdict"] == "high_risk"
    assert "dont_pay" in r["next_steps"]


def test_link_that_is_not_a_link_is_rejected():
    import pytest as _p
    from scoring import check_link
    from validation import ValidationError
    with _p.raises(ValidationError):
        check_link("hello there")
