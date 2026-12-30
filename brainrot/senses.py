"""Choosing the right meaning for words like "cap", "fire" or "ate".

`KeywordResolver` is the simple fallback: it scores each meaning by how many words the
sentence shares with that meaning's labelled examples. The trained model in
`brainrot.models.sense_model` replaces it once `python -m brainrot train` has been run.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Protocol, Sequence

from .lexicon import Entry, Sense

_WORD = re.compile(r"[a-z0-9']+")
STOPWORDS = frozenset(
    "a an the is are was were be been am i you he she they we it my your his her our their me him "
    "them us this that these those to of in on at for with and or but so u ur".split()
)


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class SenseResolver(Protocol):
    def resolve(self, entry: Entry, context: Sequence[str]) -> tuple[Sense, float]:
        """Return the chosen sense and a confidence between 0 and 1."""


class KeywordResolver:
    def __init__(self, examples: Sequence[tuple[str, str, str]]):
        self.bags: dict[tuple[str, str], Counter] = defaultdict(Counter)
        for term, sense, sentence in examples:
            ws = [w for w in words(sentence) if w not in term.split() and w not in STOPWORDS]
            self.bags[(term, sense)].update(ws)

    def resolve(self, entry: Entry, context: Sequence[str]) -> tuple[Sense, float]:
        ctx = set(context) - set(entry.term.split()) - STOPWORDS
        scores = []
        for s in entry.senses:
            bag = self.bags.get((entry.term, s.sense), Counter())
            scores.append((sum(1 for w in ctx if w in bag), s))
        best_score = max(score for score, _ in scores)
        if best_score == 0:
            return entry.default, 0.5
        winners = [s for score, s in scores if score == best_score]
        chosen = winners[0] if len(winners) == 1 else entry.default
        total = sum(score for score, _ in scores) or 1
        return chosen, best_score / total
