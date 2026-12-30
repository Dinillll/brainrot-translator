"""A trained model that picks the meaning of words like "cap", "fire" or "ate" from context.

Each labelled example sentence becomes a set of features: the word itself, the words
around it (with their position) and the other words in the sentence. A logistic
regression learns which features point to which meaning. At prediction time only the
meanings listed for that word are considered.

The model is retrained from the database whenever new labelled examples arrive, so it
learns from user corrections.
"""
from __future__ import annotations

import pickle
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from ..lexicon import Entry, Sense
from ..senses import STOPWORDS, words

MODEL_VERSION = 1


def features(term: str, sentence_words: Sequence[str]) -> dict[str, float]:
    """Context features for one occurrence of `term` in a sentence."""
    t = term.split()
    feats: dict[str, float] = {f"term={term}": 1.0}
    pos = next((i for i in range(len(sentence_words)) if list(sentence_words[i:i + len(t)]) == t), None)
    if pos is None:
        pos, end = len(sentence_words), len(sentence_words)
    else:
        end = pos + len(t)
    for k in (1, 2, 3):
        left = sentence_words[pos - k] if pos - k >= 0 else "<s>"
        right = sentence_words[end + k - 1] if end + k - 1 < len(sentence_words) else "</s>"
        feats[f"{term}|L{k}={left}"] = 1.0
        feats[f"{term}|R{k}={right}"] = 1.0
        feats[f"L{k}={left}"] = 0.5
        feats[f"R{k}={right}"] = 0.5
    for w in sentence_words:
        if w in t or w in STOPWORDS:
            continue
        feats[f"{term}|ctx={w}"] = 1.0
        feats[f"ctx={w}"] = 0.3
    feats[f"{term}|len={min(len(sentence_words), 8)}"] = 1.0
    return feats


@dataclass
class SenseModel:
    """Scikit-learn logistic regression over context features, labels are "term::sense"."""

    vectorizer: object = None
    classifier: object = None
    labels: list[str] = field(default_factory=list)
    trained_at: float = 0.0
    n_examples: int = 0
    metrics: dict = field(default_factory=dict)
    version: int = MODEL_VERSION

    # -- training ------------------------------------------------------------
    @classmethod
    def train(cls, examples: Sequence[tuple[str, str, str]], c: float = 4.0) -> "SenseModel":
        from sklearn.feature_extraction import DictVectorizer
        from sklearn.linear_model import LogisticRegression

        X_dicts, y = cls._dataset(examples)
        if len(set(y)) < 2:
            raise ValueError("need examples for at least two meanings to train")
        vec = DictVectorizer()
        X = vec.fit_transform(X_dicts)
        clf = LogisticRegression(C=c, max_iter=2000)
        clf.fit(X, y)
        model = cls(vec, clf, list(clf.classes_), time.time(), len(y))
        model.metrics = {"train_accuracy": round(float(clf.score(X, y)), 3)}
        return model

    @staticmethod
    def _dataset(examples):
        X_dicts, y = [], []
        for term, sense, sentence in examples:
            X_dicts.append(features(term, words(sentence)))
            y.append(f"{term}::{sense}")
        return X_dicts, y

    @classmethod
    def cross_validate(cls, examples: Sequence[tuple[str, str, str]], folds: int = 5, seed: int = 7) -> dict:
        """Accuracy on held-out examples, compared with always picking the most common meaning."""
        import random

        rows = list(examples)
        random.Random(seed).shuffle(rows)
        correct = baseline_correct = total = 0
        for f in range(folds):
            test = rows[f::folds]
            train = [r for i, r in enumerate(rows) if i % folds != f]
            model = cls.train(train)
            majority = Counter((t, s) for t, s, _ in train)
            for term, sense, sentence in test:
                senses = {s for (t, s) in majority if t == term} | {sense}
                fake = Entry(term, [Sense(term, s, "", "", "") for s in sorted(senses)])
                pred, _ = model.resolve(fake, words(sentence))
                correct += pred.sense == sense
                top = max(senses, key=lambda s: majority.get((term, s), 0))
                baseline_correct += top == sense
                total += 1
        return {
            "examples": total,
            "accuracy": round(correct / total, 3) if total else 0.0,
            "majority_baseline": round(baseline_correct / total, 3) if total else 0.0,
        }

    # -- prediction ------------------------------------------------------------
    def resolve(self, entry: Entry, context: Sequence[str]) -> tuple[Sense, float]:
        if not entry.ambiguous:
            return entry.senses[0], 1.0
        X = self.vectorizer.transform([features(entry.term, list(context))])
        probs = self.classifier.predict_proba(X)[0]
        by_label = dict(zip(self.labels, probs))
        scored = [(by_label.get(f"{entry.term}::{s.sense}"), s) for s in entry.senses]
        known = [(p, s) for p, s in scored if p is not None]
        if not known:
            return entry.default, 0.5
        total = sum(p for p, _ in known) or 1.0
        p, best = max(known, key=lambda ps: ps[0])
        return best, p / total

    # -- saving ------------------------------------------------------------------
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load(cls, path: Path) -> "SenseModel | None":
        if not path.exists():
            return None
        with open(path, "rb") as fh:
            model = pickle.load(fh)
        return model if getattr(model, "version", None) == MODEL_VERSION else None
