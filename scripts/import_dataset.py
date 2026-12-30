"""Import a slang dataset (CSV or TSV) into the translator's database.

The file needs a column for the slang word and one for its plain meaning. Column names
are matched loosely, so most public "Gen Z slang" CSVs work as they are:

    python scripts/import_dataset.py slang.csv
    python scripts/import_dataset.py slang.csv --term-col Slang --meaning-col Description

Imported rows get the source 'imported' and a lower confidence than hand-checked entries,
and never overwrite an existing word.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from brainrot.db import Database  # noqa: E402
from brainrot import paths  # noqa: E402

TERM_NAMES = ("term", "slang", "word", "phrase", "abbreviation", "abbr")
MEANING_NAMES = ("replacement", "meaning", "definition", "description", "translation", "plain")


def pick(header: list[str], wanted: tuple[str, ...], override: str | None) -> str:
    if override:
        return override
    lowered = {h.lower().strip(): h for h in header}
    for name in wanted:
        if name in lowered:
            return lowered[name]
    raise SystemExit(f"Could not find a column like {wanted} in {header}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--db", default=str(paths.DB_PATH))
    ap.add_argument("--term-col")
    ap.add_argument("--meaning-col")
    ap.add_argument("--category", default="imported")
    ap.add_argument("--confidence", type=float, default=0.6)
    args = ap.parse_args(argv)

    delimiter = "\t" if args.file.suffix.lower() in {".tsv", ".tab"} else ","
    db = Database(args.db)
    added = skipped = 0
    with open(args.file, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        term_col = pick(reader.fieldnames or [], TERM_NAMES, args.term_col)
        meaning_col = pick(reader.fieldnames or [], MEANING_NAMES, args.meaning_col)
        for row in reader:
            term = (row.get(term_col) or "").strip()
            meaning = (row.get(meaning_col) or "").strip()
            if not term or not meaning or len(term) > 60:
                skipped += 1
                continue
            if db.lookup(term):
                skipped += 1
                continue
            # Long dictionary-style definitions make poor inline replacements; keep the
            # first clause as the replacement and the full text as the meaning.
            replacement = meaning.split(";")[0].split(". ")[0].strip().rstrip(".")
            db.add_term(term, replacement, meaning=meaning, category=args.category,
                        source="imported", confidence=args.confidence)
            added += 1
    print(f"Imported {added} new terms, skipped {skipped}. Database now has {db.count_terms()} terms.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
