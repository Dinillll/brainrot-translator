"""Loading the slang lexicon, emoji meanings and rewrite templates from TSV files."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

from . import paths


@dataclass(frozen=True)
class Sense:
    term: str
    sense: str
    replacement: str
    meaning: str
    category: str

    @property
    def is_literal(self) -> bool:
        return self.sense == "literal"


@dataclass
class Entry:
    """A slang term with one or more senses."""

    term: str
    senses: list[Sense] = field(default_factory=list)

    @property
    def ambiguous(self) -> bool:
        return len(self.senses) > 1

    @property
    def default(self) -> Sense:
        # The first non-literal sense is the most common reading.
        for s in self.senses:
            if not s.is_literal:
                return s
        return self.senses[0]

    def get(self, sense: str) -> Sense | None:
        return next((s for s in self.senses if s.sense == sense), None)


@dataclass(frozen=True)
class Template:
    pattern: re.Pattern
    replacement: str
    note: str = ""


def _rows(path: Path) -> Iterator[list[str]]:
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not row or not row[0].strip() or row[0].startswith("#"):
                continue
            yield row


def normalize_key(term: str) -> str:
    """The form used for dictionary keys: lower case, single spaces, curly quotes straightened."""
    term = term.replace("\u2019", "'").replace("\u2018", "'").lower().strip()
    return re.sub(r"\s+", " ", term)


def load_senses(path: Path = paths.LEXICON_TSV) -> list[Sense]:
    seen: set[tuple[str, str]] = set()
    out: list[Sense] = []
    for row in _rows(path):
        row = (row + [""] * 5)[:5]
        term, sense, replacement, meaning, category = (c.strip() for c in row)
        key = (normalize_key(term), sense)
        if key in seen:
            continue
        seen.add(key)
        out.append(Sense(key[0], sense or "main", replacement, meaning, category or "genz"))
    return out


def group(senses: Iterable[Sense]) -> dict[str, Entry]:
    entries: dict[str, Entry] = {}
    for s in senses:
        entries.setdefault(s.term, Entry(s.term)).senses.append(s)
    return entries


def load_emoji(path: Path = paths.EMOJI_TSV) -> dict[str, str]:
    return {row[0].strip(): row[1].strip() for row in _rows(path) if len(row) >= 2}


def load_templates(path: Path = paths.TEMPLATES_TSV) -> list[Template]:
    out = []
    for row in _rows(path):
        row = (row + ["", ""])[:3]
        out.append(Template(re.compile(row[0], re.IGNORECASE), row[1], row[2]))
    return out


def load_sense_examples(path: Path = paths.SENSE_EXAMPLES_TSV) -> list[tuple[str, str, str]]:
    return [(normalize_key(r[0]), r[1].strip(), r[2].strip()) for r in _rows(path) if len(r) >= 3]


def load_common_words(path: Path = paths.COMMON_WORDS_TXT) -> dict[str, int]:
    """Everyday English words mapped to their frequency rank (0 = most common)."""
    if not path.exists():
        return {}
    words = [w.strip() for w in path.read_text(encoding="utf-8").splitlines() if w.strip()]
    return {w: i for i, w in enumerate(words)}
