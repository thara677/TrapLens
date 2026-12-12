import pytest
from messages import (asks_secret, check_message_rules, pay_via_link, prize_bait,
                      threat, urgency)


def hit(rule, text):
    f = rule(text)
    assert f is not None, text
    assert f.match in text  # exact text, so the frontend can highlight it
    return f


@pytest.mark.parametrize("text", [
    "Your KYC expires today.",
    "URGENT: update your details",
    "Act now to keep your account",
    "Last chance to claim",
    "Pay within 24 hours or lose access",
    "Please verify your account immediately",
])
def test_urgency_flags(text):
    hit(urgency, text)


@pytest.mark.parametrize("text", [
    "Your order will be delivered today.",
    "Your OTP is 482913, valid for 10 minutes.",
    "If you did not make this transaction, call us immediately.",
    "Your subscription renews in 3 days.",
])
def test_urgency_ignores_genuine(text):
    assert urgency(text) is None


@pytest.mark.parametrize("text", [
    "Your account will be blocked tonight",
    "SIM will be disconnected",
    "Legal action will be taken",
    "You will be arrested",
])
def test_threat_flags(text):
    hit(threat, text)


@pytest.mark.parametrize("text", [
    "Your card has been blocked as you requested.",
    "The police station is near the market.",
    "Your appointment is confirmed for Monday.",
])
def test_threat_ignores_genuine(text):
    assert threat(text) is None


@pytest.mark.parametrize("text", [
    "Congratulations! You have won Rs 25 lakh",
    "You've won a lucky draw",
    "Claim your prize now",
    "Congratulations, you are selected for a reward",
])
def test_prize_bait_flags(text):
    hit(prize_bait, text)


@pytest.mark.parametrize("text", [
    "Congratulations on your new job!",
    "Cashback of Rs 50 credited to your wallet.",
    "Our team won the cricket match.",
])
def test_prize_bait_ignores_genuine(text):
    assert prize_bait(text) is None


@pytest.mark.parametrize("text", [
    "Please share the OTP you received",
    "Send your OTP to verify",
    "Enter your UPI PIN to receive money",
    "Tell me your CVV",
    "Reply with your password",
    "Kindly confirm your PIN",
])
def test_asks_secret_flags_requests(text):
    hit(asks_secret, text)


@pytest.mark.parametrize("text", [
    "Never share your OTP with anyone.",
    "Do not share your PIN with anyone, including bank staff.",
    "Your OTP is 482913. Don't share it with anyone.",
    "We will never ask you to share your password.",
    "Bank staff will not ask for your OTP.",
    "Use 482913 as OTP for login.",
    "Enter your PIN code to check delivery.",
    "Your PIN was changed successfully.",
])
def test_asks_secret_ignores_warnings_and_genuine(text):
    assert asks_secret(text) is None


def test_warning_then_real_request_still_flags():
    text = "Never share OTP. Now share your OTP with me."
    assert hit(asks_secret, text).match == "share your OTP"


def test_matching_is_case_insensitive_and_keeps_original_case():
    assert hit(urgency, "KYC EXPIRES TODAY").match == "EXPIRES TODAY"


def test_check_message_rules_returns_one_flag_per_rule():
    flags = check_message_rules("URGENT! Share your OTP. Urgent urgent.")
    assert [f.id for f in flags] == ["asks_secret", "urgency"]


# ---- a few Hinglish phrasings ----

@pytest.mark.parametrize("rule,text", [
    (asks_secret, "Apna OTP batao"),
    (asks_secret, "Please PIN bhejo abhi"),
    (threat, "Aapka account band ho jayega"),
    (prize_bait, "Aap ne inaam jeet liya hai"),
    (urgency, "Turant update karein"),
])
def test_hinglish_flags(rule, text):
    hit(rule, text)


@pytest.mark.parametrize("rule,text", [
    (asks_secret, "OTP kisi ko mat batao"),
    (asks_secret, "Bank kabhi aapka PIN nahi poochta."),
    (urgency, "Abhi aa raha hoon, ghar par milte hain"),
    (threat, "Mera phone band ho gaya tha"),
])
def test_hinglish_ignores_genuine(rule, text):
    assert rule(text) is None


# --- pay_via_link: money request + a link that isn't a known official site ---

@pytest.mark.parametrize("text", [
    # the two real SMSes, with personal details removed
    "Challan No. [number] issued for vehicle [number] for red light jump. "
    "Fine Rs.1000. View details and pay here: https://mparivahanhelps.digital",
    "Traffic Violation Notice. Fine Amount: \u20b91,120 You may view "
    "https://mparivahan.ldop.com/905065/ and verify the violation details.",
    "Your electricity bill is overdue. Pending bill must be paid at elec-pay.in/x",
    "Your parcel is held. Pay customs duty at https://indiapost-track.co/pay",
    "Your refund of Rs 2,340 is ready. Claim at bit.ly/rf234",
    "Pay now to avoid disconnection: https://power-bill.example.org",
])
def test_pay_via_link_flags(text):
    hit(pay_via_link, text)


@pytest.mark.parametrize("text", [
    # money words but no link: nothing to tap
    "Your electricity bill of Rs 820 is due on 15 Dec. Pay on the official app or website.",
    "Refund of Rs 499 processed to your original payment method.",
    "Fine Rs.500 for parking. Pay at the nearest traffic police station.",
    # money words, but the link is an official / government address
    "Your e-challan has been generated. Pay at https://echallan.parivahan.gov.in",
    "Your refund is being processed. Track it at https://www.amazon.in/orders",
    "Tax refund issued. Details at https://www.incometax.gov.in",
    # link but no money request
    "Join our team meeting at 4 pm: https://meet.google.com/abc-defg-hij",
    "Your internet plan renews on 20 Dec. Manage it at https://www.airtel.in",
    # "fine" as an ordinary word
    "All fine here, see photos at https://photos.example.com/trip",
])
def test_pay_via_link_ignores_genuine(text):
    assert pay_via_link(text) is None, text
