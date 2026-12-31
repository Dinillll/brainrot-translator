"""SQLite storage for the lexicon, example sentences, translation history and user feedback.

The bundled TSV files seed the database the first time it is opened. Everything the
translator learns afterwards (new words, corrections, labelled examples) is written here,
so the model keeps improving between runs.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import lexicon, paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL,
    sense TEXT NOT NULL DEFAULT 'main',
    replacement TEXT NOT NULL DEFAULT '',
    meaning TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'genz',
    source TEXT NOT NULL DEFAULT 'seed',
    confidence REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (term, sense)
);
CREATE TABLE IF NOT EXISTS sense_examples (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL,
    sense TEXT NOT NULL,
    sentence TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'seed',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (term, sense, sentence)
);
CREATE TABLE IF NOT EXISTS translations (
    id INTEGER PRIMARY KEY,
    input TEXT NOT NULL,
    output TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'text',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY,
    translation_id INTEGER REFERENCES translations(id),
    input TEXT NOT NULL,
    model_output TEXT NOT NULL,
    corrected_output TEXT,
    rating INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL,
    replacement TEXT NOT NULL,
    votes INTEGER NOT NULL DEFAULT 1,
    promoted INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (term, replacement)
);
CREATE TABLE IF NOT EXISTS unknown_terms (
    term TEXT PRIMARY KEY,
    count INTEGER NOT NULL DEFAULT 1,
    example TEXT NOT NULL DEFAULT '',
    last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS suggestions (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL,
    meaning TEXT NOT NULL,
    example TEXT,
    bot_said TEXT,
    better TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def seed_hash() -> str:
    """Fingerprint of the bundled data files, to notice when they change."""
    h = hashlib.sha256()
    for path in (paths.LEXICON_TSV, paths.SENSE_EXAMPLES_TSV):
        h.update(path.read_bytes())
    return h.hexdigest()[:16]


class Database:
    def __init__(self, path: Path | str = paths.DB_PATH, seed: bool = True):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self.tx() as c:
            c.executescript(SCHEMA)
        if seed and self.get_meta("seed_hash") != seed_hash():
            # First run, or the bundled data files changed since this database was made.
            self.seed_from_files()

    # -- plumbing -------------------------------------------------------
    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def close(self) -> None:
        self._conn.close()

    def get_meta(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self.tx() as c:
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    # -- seeding --------------------------------------------------------
    def seed_from_files(self) -> None:
        """Load the bundled data. Rows that people taught or corrected are never overwritten,
        and seed rows that were removed from the files are removed here too."""
        senses = lexicon.load_senses()
        examples = lexicon.load_sense_examples()
        with self.tx() as c:
            c.executemany(
                "INSERT INTO terms (term, sense, replacement, meaning, category, source)"
                " VALUES (?, ?, ?, ?, ?, 'seed')"
                " ON CONFLICT (term, sense) DO UPDATE SET replacement = excluded.replacement,"
                " meaning = excluded.meaning, category = excluded.category"
                " WHERE terms.source = 'seed'",
                [(s.term, s.sense, s.replacement, s.meaning, s.category) for s in senses],
            )
            keep = {(s.term, s.sense) for s in senses}
            stale = [(r["term"], r["sense"]) for r in c.execute("SELECT term, sense FROM terms WHERE source = 'seed'")
                     if (r["term"], r["sense"]) not in keep]
            c.executemany("DELETE FROM terms WHERE term = ? AND sense = ? AND source = 'seed'", stale)
            c.executemany(
                "INSERT OR IGNORE INTO sense_examples (term, sense, sentence, source) VALUES (?, ?, ?, 'seed')",
                examples,
            )
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('seed_hash', ?)", (seed_hash(),))

    # -- terms ----------------------------------------------------------
    def senses(self, min_confidence: float = 0.0) -> list[lexicon.Sense]:
        rows = self._conn.execute(
            "SELECT term, sense, replacement, meaning, category FROM terms"
            " WHERE confidence >= ? ORDER BY id",
            (min_confidence,),
        ).fetchall()
        return [lexicon.Sense(*r) for r in rows]

    def add_term(
        self,
        term: str,
        replacement: str,
        meaning: str = "",
        sense: str = "main",
        category: str = "learned",
        source: str = "user",
        confidence: float = 1.0,
    ) -> None:
        term = lexicon.normalize_key(term)
        with self.tx() as c:
            c.execute(
                "INSERT INTO terms (term, sense, replacement, meaning, category, source, confidence)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (term, sense) DO UPDATE SET replacement = excluded.replacement,"
                " meaning = excluded.meaning, source = excluded.source, confidence = excluded.confidence",
                (term, sense, replacement, meaning or replacement, category, source, confidence),
            )
            c.execute("DELETE FROM unknown_terms WHERE term = ?", (term,))

    def lookup(self, term: str) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM terms WHERE term = ? ORDER BY id", (lexicon.normalize_key(term),)
        ).fetchall()

    def count_terms(self) -> int:
        return self._conn.execute("SELECT COUNT(DISTINCT term) FROM terms").fetchone()[0]

    # -- examples -------------------------------------------------------
    def sense_examples(self) -> list[tuple[str, str, str]]:
        return [tuple(r) for r in self._conn.execute(
            "SELECT term, sense, sentence FROM sense_examples ORDER BY id")]

    def add_sense_example(self, term: str, sense: str, sentence: str, source: str = "user") -> None:
        with self.tx() as c:
            c.execute(
                "INSERT OR IGNORE INTO sense_examples (term, sense, sentence, source) VALUES (?, ?, ?, ?)",
                (lexicon.normalize_key(term), sense, sentence.lower().strip(), source),
            )

    # -- history and feedback -------------------------------------------
    def log_translation(self, text: str, output: str, mode: str = "text") -> int:
        with self.tx() as c:
            cur = c.execute(
                "INSERT INTO translations (input, output, mode) VALUES (?, ?, ?)", (text, output, mode)
            )
            return int(cur.lastrowid)

    def get_translation(self, translation_id: int) -> sqlite3.Row | None:
        return self._conn.execute("SELECT * FROM translations WHERE id = ?", (translation_id,)).fetchone()

    def add_feedback(
        self,
        text: str,
        model_output: str,
        corrected: str | None = None,
        rating: int | None = None,
        translation_id: int | None = None,
    ) -> int:
        with self.tx() as c:
            cur = c.execute(
                "INSERT INTO feedback (translation_id, input, model_output, corrected_output, rating)"
                " VALUES (?, ?, ?, ?, ?)",
                (translation_id, text, model_output, corrected, rating),
            )
            return int(cur.lastrowid)

    def corrections(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM feedback WHERE corrected_output IS NOT NULL ORDER BY id"
        ).fetchall()

    # -- learning candidates --------------------------------------------
    def vote_candidate(self, term: str, replacement: str) -> int:
        term = lexicon.normalize_key(term)
        with self.tx() as c:
            c.execute(
                "INSERT INTO candidates (term, replacement) VALUES (?, ?)"
                " ON CONFLICT (term, replacement) DO UPDATE SET votes = votes + 1,"
                " last_seen = CURRENT_TIMESTAMP",
                (term, replacement),
            )
            return c.execute(
                "SELECT votes FROM candidates WHERE term = ? AND replacement = ?", (term, replacement)
            ).fetchone()[0]

    def candidates(self, promoted: bool | None = None) -> list[sqlite3.Row]:
        q = "SELECT * FROM candidates"
        args: tuple = ()
        if promoted is not None:
            q += " WHERE promoted = ?"
            args = (int(promoted),)
        return self._conn.execute(q + " ORDER BY votes DESC", args).fetchall()

    def mark_promoted(self, term: str, replacement: str) -> None:
        with self.tx() as c:
            c.execute(
                "UPDATE candidates SET promoted = 1 WHERE term = ? AND replacement = ?",
                (lexicon.normalize_key(term), replacement),
            )

    # -- unknown words ---------------------------------------------------
    def note_unknown(self, term: str, example: str) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO unknown_terms (term, example) VALUES (?, ?)"
                " ON CONFLICT (term) DO UPDATE SET count = count + 1, example = excluded.example,"
                " last_seen = CURRENT_TIMESTAMP",
                (lexicon.normalize_key(term), example[:300]),
            )

    def unknown_terms(self, limit: int = 50) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM unknown_terms ORDER BY count DESC, last_seen DESC LIMIT ?", (limit,)
        ).fetchall()

    # -- visitor suggestions --------------------------------------------------
    def add_suggestion(self, term: str, meaning: str, example: str | None = None,
                       bot_said: str | None = None, better: str | None = None) -> int:
        with self.tx() as c:
            cur = c.execute(
                "INSERT INTO suggestions (term, meaning, example, bot_said, better) VALUES (?, ?, ?, ?, ?)",
                (term.strip(), meaning.strip(), example, bot_said, better),
            )
            return int(cur.lastrowid)

    def suggestions(self, status: str = "pending") -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM suggestions WHERE status = ? ORDER BY id", (status,)).fetchall()

    def set_suggestion_status(self, suggestion_id: int, status: str) -> bool:
        with self.tx() as c:
            cur = c.execute("UPDATE suggestions SET status = ? WHERE id = ?", (status, suggestion_id))
            return cur.rowcount == 1

    def stats(self) -> dict[str, int]:
        q = lambda sql: self._conn.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "terms": q("SELECT COUNT(DISTINCT term) FROM terms"),
            "learned_terms": q("SELECT COUNT(*) FROM terms WHERE source != 'seed'"),
            "examples": q("SELECT COUNT(*) FROM sense_examples"),
            "translations": q("SELECT COUNT(*) FROM translations"),
            "corrections": q("SELECT COUNT(*) FROM feedback WHERE corrected_output IS NOT NULL"),
            "unknown_terms": q("SELECT COUNT(*) FROM unknown_terms"),
            "pending_suggestions": q("SELECT COUNT(*) FROM suggestions WHERE status = 'pending'"),
        }
