"""Training both models from the database and loading them back."""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import lexicon, paths
from .db import Database
from .models.detector import SlangDetector
from .models.sense_model import SenseModel

SENSE_FILE = "sense_model.pkl"
DETECTOR_FILE = "slang_detector.pkl"
REPORT_FILE = "training_report.json"


def slang_vocab(db: Database) -> frozenset[str]:
    return frozenset(s.term for s in db.senses() if not s.is_literal and " " not in s.term)


def train_all(db: Database, models_dir: Path = paths.MODELS_DIR, evaluate: bool = True) -> dict:
    """Retrain the meaning picker and the slang spotter, save them, and return a report."""
    started = time.time()
    examples = db.sense_examples()
    vocab = slang_vocab(db)
    report: dict = {"trained_at": time.strftime("%Y-%m-%d %H:%M:%S"), "database": db.stats()}

    sense = SenseModel.train(examples, vocab)
    if evaluate:
        sense.metrics.update(SenseModel.cross_validate(examples, vocab))
    sense.save(models_dir / SENSE_FILE)
    report["sense_model"] = sense.metrics

    detector = SlangDetector.train(vocab, lexicon.load_common_words())
    detector.save(models_dir / DETECTOR_FILE)
    report["slang_detector"] = detector.metrics

    report["seconds"] = round(time.time() - started, 2)
    (models_dir / REPORT_FILE).write_text(json.dumps(report, indent=2), encoding="utf-8")
    db.set_meta("last_trained", report["trained_at"])
    return report


def retrain_senses(db: Database, models_dir: Path = paths.MODELS_DIR) -> SenseModel:
    """Quick retrain of just the meaning picker, used after each correction."""
    model = SenseModel.train(db.sense_examples(), slang_vocab(db))
    model.save(models_dir / SENSE_FILE)
    return model


def load_models(models_dir: Path = paths.MODELS_DIR) -> tuple[SenseModel | None, SlangDetector | None]:
    return SenseModel.load(models_dir / SENSE_FILE), SlangDetector.load(models_dir / DETECTOR_FILE)
