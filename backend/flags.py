"""The one shared shape for a red flag (id, exact matched text, reason)."""
from collections import namedtuple

Flag = namedtuple("Flag", "id match reason")
