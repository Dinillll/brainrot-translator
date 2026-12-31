"""Build the browser demo's data file, site/data.json.

The demo in site/ runs the whole translator in the visitor's browser, so it can be hosted
as a plain static page (GitHub Pages or any web host) with no server. This script exports
everything it needs from the Python side: the dictionary, templates, emoji meanings, word
list, grammar word lists, and the trained meaning model's weights.

    python scripts/build_site.py              # train from the seed data, then export
    python scripts/build_site.py --models models   # export already-trained models
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brainrot import grammar, lexicon, senses, translator  # noqa: E402
from brainrot.db import Database  # noqa: E402
from brainrot.models.sense_model import SenseModel  # noqa: E402
from brainrot.training import slang_vocab  # noqa: E402

OUT = ROOT / "site" / "data.json"


def export_sense_model(model: SenseModel) -> dict:
    vocab = model.vectorizer.vocabulary_
    coef = model.classifier.coef_
    names = sorted(vocab, key=vocab.get)
    weights = {}
    for name in names:
        col = vocab[name]
        weights[name] = [round(float(coef[r][col]), 5) for r in range(coef.shape[0])]
    return {
        "labels": list(model.labels),
        "intercept": [round(float(x), 5) for x in model.classifier.intercept_],
        "weights": weights,
        "slang_vocab": sorted(model.slang_vocab),
        "metrics": model.metrics,
    }


def build(db: Database, model: SenseModel, out: Path = OUT) -> dict:
    entries = {}
    for s in db.senses():
        entries.setdefault(s.term, []).append([s.sense, s.replacement, s.meaning, s.category])
    emoji = lexicon.load_emoji()
    common = lexicon.load_common_words()
    data = {
        "version": 1,
        "entries": entries,
        "emoji": [[e, emoji[e]] for e in sorted(emoji, key=len, reverse=True)],
        "templates": [[t.pattern.pattern, t.replacement, t.note] for t in lexicon.load_templates()],
        "common": sorted(common, key=common.get),
        "examples": db.sense_examples(),
        "stopwords": sorted(senses.STOPWORDS),
        "grammar": {
            "apostrophes": grammar.APOSTROPHES,
            "risky": sorted(grammar._RISKY),
            "lead": grammar.LEAD_PHRASES,
            "tail": grammar.TAIL_PHRASES,
            "vocatives": grammar.VOCATIVES,
            "pronoun_starts": sorted(grammar.PRONOUN_STARTS),
            "question_starts": list(grammar.QUESTION_STARTS),
            "youre_next": sorted(grammar._YOURE_NEXT),
            "be": grammar._BE,
            "be_plain": grammar._BE_PLAIN,
            "third_person": sorted(grammar._THIRD_PERSON),
            "plural": sorted(grammar._PLURAL),
            "short_leads": sorted(grammar._SHORT_LEADS),
            "clause_starts": sorted(grammar._CLAUSE_STARTS),
            "no_comma_before": sorted(grammar._NO_COMMA_BEFORE),
            "ing_nouns": sorted(grammar._ING_NOUNS),
            "voc_words": sorted(grammar._VOC_WORDS),
            "personal": sorted(grammar._PERSONAL),
            "ing_adverbs": sorted(grammar._ING_ADVERBS),
            "ing_not_verbs": sorted(grammar._ING_NOT_VERBS),
        },
        "sense_model": export_sense_model(model),
        "meme": {"words": sorted(translator.MEME_WORDS), "filler": sorted(translator.FILLER),
                 "text": translator.MEME_ONLY},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", type=Path, help="folder with a trained sense_model.pkl")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "site.db")  # fresh copy of the seed data only
        model = SenseModel.load(args.models / "sense_model.pkl") if args.models else None
        if model is None:
            model = SenseModel.train(db.sense_examples(), slang_vocab(db))
        build(db, model, args.out)
        db.close()
    size = args.out.stat().st_size / 1024
    print(f"wrote {args.out} ({size:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
