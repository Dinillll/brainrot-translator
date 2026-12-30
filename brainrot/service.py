"""One object that ties the database, models, translator and learner together.

The command line and the web API both use this, so they behave the same way.
"""
from __future__ import annotations

import threading
from pathlib import Path

from . import paths
from .db import Database
from .learner import Learner
from .training import load_models, train_all
from .translator import Translation, Translator
from .voice import FasterWhisperTranscriber, Transcriber, Transcript, default_transcriber, transcribe_file


class BrainrotService:
    def __init__(self, db_path: Path | str = paths.DB_PATH, models_dir: Path = paths.MODELS_DIR,
                 promote_after: int = 2, auto_train: bool = False):
        self.db = Database(db_path)
        self.models_dir = Path(models_dir)
        sense, detector = load_models(self.models_dir)
        self.translator = Translator(self.db, resolver=sense, detector=detector)
        self.learner = Learner(self.db, self.translator, self.models_dir, promote_after=promote_after)
        self.trained = sense is not None
        self._lock = threading.RLock()
        self.transcriber: Transcriber | None = None  # set lazily; tests can inject one
        if auto_train and not self.trained:
            # First run: train quickly from the seed data so the models are ready to use.
            self.train(evaluate=False)

    def translate(self, text: str, mode: str = "text", log: bool = True) -> tuple[Translation, int | None]:
        with self._lock:
            result = self.translator.translate(text)
            tid = self.db.log_translation(text, result.output, mode) if log else None
            for word in result.unknown:
                self.db.note_unknown(word, text)
            return result, tid

    def translate_voice(self, audio: Path, transcriber: Transcriber | None = None
                        ) -> tuple[Transcript, Translation, int | None]:
        """Transcribe a voice message and translate what was said."""
        if transcriber is None and self.transcriber is None:
            # Load Whisper once and keep it; loading takes several seconds.
            self.transcriber = default_transcriber()
        transcript = transcribe_file(Path(audio), transcriber or self.transcriber)
        result, tid = self.translate(transcript.text, mode="voice")
        return transcript, result, tid

    def correct(self, text: str, corrected: str, translation_id: int | None = None):
        with self._lock:
            row = self.db.get_translation(translation_id) if translation_id else None
            return self.learner.correct(text, corrected, row["output"] if row else None, translation_id)

    def confirm(self, text: str, translation_id: int | None = None):
        with self._lock:
            return self.learner.confirm(text, translation_id)

    def teach(self, term: str, replacement: str, meaning: str = ""):
        with self._lock:
            return self.learner.teach(term, replacement, meaning)

    def train(self, evaluate: bool = True) -> dict:
        with self._lock:
            report = train_all(self.db, self.models_dir, evaluate=evaluate)
            sense, detector = load_models(self.models_dir)
            self.translator.set_resolver(sense)
            self.translator.detector = detector
            self.trained = True
            return report

    def stats(self) -> dict:
        s = self.db.stats()
        s["model_trained"] = self.trained
        s["last_trained"] = self.db.get_meta("last_trained")
        s["voice_ready"] = self.transcriber is not None or FasterWhisperTranscriber.available()
        return s

    def unknown(self, limit: int = 50) -> list[dict]:
        return [dict(r) for r in self.db.unknown_terms(limit)]

    def lookup(self, term: str) -> list[dict]:
        return [dict(r) for r in self.db.lookup(term)]
