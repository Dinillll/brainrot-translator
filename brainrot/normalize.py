"""Cleaning raw chat text before translation: quotes, stretched letters and emoji."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u00b4": "'"})
_STRETCH = re.compile(r"([a-z])\1{2,}", re.IGNORECASE)
# Rough emoji detection: pictographs, symbols, dingbats, flags, plus joiners and variation selectors.
# Joiners (U+200D) and variation selectors only count as part of an emoji, because
# Sinhala and other scripts use the joiner inside ordinary words ("ශ්‍රී").
_EMOJI = re.compile(
    "(?:["
    "\U0001F000-\U0001FAFF"
    "\u2600-\u27BF"
    "\u2B00-\u2BFF"
    "](?:[\uFE0F\u200D]|[\U0001F3FB-\U0001F3FF])*)+"
)


@dataclass
class Cleaned:
    text: str
    emoji: list[str] = field(default_factory=list)  # known emoji, in order
    runs: list[str] = field(default_factory=list)  # every emoji group exactly as typed


def straighten(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_QUOTES)


def squash_variants(word: str) -> list[str]:
    """Candidate spellings for a stretched word, most likely first.

    "brooooo" -> ["brooooo", "broo", "bro"]
    """
    if not _STRETCH.search(word):
        return [word]
    two = _STRETCH.sub(lambda m: m.group(1) * 2, word)
    one = _STRETCH.sub(lambda m: m.group(1), word)
    return [word, two, one]


def pull_emoji(text: str, known: dict[str, str]) -> Cleaned:
    """Remove emoji from the text, keeping the ones we know a meaning for, in order."""
    original = text
    runs = [m.group(0) for m in _EMOJI.finditer(original)]
    found: list[tuple[int, str]] = []
    # Longest first so multi-codepoint emoji like 😮‍💨 win over their parts.
    for emo in sorted(known, key=len, reverse=True):
        if emo in text:
            found.append((original.find(emo), emo))
            text = text.replace(emo, " ")
    text = _EMOJI.sub(" ", text)
    ordered = [e for _, e in sorted(found)]
    return Cleaned(re.sub(r"[ \t]+", " ", text).strip(), ordered, runs)


def clean(text: str, known_emoji: dict[str, str]) -> Cleaned:
    return pull_emoji(straighten(text), known_emoji)
