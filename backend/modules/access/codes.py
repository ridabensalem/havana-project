"""A guest has a code in the audit trail, never a name and never the real id."""

import hashlib
from uuid import UUID

# Without signs that look or sound alike.
SIGNS = "3479ACDEFHJKMNPQRTUVWXY"
LENGTH = 6


def code(letter: str, item: UUID) -> str:
    """The same code each time. The real ids are random, so nobody can work one out."""
    number = int.from_bytes(hashlib.sha256(item.bytes).digest())
    signs = []
    for _ in range(LENGTH):
        number, place = divmod(number, len(SIGNS))
        signs.append(SIGNS[place])
    return f"{letter}-{''.join(signs)}"
