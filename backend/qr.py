"""QR handling: decode the picture in memory, read the UPI payment details,
and apply the one QR rule. Images are never written to disk, and nothing in
the QR is opened or visited."""
import os

# Must be set before cv2 loads: refuse "decompression bomb" images (a tiny
# file that expands to billions of pixels). 25 million pixels is plenty.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(25_000_000))

import re
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np

from flags import Flag

_PAYEE_ID = re.compile(r"^[\w.\-]{2,64}@[A-Za-z0-9.\-]{2,64}$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class QRReadError(Exception):
    """The image could not be read. Message is safe to show the user."""


def decode_qr(image_bytes):
    """Return the text inside the QR code in the image."""
    try:
        img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        img = None
    if img is None:
        raise QRReadError("That file isn't a readable image.")
    h, w = img.shape[:2]
    if max(h, w) > 2000:  # cap work per request: huge photos aren't needed
        k = 2000 / max(h, w)
        img = cv2.resize(img, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
    for attempt in _attempts(img):
        text = _try_decode(attempt)
        if text:
            return text
    raise QRReadError("No QR code found. Try a clearer, closer photo.")


def _try_decode(img):
    """Try two OpenCV detectors; either may succeed where the other fails."""
    for make in ("QRCodeDetector", "QRCodeDetectorAruco"):
        detector_cls = getattr(cv2, make, None)
        if detector_cls is None:
            continue
        try:
            text, _points, _ = detector_cls().detectAndDecode(img)
        except cv2.error:
            continue
        if text:
            return text
    return ""


def _attempts(img):
    """Yield the picture in a few cleaned-up versions, cheapest first.
    Phone photos are often big, blurry or noisy."""
    yield img
    h, w = img.shape[:2]
    if max(h, w) > 800:  # a smaller copy sometimes decodes better
        k = 800 / max(h, w)
        small = cv2.resize(img, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
        yield small
    else:
        small = img
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    yield cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    denoised = cv2.fastNlMeansDenoising(gray, None, 20)
    yield cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    sharp = cv2.addWeighted(gray, 2.5, cv2.GaussianBlur(gray, (0, 0), 6), -1.5, 0)
    yield cv2.threshold(sharp, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    yield cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                cv2.THRESH_BINARY, 41, 8)


def _clean(value, limit=100):
    return _CONTROL.sub("", value).strip()[:limit] or None


def parse_upi(text):
    """Read a upi://pay?... string. Returns a dict, or None if it isn't one."""
    try:
        parts = urlsplit(text.strip())
    except ValueError:
        return None
    if parts.scheme.lower() != "upi" or parts.netloc.lower() != "pay":
        return None
    query = {k.lower(): v[0] for k, v in parse_qs(parts.query).items() if v}
    payee_id = _clean(query.get("pa", ""), 130)
    if not payee_id or not _PAYEE_ID.match(payee_id):
        return None
    return {
        "payee_id": payee_id,
        "payee_name": _clean(query.get("pn", "")),
        "amount": _parse_amount(query.get("am")),
    }


def _parse_amount(raw):
    try:
        value = Decimal(raw)
    except (InvalidOperation, TypeError):
        return None
    if not value.is_finite() or value <= 0 or value > 10**9:
        return None
    return float(value)


def qr_pays_out(text, expecting_money):
    """A UPI QR only ever takes money out. If the user was told they would
    RECEIVE money, that is the classic scam."""
    if expecting_money and text.strip().lower().startswith("upi://pay"):
        stripped = text.lstrip()
        return Flag(
            "qr_pays_out", stripped[:len("upi://pay")],
            "Scanning this sends money OUT of your account. You never scan "
            "or enter a PIN to receive money.",
        )
    return None
