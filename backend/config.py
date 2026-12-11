"""Settings in one place, so limits are easy to find and explain."""

# Longest message/link we accept (characters). Real scam texts are short.
MAX_CONTENT_CHARS = 5000

# Biggest request body Flask will accept at all (bytes). 5 MB leaves room for
# a QR photo later. Anything larger is rejected before we read it.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

ALLOWED_TYPES = ("message", "link")
