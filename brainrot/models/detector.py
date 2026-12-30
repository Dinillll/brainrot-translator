"""A trained model that guesses whether an unfamiliar word is slang.

It looks at the letters inside a word (character n-grams), learned from every slang term
in the database against everyday English words. Words it flags are collected so the
translator can ask what they mean and learn them.
"""
from __future__ import annotations

import pickle
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

MODEL_VERSION = 1


@dataclass
class SlangDetector:
    pipeline: object = None
    threshold: float = 0.5
    trained_at: float = 0.0
    metrics: dict = field(default_factory=dict)
    version: int = MODEL_VERSION

    @classmethod
    def train(
        cls,
        slang_words: Iterable[str],
        english_words: Iterable[str],
        max_english: int = 8000,
        seed: int = 13,
    ) -> "SlangDetector":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import make_pipeline

        slang = sorted({w.lower() for w in slang_words if w.isalpha() and len(w) >= 2})
        eng = sorted({w.lower() for w in english_words if w.isalpha() and len(w) >= 2} - set(slang))
        random.Random(seed).shuffle(eng)
        eng = eng[:max_english]
        X = slang + eng
        y = [1] * len(slang) + [0] * len(eng)

        def build():
            return make_pipeline(
                TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True),
                LogisticRegression(class_weight="balanced", max_iter=2000),
            )

        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
        held_out = build().fit(X_tr, y_tr)
        preds = held_out.predict(X_te)
        tp = sum(1 for p, t in zip(preds, y_te) if p == t == 1)
        fp = sum(1 for p, t in zip(preds, y_te) if p == 1 and t == 0)
        fn = sum(1 for p, t in zip(preds, y_te) if p == 0 and t == 1)
        metrics = {
            "slang_words": len(slang),
            "english_words": len(eng),
            "held_out_accuracy": round(float(held_out.score(X_te, y_te)), 3),
            "slang_precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "slang_recall": round(tp / (tp + fn), 3) if tp + fn else 0.0,
        }
        model = cls(build().fit(X, y), 0.5, time.time(), metrics)
        return model

    def probability(self, word: str) -> float:
        return float(self.pipeline.predict_proba([word.lower()])[0][1])

    def is_slang(self, word: str) -> bool:
        return self.probability(word) >= self.threshold

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load(cls, path: Path) -> "SlangDetector | None":
        if not path.exists():
            return None
        with open(path, "rb") as fh:
            model = pickle.load(fh)
        return model if getattr(model, "version", None) == MODEL_VERSION else None
