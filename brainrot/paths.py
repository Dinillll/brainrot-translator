"""Where the bundled data and runtime files live."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = Path(os.environ.get("BRAINROT_MODELS_DIR", ROOT / "models"))
DB_PATH = Path(os.environ.get("BRAINROT_DB", DATA_DIR / "brainrot.db"))

LEXICON_TSV = DATA_DIR / "lexicon.tsv"
COMMON_WORDS_TXT = DATA_DIR / "common_words.txt"
EMOJI_TSV = DATA_DIR / "emoji.tsv"
TEMPLATES_TSV = DATA_DIR / "templates.tsv"
SENSE_EXAMPLES_TSV = DATA_DIR / "sense_examples.tsv"
