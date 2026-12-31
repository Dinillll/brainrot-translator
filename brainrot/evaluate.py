"""Scoring the translator against hand-written reference translations.

    python -m brainrot eval            # summary
    python -m brainrot eval --show     # also list every miss

Three numbers:
  exact      the share of messages translated exactly like the reference
  similarity average word-level similarity to the reference (0 to 1)
  slang_left share of slang words from the lexicon still sitting in the output
"""
from __future__ import annotations

import csv
import difflib
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .senses import words
from .translator import Translator

EVAL_TSV = paths.DATA_DIR / "eval_set.tsv"


@dataclass
class EvalReport:
    total: int = 0
    exact: int = 0
    similarity: float = 0.0
    slang_left: float = 0.0
    misses: list[tuple[str, str, str]] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "examples": self.total,
            "exact": round(self.exact / self.total, 3) if self.total else 0.0,
            "similarity": round(self.similarity, 3),
            "slang_left": round(self.slang_left, 3),
        }


def load_eval_set(path: Path = EVAL_TSV) -> list[tuple[str, str]]:
    rows = []
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) >= 2 and row[0].strip() and not row[0].startswith("#"):
                rows.append((row[0].strip(), row[1].strip()))
    return rows


def evaluate(translator: Translator, rows: list[tuple[str, str]] | None = None) -> EvalReport:
    rows = rows if rows is not None else load_eval_set()
    slang = {t for t, e in translator.entries.items()
             if " " not in t and len(t) > 2 and not any(s.is_literal for s in e.senses) and t not in translator.common}
    report = EvalReport(total=len(rows))
    sims, left = [], []
    for text, expected in rows:
        got = translator.translate(text).output
        if got == expected:
            report.exact += 1
        else:
            report.misses.append((text, expected, got))
        sims.append(difflib.SequenceMatcher(None, words(got), words(expected)).ratio())
        out_words = words(got)
        left.append(sum(w in slang for w in out_words) / max(len(out_words), 1))
    report.similarity = sum(sims) / len(sims) if sims else 0.0
    report.slang_left = sum(left) / len(left) if left else 0.0
    return report
