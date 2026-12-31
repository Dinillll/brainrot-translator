"""Command line: translate, chat, train and inspect what the translator has learned.

    python -m brainrot "no cap that fit is bussin"
    python -m brainrot chat
    python -m brainrot voice note.opus
    python -m brainrot train
    python -m brainrot teach gyatt "wow"
    python -m brainrot unknown
    python -m brainrot stats
    python -m brainrot eval --show
    python -m brainrot suggestions [--approve ID | --reject ID]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import paths

COMMANDS = {"chat", "train", "teach", "voice", "unknown", "stats", "lookup", "serve", "translate", "eval",
            "suggestions"}

CHAT_HELP = """Type a message to translate it. After a translation you can:
  /fix <better sentence>   correct it (I learn from this)
  /good                    say it was right (I learn from this too)
  /teach <word> = <meaning>
  /stats   /unknown   /quit"""


def _service(args):
    from .service import BrainrotService
    return BrainrotService(args.db, Path(args.models), auto_train=args.command not in {"train", "lookup", "stats"})


def _print_translation(result, verbose: bool) -> None:
    print(result.output)
    if verbose:
        for c in result.changes:
            print(f"   {c.original!r}: {c.meaning} ({c.category}, {c.confidence:.0%} sure)")
    if result.unknown:
        print(f"   (new to me: {', '.join(sorted(set(result.unknown)))}; use /teach or 'teach' to explain)")


def cmd_translate(args) -> int:
    svc = _service(args)
    text = " ".join(args.text) if args.text else sys.stdin.read()
    for line in [text] if args.text else text.splitlines():
        if line.strip():
            result, _ = svc.translate(line)
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False))
            else:
                _print_translation(result, args.verbose)
    return 0


def cmd_chat(args) -> int:
    svc = _service(args)
    print(CHAT_HELP + "\n")
    last_text, last_id = None, None
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line in {"/quit", "/exit", "/q"}:
            return 0
        if line == "/stats":
            print(json.dumps(svc.stats(), indent=2))
        elif line == "/unknown":
            for row in svc.unknown(20):
                print(f"  {row['term']} (seen {row['count']}x): {row['example']}")
        elif line.startswith("/teach"):
            term, _, meaning = line[len("/teach"):].partition("=")
            if not term.strip() or not meaning.strip():
                print("  usage: /teach word = meaning")
                continue
            svc.teach(term.strip(), meaning.strip())
            print(f"  learned: {term.strip()} = {meaning.strip()}")
        elif line.startswith("/fix"):
            if not last_text:
                print("  translate something first")
                continue
            res = svc.correct(last_text, line[len("/fix"):].strip(), last_id)
            for t, r in res.learned_terms:
                print(f"  learned: {t} = {r}")
            for t, r, v in res.pending:
                print(f"  noted: {t} = {r} ({v} vote{'s' if v != 1 else ''}, switching at {svc.learner.promote_after})")
            if res.retrained:
                print("  retrained the meaning model")
            if not (res.learned_terms or res.pending or res.new_examples):
                print("  saved your fix")
        elif line == "/good":
            if last_text:
                res = svc.confirm(last_text, last_id)
                print("  thanks" + (", added training examples" if res.new_examples else ""))
        else:
            result, last_id = svc.translate(line)
            last_text = line
            print("bot> ", end="")
            _print_translation(result, args.verbose)


def cmd_voice(args) -> int:
    from .voice import VoiceError
    svc = _service(args)
    try:
        transcript, result, _ = svc.translate_voice(Path(args.file))
    except VoiceError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"heard: {transcript.text}")
    _print_translation(result, args.verbose)
    return 0


def cmd_train(args) -> int:
    svc = _service(args)
    report = svc.train(evaluate=not args.quick)
    print(json.dumps(report, indent=2))
    return 0


def cmd_teach(args) -> int:
    _service(args).teach(args.term, " ".join(args.meaning))
    print(f"learned: {args.term} = {' '.join(args.meaning)}")
    return 0


def cmd_unknown(args) -> int:
    for row in _service(args).unknown(args.limit):
        print(f"{row['count']:>4}  {row['term']:<20} {row['example']}")
    return 0


def cmd_stats(args) -> int:
    print(json.dumps(_service(args).stats(), indent=2))
    return 0


def cmd_lookup(args) -> int:
    rows = _service(args).lookup(" ".join(args.term))
    if not rows:
        print("not in the dictionary yet")
        return 1
    for r in rows:
        print(f"{r['term']} [{r['sense']}] -> {r['replacement'] or '(dropped)'}: {r['meaning']} ({r['source']})")
    return 0


def cmd_eval(args) -> int:
    from .evaluate import evaluate
    report = evaluate(_service(args).translator)
    print(json.dumps(report.summary(), indent=2))
    if args.show:
        for text, expected, got in report.misses:
            print(f"\n  in:       {text}\n  expected: {expected}\n  got:      {got}")
    return 0 if report.summary()["exact"] >= args.min_exact else 1


def cmd_suggestions(args) -> int:
    from . import suggestions as sg
    from .lexicon import append_term
    svc = _service(args)
    supabase = sg.Supabase()
    items = sg.pending(svc.db, supabase)
    target = args.approve or args.reject
    if target is None:
        if not supabase.ready:
            print("(Supabase not set: export SUPABASE_URL and SUPABASE_SERVICE_KEY to include its suggestions)")
        if not items:
            print("No suggestions waiting.")
        for s in items:
            extra = f"  e.g. {s.example!r}" if s.example else ""
            better = f"  better: {s.better!r}" if s.better else ""
            print(f"#{s.id} [{s.source}] {s.term!r} = {s.meaning!r}{extra}{better}")
        return 0
    try:
        item = sg.find(items, target, args.source)
        sg.decide(svc.db, item, approve=bool(args.approve), supabase=supabase,
                  add_to_lexicon=(lambda t, m: append_term(t, m, replace=args.replace)) if args.approve else None)
    except (LookupError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{'approved' if args.approve else 'rejected'}: {item.term!r} = {item.meaning!r}")
    if args.approve:
        print("Added to data/lexicon.tsv. Run: python scripts/build_site.py  (updates the web page), then commit.")
    return 0


def cmd_serve(args) -> int:
    import os

    import uvicorn
    os.environ["BRAINROT_DB"] = str(args.db)
    os.environ["BRAINROT_MODELS_DIR"] = str(args.models)
    uvicorn.run("brainrot.api:app", host=args.host, port=args.port, reload=False)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="brainrot", description="Translate slang into plain sentences.")
    p.add_argument("--db", default=str(paths.DB_PATH), help="SQLite database file")
    p.add_argument("--models", default=str(paths.MODELS_DIR), help="folder for trained models")
    p.add_argument("-v", "--verbose", action="store_true", help="explain each slang word")
    sub = p.add_subparsers(dest="command")

    t = sub.add_parser("translate", help="translate text (or lines from stdin)")
    t.add_argument("text", nargs="*")
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=cmd_translate)

    sub.add_parser("chat", help="interactive chat that learns from your fixes").set_defaults(func=cmd_chat)

    v = sub.add_parser("voice", help="translate a voice message file")
    v.add_argument("file")
    v.set_defaults(func=cmd_voice)

    tr = sub.add_parser("train", help="retrain the models from the database")
    tr.add_argument("--quick", action="store_true", help="skip cross-validation")
    tr.set_defaults(func=cmd_train)

    te = sub.add_parser("teach", help="teach a word")
    te.add_argument("term")
    te.add_argument("meaning", nargs="+")
    te.set_defaults(func=cmd_teach)

    u = sub.add_parser("unknown", help="slang seen but not understood yet")
    u.add_argument("--limit", type=int, default=30)
    u.set_defaults(func=cmd_unknown)

    sub.add_parser("stats", help="what's in the database").set_defaults(func=cmd_stats)

    lk = sub.add_parser("lookup", help="look up a word")
    lk.add_argument("term", nargs="+")
    lk.set_defaults(func=cmd_lookup)

    ev = sub.add_parser("eval", help="score translations against data/eval_set.tsv")
    ev.add_argument("--show", action="store_true", help="list every miss")
    ev.add_argument("--min-exact", type=float, default=0.0, help="exit with an error below this score")
    ev.set_defaults(func=cmd_eval)

    sg = sub.add_parser("suggestions", help="review visitors' suggestions")
    group = sg.add_mutually_exclusive_group()
    group.add_argument("--approve", type=int, metavar="ID")
    group.add_argument("--reject", type=int, metavar="ID")
    sg.add_argument("--source", choices=["supabase", "local"])
    sg.add_argument("--replace", action="store_true", help="when approving, change an existing word's meaning")
    sg.set_defaults(func=cmd_suggestions)

    s = sub.add_parser("serve", help="run the web app")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # `brainrot "some text"` is shorthand for `brainrot translate "some text"`.
    i = 0
    while i < len(argv):
        if argv[i] in ("--db", "--models"):
            i += 2
        elif argv[i].startswith("-"):
            i += 1
        else:
            if argv[i] not in COMMANDS:
                argv.insert(i, "translate")
            break
    args = build_parser().parse_args(argv)
    if not getattr(args, "func", None):
        build_parser().print_help()
        return 0
    return args.func(args)
