"""Add an approved slang suggestion to the dictionary in one step.

    python scripts/add_word.py "got no rizz" "has no charm"
    python scripts/add_word.py --issue 12        # read it from a GitHub suggestion (needs gh)

It adds a row to data/lexicon.tsv, refuses words that are already there (use --replace to
change the meaning), and rebuilds site/data.json so the browser version gets it too.
Review the suggestion first: this script trusts what you give it.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brainrot import lexicon  # noqa: E402

LEXICON = ROOT / "data" / "lexicon.tsv"
CATEGORIES = {"abbr", "genz", "genalpha", "brainrot", "millennial", "tone"}


def parse_issue_body(body: str) -> dict[str, str]:
    """Read the answers out of a 'Slang suggestion' issue (GitHub renders form fields as ### headings)."""
    fields = {}
    names = {
        "slang word or phrase": "term",
        "what it means in plain english": "meaning",
        "example message": "example",
        "better translation": "better",
    }
    for heading, text in re.findall(r"^###\s+(.+?)\s*\n(.*?)(?=^###\s|\Z)", body, re.S | re.M):
        key = names.get(heading.strip().lower())
        value = text.strip()
        if key and value and value != "_No response_":
            fields[key] = value
    return fields


def clean(value: str, limit: int) -> str:
    value = " ".join(value.replace("\t", " ").split())
    if not value or len(value) > limit:
        raise SystemExit(f"Value missing or longer than {limit} characters: {value[:40]!r}")
    return value


def add(term: str, meaning: str, category: str = "genz", replace: bool = False, path: Path = LEXICON) -> str:
    term = clean(lexicon.normalize_key(term), 60)
    meaning = clean(meaning, 200)
    if category not in CATEGORIES:
        raise SystemExit(f"category must be one of {sorted(CATEGORIES)}")
    lines = path.read_text(encoding="utf-8").splitlines()
    existing = [i for i, l in enumerate(lines) if l.split("\t")[0] == term and not l.startswith("#")]
    row = f"{term}\tmain\t{meaning}\t{meaning}\t{category}"
    if existing and not replace:
        raise SystemExit(f"'{term}' is already in the dictionary: {lines[existing[0]]!r}. Use --replace to change it.")
    if existing:
        # Replace the first slang meaning, keep a literal one if the word has it.
        idx = next((i for i in existing if lines[i].split("\t")[1] != "literal"), existing[0])
        sense = lines[idx].split("\t")[1]
        lines[idx] = f"{term}\t{sense}\t{meaning}\t{meaning}\t{category}"
        action = "updated"
    else:
        lines.append(row)
        action = "added"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return action


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("term", nargs="?")
    ap.add_argument("meaning", nargs="?")
    ap.add_argument("--issue", type=int, help="GitHub issue number of a slang suggestion")
    ap.add_argument("--repo", default="Dinillll/brainrot-translator")
    ap.add_argument("--category", default="genz")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--no-build", action="store_true", help="skip rebuilding site/data.json")
    args = ap.parse_args(argv)

    term, meaning = args.term, args.meaning
    if args.issue:
        out = subprocess.run(["gh", "api", f"repos/{args.repo}/issues/{args.issue}"],
                             capture_output=True, text=True, check=True).stdout
        fields = parse_issue_body(json.loads(out).get("body") or "")
        term, meaning = fields.get("term"), fields.get("meaning")
        print(f"Issue #{args.issue}: {term!r} = {meaning!r}")
    if not term or not meaning:
        ap.error("give a term and a meaning, or --issue")
    action = add(term, meaning, args.category, args.replace)
    print(f"{action}: {term} = {meaning}")
    if not args.no_build:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py")], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
