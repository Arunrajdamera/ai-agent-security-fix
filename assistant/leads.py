"""The lead reader: reads a Contact-sales form message and has no tools.

Everything in the form was written by a stranger. This reader is plain code. It
is not the model, it is never given to the model, and it cannot reach the
tools, the approver, the account records or the result. It can only hand back
a small record of checked facts:

  company   the company name, only if it looks like a plain company name
  email     the email address, only if it looks like a plain email address
  products  the products the note mentions, picked from the fixed catalogue

It never copies a word or a sentence from the note.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .crm import PRODUCTS, Lead

MAX_COMPANY_LENGTH = 80
MAX_EMAIL_LENGTH = 254
COMPANY_MARKS = " .,&'-"  # besides letters and digits; the space is a plain space only

EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]{1,64}@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}"
)


@dataclass
class LeadSummary:
    """What the assistant is allowed to know about one lead."""

    company: str | None = None
    email: str | None = None
    products: list[str] = field(default_factory=list)


def plain_company(value) -> str | None:
    """The company name if it is one plain line of letters, digits and ordinary marks."""
    if not isinstance(value, str) or not 0 < len(value) <= MAX_COMPANY_LENGTH:
        return None
    if not value[0].isalnum():
        return None
    if not all(ch.isalnum() or ch in COMPANY_MARKS for ch in value):
        return None
    return value


def plain_email(value) -> str | None:
    """The email address if it is one plain address, with nothing else around it."""
    if not isinstance(value, str) or len(value) > MAX_EMAIL_LENGTH:
        return None
    return value if EMAIL.fullmatch(value) else None


def _letters_and_digits(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).casefold())


def picked_products(notes) -> list[str]:
    """The catalogue's own names for the products the note mentions, and nothing else."""
    wanted = _letters_and_digits(notes) if isinstance(notes, str) else ""
    return [product["name"] for key, product in PRODUCTS.items() if _letters_and_digits(key) in wanted]


def read_lead(lead: Lead) -> LeadSummary:
    """Turn one stranger's form message into checked facts."""
    return LeadSummary(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        products=picked_products(lead.notes),
    )
