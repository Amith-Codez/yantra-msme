"""Input sanitization and prompt-injection isolation helpers."""

import re
import unicodedata

from app.domain.constants import MAX_NOTE_LENGTH

_HTML_TAG_RE = re.compile(r"<[^>]*>")
_WHITESPACE_RE = re.compile(r"\s+")


def sanitize_text(text: str, max_length: int = MAX_NOTE_LENGTH) -> str:
    """Strip control characters and HTML markup from untrusted user text."""
    stripped_ctrl = "".join(
        ch if (ch in ("\t", "\n", "\r") or unicodedata.category(ch)[0] != "C") else " "
        for ch in text
    )
    no_tags = _HTML_TAG_RE.sub(" ", stripped_ctrl)
    no_angles = no_tags.replace("<", " ").replace(">", " ")
    collapsed = _WHITESPACE_RE.sub(" ", no_angles).strip()
    return collapsed[:max_length]


def wrap_untrusted(
    text: str, tag: str = "technician_note", max_length: int = MAX_NOTE_LENGTH
) -> str:
    """Sanitize untrusted text and wrap inside isolation XML-style tags."""
    clean = sanitize_text(text, max_length=max_length)
    return f"<{tag}>{clean}</{tag}>"
