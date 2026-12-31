"""Add an approved slang suggestion to the dictionary in one step.

    python scripts/add_word.py "got no rizz" "has no charm"
    python -m brainrot suggestions --approve 12   # or approve a visitor's suggestion

It adds a row to data/lexicon.tsv, refuses words that are already there (use --replace to
change the meaning), and rebuilds site/data.json so the browser version gets it too.
Review the suggestion first: this script trusts what you give it.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brainrot import lexicon  # noqa: E402

LEXICON = ROOT / "data" / "lexicon.tsv"


def add(term: str, meaning: str, category: str = "genz", replace: bool = False, path: Path = LEXICON) -> str:
    return lexicon.append_term(term, meaning, category, replace, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("term", nargs="?")
    ap.add_argument("meaning", nargs="?")
    ap.add_argument("--category", default="genz")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--no-build", action="store_true", help="skip rebuilding site/data.json")
    args = ap.parse_args(argv)

    term, meaning = args.term, args.meaning
    if not term or not meaning:
        ap.error("give a term and a meaning")
    try:
        action = add(term, meaning, args.category, args.replace)
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"{action}: {term} = {meaning}")
    if not args.no_build:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py")], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
