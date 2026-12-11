"""Checks the request body. Pure functions: no Flask, easy to unit-test."""
from config import ALLOWED_TYPES, MAX_CONTENT_CHARS


class ValidationError(Exception):
    """Raised with a message that is safe to show to the user."""


def validate_check_request(data):
    """Return (input_type, content) or raise ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError("Send a JSON object with 'type' and 'content'.")

    input_type = data.get("type")
    if input_type not in ALLOWED_TYPES:
        raise ValidationError("'type' must be 'message' or 'link'.")

    content = data.get("content")
    if not isinstance(content, str):
        raise ValidationError("'content' must be text.")
    content = content.strip()
    if not content:
        raise ValidationError("'content' is empty. Paste something to check.")
    if len(content) > MAX_CONTENT_CHARS:
        raise ValidationError(
            f"'content' is too long (max {MAX_CONTENT_CHARS} characters)."
        )
    return input_type, content


_IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"BM", b"RIFF")  # PNG, JPEG, BMP, WebP


def validate_qr_request(form, files):
    """Return (image_bytes, expecting_money: bool) or raise ValidationError."""
    upload = files.get("image")
    if upload is None:
        raise ValidationError("Attach a QR image in the 'image' field.")
    data = upload.read()
    if not data:
        raise ValidationError("The image is empty.")
    if not data.startswith(_IMAGE_MAGIC):
        raise ValidationError("Upload a PNG or JPEG picture of the QR code.")
    answer = (form.get("expecting_money") or "").strip().lower()
    if answer not in ("yes", "no"):
        raise ValidationError("'expecting_money' must be 'yes' or 'no'.")
    return data, answer == "yes"
