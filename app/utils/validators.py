"""Pure validation/normalisation helpers (no DB access). Raise ValidationFailed on bad input."""
import re
from urllib.parse import urlparse

from app.core.exceptions import ValidationFailed

_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_DOI_PREFIX_RE = re.compile(r"^(https?://)?(dx\.)?doi\.org/", re.IGNORECASE)
_GITHUB_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def validate_url(value: str, field: str = "URL", https_only: bool = False) -> str:
    value = (value or "").strip()
    parsed = urlparse(value)
    allowed = ("https",) if https_only else ("http", "https")
    if parsed.scheme.lower() not in allowed or not parsed.netloc:
        raise ValidationFailed(f"{field} must be a valid {'https' if https_only else 'http(s)'} link.")
    if len(value) > 2048:
        raise ValidationFailed(f"{field} is too long (max 2048 characters).")
    return value


def normalize_doi(value: str | None) -> str | None:
    """Bare, lowercase DOI (B9). Empty -> None."""
    if value is None or not value.strip():
        return None
    doi = _DOI_PREFIX_RE.sub("", value.strip()).lower()
    if not _DOI_RE.match(doi):
        raise ValidationFailed("DOI must look like 10.1234/abc.")
    return doi


def normalize_email(value: str) -> str:
    """Emails are stored in lowercase (B5)."""
    email = (value or "").strip().lower()
    if "@" not in email or len(email) > 254:
        raise ValidationFailed("Enter a valid email address.")
    return email


def validate_github_username(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not _GITHUB_RE.match(value):
        raise ValidationFailed("Invalid GitHub username.")
    return value


def check_length(value: str, limit: int, field: str) -> str:
    if len(value) > limit:
        raise ValidationFailed(f"{field} is too long (max {limit} characters).")
    return value


_PAPER_LINK_RE = re.compile(r"^/papers/\d+$")  # a paper in this app, chosen from the list


def parse_reference_links(text: str | None, max_links: int) -> str | None:
    """One URL per line; each validated (https only) or an in-app paper link (/papers/<id>). Returns normalised text or None."""
    if text is None or not text.strip():
        return None
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if any(len(ln.split()) > 1 for ln in lines):
        raise ValidationFailed("Put one https link on each line.")
    if len(lines) > max_links:
        raise ValidationFailed(f"At most {max_links} reference links are allowed.")
    return "\n".join(ln if _PAPER_LINK_RE.match(ln) else validate_url(ln, "Reference link", https_only=True) for ln in lines)


def required_text(value: str | None, limit: int, field: str) -> str:
    """Stripped, non-empty text within its length limit."""
    value = check_length((value or "").strip(), limit, field)
    if not value:
        raise ValidationFailed(f"{field} is required.")
    return value
