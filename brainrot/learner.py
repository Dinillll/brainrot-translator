"""How the translator learns from the people using it.

Three ways in:

* ``teach``: someone tells it what a word means ("gyatt" = "wow"). Saved straight away.
* ``correct``: someone fixes a translation. The fix is lined up word by word against the
  original text. A new slang word is learned at once; a different meaning for a word it
  already knows needs ``promote_after`` matching corrections first, so one odd fix can't
  overwrite good data. If the fix shows which meaning of a two-meaning word was right
  ("cap" = hat, not lie), the sentence becomes a new training example and the meaning
  model is retrained on the spot.
* ``confirm``: someone marks a translation as good. The meanings it chose become training
  examples too, so the model gets more confident on real messages.
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path

from . import normalize, paths
from .db import Database
from .senses import words
from .training import retrain_senses
from .translator import Translator

MAX_SOURCE_SPAN = 4
MAX_TARGET_SPAN = 8


@dataclass
class LearnResult:
    learned_terms: list[tuple[str, str]] = field(default_factory=list)
    pending: list[tuple[str, str, int]] = field(default_factory=list)
    new_examples: list[tuple[str, str]] = field(default_factory=list)
    retrained: bool = False

    def to_dict(self) -> dict:
        return {
            "learned_terms": [{"term": t, "replacement": r} for t, r in self.learned_terms],
            "pending": [{"term": t, "replacement": r, "votes": v} for t, r, v in self.pending],
            "new_examples": [{"term": t, "sense": s} for t, s in self.new_examples],
            "retrained": self.retrained,
        }


class Learner:
    def __init__(
        self,
        db: Database,
        translator: Translator,
        models_dir: Path = paths.MODELS_DIR,
        promote_after: int = 2,
        retrain: bool = True,
    ):
        self.db = db
        self.translator = translator
        self.models_dir = models_dir
        self.promote_after = promote_after
        self.retrain = retrain

    # -- direct teaching --------------------------------------------------------
    def teach(self, term: str, replacement: str, meaning: str = "", example: str = "") -> LearnResult:
        self.db.add_term(term, replacement.strip(), meaning=meaning or replacement, source="user")
        self.db.vote_candidate(term, replacement.strip())
        self.db.mark_promoted(term, replacement.strip())
        self.translator.reload()
        return LearnResult(learned_terms=[(term.lower().strip(), replacement.strip())])

    # -- corrections ---------------------------------------------------------------
    def correct(self, text: str, corrected: str, model_output: str | None = None,
                translation_id: int | None = None) -> LearnResult:
        if model_output is None:
            model_output = self.translator.translate(text).output
        self.db.add_feedback(text, model_output, corrected=corrected, translation_id=translation_id)

        result = LearnResult()
        source = words(normalize.clean(text, self.translator.emoji).text)
        target = words(corrected)
        matcher = difflib.SequenceMatcher(None, source, target, autojunk=False)
        sentence = " ".join(source)
        for op, i1, i2, j1, j2 in matcher.get_opcodes():
            if op == "equal":
                self._kept_as_is(source[i1:i2], sentence, result)
            elif op == "replace" and i2 - i1 <= MAX_SOURCE_SPAN and j2 - j1 <= MAX_TARGET_SPAN:
                self._learn_span(source[i1:i2], target[j1:j2], sentence, result)
        self._finish(result)
        return result

    def _kept_as_is(self, kept: list[str], sentence: str, result: LearnResult) -> None:
        """A two-meaning word left unchanged in the fix was meant literally ("nice cap")."""
        for w in kept:
            entry = self.translator.entries.get(w)
            if entry and entry.ambiguous and entry.get("literal"):
                self.db.add_sense_example(w, "literal", sentence, source="correction")
                result.new_examples.append((w, "literal"))

    def _learn_span(self, src: list[str], tgt: list[str], sentence: str, result: LearnResult) -> None:
        # Try the longest known phrase inside the source span first ("no cap" before "cap").
        replacement = " ".join(tgt)
        for n in range(len(src), 0, -1):
            for start in range(0, len(src) - n + 1):
                term = " ".join(src[start:start + n])
                entry = self.translator._lookup(term)
                if entry is None:
                    continue
                if n < len(src):
                    break  # a known word inside a longer unknown span; handle as a whole below
                if self._match_sense(entry, replacement, sentence, result):
                    return
                self._vote(term, replacement, result, known=True)
                return
        term = " ".join(src)
        if all(w in self.translator.common for w in src):
            return  # ordinary words reworded; nothing slang to learn
        self._vote(term, replacement, result, known=False)

    def _match_sense(self, entry, replacement: str, sentence: str, result: LearnResult) -> bool:
        """If the fix equals one of the word's existing meanings, record which one was right."""
        wanted = replacement.lower()
        for s in entry.senses:
            options = {s.replacement.lower().rstrip("."), s.term} if s.is_literal else {s.replacement.lower().rstrip(".")}
            if wanted in options:
                if entry.ambiguous:
                    self.db.add_sense_example(entry.term, s.sense, sentence, source="correction")
                    result.new_examples.append((entry.term, s.sense))
                return True
        return False

    def _vote(self, term: str, replacement: str, result: LearnResult, known: bool) -> None:
        votes = self.db.vote_candidate(term, replacement)
        if not known or votes >= self.promote_after:
            entry = self.translator._lookup(term)
            sense = "main"
            if entry is not None:
                # Replace the default slang meaning, keep any literal meaning.
                sense = next((s.sense for s in entry.senses if not s.is_literal), "main")
            self.db.add_term(term, replacement, meaning=replacement, sense=sense,
                             source="correction", confidence=min(1.0, 0.5 + 0.25 * votes))
            self.db.mark_promoted(term, replacement)
            result.learned_terms.append((term, replacement))
        else:
            result.pending.append((term, replacement, votes))

    # -- confirmations ---------------------------------------------------------------
    def confirm(self, text: str, translation_id: int | None = None) -> LearnResult:
        t = self.translator.translate(text)
        self.db.add_feedback(text, t.output, rating=1, translation_id=translation_id)
        result = LearnResult()
        sentence = " ".join(words(normalize.clean(text, self.translator.emoji).text))
        for c in t.changes:
            entry = self.translator._lookup(c.original.lower())
            if entry and entry.ambiguous:
                self.db.add_sense_example(entry.term, c.sense, sentence, source="confirmed")
                result.new_examples.append((entry.term, c.sense))
        self._finish(result)
        return result

    def _finish(self, result: LearnResult) -> None:
        if result.new_examples and self.retrain:
            self.translator.set_resolver(retrain_senses(self.db, self.models_dir))
            result.retrained = True
        if result.learned_terms or result.new_examples:
            self.translator.reload()
