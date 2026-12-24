"""Text detectors for the extended protection filters.

Pure functions only — message handling lives in bot-26.py. All detectors are
dependency-free and safe on empty input.
"""

import re

_INVITE_RE = re.compile(
    r"(?:t\.me|telegram\.me)/(?:joinchat/|\+)[A-Za-z0-9]+",
    re.IGNORECASE,
)
_HASHTAG_RE = re.compile(r"(?<!\w)#[^\s#]{1,100}", re.UNICODE)

# Letters that distinguish Persian text from Arabic:
# پ U+067E، چ U+0686، ژ U+0698، گ U+06AF، ی U+06CC، ک U+06A9
_PERSIAN_LETTERS = frozenset("پچژگیک")


def contains_invite_link(text):
    """True when the text holds a Telegram group invite link."""
    return bool(_INVITE_RE.search(str(text or "")))


def has_hashtags(text):
    """True when the text contains at least one #hashtag."""
    return bool(_HASHTAG_RE.search(str(text or "")))


def has_persian(text):
    """True when the text uses Persian-specific letters."""
    return any(char in _PERSIAN_LETTERS for char in str(text or ""))
