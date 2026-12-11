import io

import pytest
from helpers import blank_png, qr_png
from qr import QRReadError, decode_qr, parse_upi, qr_pays_out
from scoring import check_qr
from validation import ValidationError

UPI = "upi://pay?pa=shop@okbank&pn=Ravi%20Stores&am=250.50&cu=INR"


def test_decode_roundtrip():
    assert decode_qr(qr_png(UPI)) == UPI


def test_decode_errors_are_user_safe():
    with pytest.raises(QRReadError):
        decode_qr(b"not an image")
    with pytest.raises(QRReadError):
        decode_qr(blank_png())


def test_parse_upi_reads_details():
    assert parse_upi(UPI) == {"payee_id": "shop@okbank",
                              "payee_name": "Ravi Stores", "amount": 250.5}


def test_parse_upi_missing_optional_parts():
    assert parse_upi("upi://pay?pa=a.b@ybl") == {
        "payee_id": "a.b@ybl", "payee_name": None, "amount": None}


@pytest.mark.parametrize("text", [
    "https://example.com", "upi://pay?pn=NoId", "upi://pay?pa=notanid",
    "upi://mandate?pa=a@b", "", "upi://pay?pa=<script>@x",
])
def test_parse_upi_rejects_non_upi(text):
    assert parse_upi(text) is None


@pytest.mark.parametrize("am", ["-5", "0", "abc", "nan", "inf", "1e99"])
def test_bad_amounts_become_null(am):
    assert parse_upi(f"upi://pay?pa=ab@bank&am={am}")["amount"] is None


def test_name_is_cleaned_and_capped():
    d = parse_upi("upi://pay?pa=ab@bank&pn=" + "X%00Y" * 200)
    assert "\x00" not in d["payee_name"] and len(d["payee_name"]) <= 100


def test_expecting_money_with_upi_is_strong_flag():
    r = check_qr(UPI, expecting_money=True)
    assert r["verdict"] == "high_risk"
    assert [f["id"] for f in r["red_flags"]] == ["qr_pays_out"]
    assert r["red_flags"][0]["match"] == "upi://pay"
    assert r["red_flags"][0]["match"] in r["checked_text"]
    assert r["qr"]["payee_id"] == "shop@okbank"
    assert r["next_steps"] == ["dont_pay", "verify_official", "report_1930"]  # no link to tap


def test_normal_shop_payment_is_not_flagged():
    r = check_qr(UPI, expecting_money=False)
    assert r["verdict"] == "no_warning_signs" and r["red_flags"] == []
    assert r["qr"]["payee_name"] == "Ravi Stores"


def test_qr_rule_ignores_non_payment_text():
    assert qr_pays_out("https://example.com", True) is None


def test_qr_with_link_uses_link_rules():
    r = check_qr("http://sbi-kyc-update.com/x", expecting_money=False)
    assert r["verdict"] == "high_risk" and r["qr"] is None


def test_qr_with_nothing_checkable_is_rejected():
    with pytest.raises(ValidationError):
        check_qr("hello", False)


# ---- the HTTP route ----

def send(client, png, expecting="yes", name="q.png"):
    return client.post("/api/check-qr", data={
        "image": (io.BytesIO(png), name), "expecting_money": expecting},
        content_type="multipart/form-data")


def test_route_returns_agreed_format(client):
    d = send(client, qr_png(UPI)).get_json()
    assert set(d) == {"input_type", "verdict", "checked_text",
                      "red_flags", "next_steps", "qr"}
    assert d["input_type"] == "qr" and d["verdict"] == "high_risk"
    assert d["qr"] == {"payee_id": "shop@okbank", "payee_name": "Ravi Stores",
                       "amount": 250.5}


def test_route_expecting_no_is_clean(client):
    assert send(client, qr_png(UPI), "no").get_json()["verdict"] == "no_warning_signs"


def test_route_bad_requests(client):
    assert client.post("/api/check-qr", data={"expecting_money": "yes"}).status_code == 400
    assert send(client, qr_png(UPI), "maybe").status_code == 400
    assert send(client, b"GIF89a....").status_code == 400
    assert send(client, b"").status_code == 400
    r = send(client, blank_png())
    assert r.status_code == 400 and list(r.get_json()) == ["error"]


def test_route_rejects_oversize(client):
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024 + 10)
    assert send(client, big).status_code == 413


def test_qr_holding_a_link_still_says_dont_click():
    r = check_qr("http://sbi-kyc-update.com/x", expecting_money=False)
    assert "dont_click" in r["next_steps"]


# ---- real-world picture quality ----
import cv2
import numpy as np


def _base(module_px=6):
    img = cv2.QRCodeEncoder.create().encode(UPI)
    img = cv2.resize(img, None, fx=module_px, fy=module_px, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def _jpg(img, q=50):
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()


def _rotated(img, angle):
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    return cv2.warpAffine(img, m, (w, h), borderValue=(255, 255, 255))


def test_reads_rotated_noisy_dark_and_blurry_pictures():
    base = _base()
    noisy = np.clip(base + np.random.default_rng(1).normal(0, 40, base.shape), 0, 255).astype(np.uint8)
    cases = {
        "rotated": _rotated(base, 30),
        "noisy": noisy,
        "dark": (base * 0.45).astype(np.uint8),
        "slightly blurry": cv2.GaussianBlur(base, (0, 0), 2),
    }
    for name, img in cases.items():
        assert decode_qr(_jpg(img)) == UPI, name


def test_reads_small_qr_inside_a_large_photo():
    scene = np.full((3000, 2400, 3), 190, np.uint8)
    scene[1000:1700, 800:1500] = cv2.resize(_base(), (700, 700))
    assert decode_qr(_jpg(scene)) == UPI


def test_huge_picture_without_qr_fails_fast_and_cleanly():
    import time
    noise = np.random.default_rng(3).integers(0, 255, (3000, 4000, 3), dtype=np.uint8)
    start = time.time()
    with pytest.raises(QRReadError):
        decode_qr(_jpg(noise))
    assert time.time() - start < 10
