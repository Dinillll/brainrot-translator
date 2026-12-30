"""Build data/common_words.txt, the list of ordinary English words.

The translator uses it to tell slang it hasn't seen apart from normal words, and to fix
stretched spellings like "goooood". It is generated from the `wordfreq` package:

    pip install wordfreq
    python scripts/build_wordlist.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brainrot import lexicon  # noqa: E402

try:
    from wordfreq import top_n_list
except ImportError:  # pragma: no cover
    raise SystemExit("pip install wordfreq first")


def main(n: int = 30000) -> None:
    slang = {s.term for s in lexicon.load_senses() if " " not in s.term and s.sense != "literal"}
    # Words that are both slang and everyday English stay in the list.
    keep_anyway = {s.term for s in lexicon.load_senses() if s.sense == "literal"}
    words = []
    for w in top_n_list("en", n):
        if not re.fullmatch(r"[a-z][a-z']*", w) or re.search(r"([a-z])\1\1", w):
            continue
        if w in slang and w not in keep_anyway and len(w) > 2:
            continue
        words.append(w)
    out = ROOT / "data" / "common_words.txt"
    out.write_text("\n".join(words) + "\n", encoding="utf-8")
    print(f"wrote {len(words)} words to {out}")


if __name__ == "__main__":
    main()
