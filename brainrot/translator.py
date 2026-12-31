"""The translator: slang text in, plain sentences out."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Sequence

from . import grammar, lexicon, normalize
from .db import Database
from .lexicon import Entry, Sense
from .senses import KeywordResolver, SenseResolver, words

MAX_PHRASE = 6
# Meme words that carry no real meaning on their own. A message made only of these
# ("skibidi toilet rizz ohio") gets an honest answer instead of word salad.
MEME_WORDS = {
    "skibidi", "skibidi toilet", "ohio", "only in ohio", "sigma", "sigma male", "gyatt", "gyat", "fanum tax",
    "rizz", "rizzler", "mewing", "mogging", "aura", "amogus", "sussy baka", "tralalero tralala",
    "tung tung tung sahur", "bombardiro crocodilo", "ballerina cappuccina", "grimace shake", "six seven",
    "low taper fade", "huzz", "gng", "goofy ahh", "aura farming", "mewing streak", "big back", "skibidi rizz",
}
MEME_ONLY = "That's just a string of meme words that doesn't actually mean anything."
# Words that can sit between meme words without adding meaning ("that's so skibidi ohio").
FILLER = {"that's", "thats", "so", "really", "very", "is", "are", "just", "like", "the", "a", "an",
          "this", "that", "it", "it's", "its", "and", "bro", "lol", "fr", "ngl"}
# A word is any run of characters that aren't spaces or punctuation, so Sinhala, Tamil and
# other scripts stay whole ("ශ්‍රී ලංකා"), with ' and / allowed inside ("y'all", "w/o").
_W = r"[^\s!-/:-@\[-`{-~\u2010-\u206f\u3000-\u303f]"
_TOKEN = re.compile(rf"\u27e6\d+\u27e7|{_W}+(?:['/]{_W}+)*/?|\S")
_PLACEHOLDER = re.compile(r"\u27e6(\d+)\u27e7")
_GROUP = re.compile(r"\\(\d)")


@dataclass
class Change:
    original: str
    replacement: str
    meaning: str
    sense: str
    category: str
    confidence: float = 1.0


@dataclass
class Translation:
    input: str
    output: str
    changes: list[Change] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    emoji: list[str] = field(default_factory=list)
    templates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class Translator:
    def __init__(
        self,
        db: Database | None = None,
        resolver: SenseResolver | None = None,
        detector=None,
    ):
        self.db = db
        self.detector = detector
        self._resolver = resolver
        self.reload()

    # -- loading ---------------------------------------------------------
    def reload(self) -> None:
        """Re-read terms and examples, e.g. after the learner added new words."""
        senses = self.db.senses() if self.db else lexicon.load_senses()
        examples = self.db.sense_examples() if self.db else lexicon.load_sense_examples()
        self.entries: dict[str, Entry] = lexicon.group(senses)
        self.emoji = lexicon.load_emoji()
        self.templates = lexicon.load_templates()
        self.common = lexicon.load_common_words()
        self.resolver: SenseResolver = self._resolver or KeywordResolver(examples)

    def set_resolver(self, resolver: SenseResolver) -> None:
        self._resolver = resolver
        self.resolver = resolver

    # -- templates ---------------------------------------------------------
    def _apply_templates(self, text: str, protected: list[str], fired: list[str],
                         changes: list[Change] | None = None) -> str:
        """Run sentence-level rewrites. Their fixed wording is protected from re-translation."""

        def protect(s: str) -> str:
            protected.append(s)
            return f" \u27e6{len(protected) - 1}\u27e7 "

        for t in self.templates:
            def expand(m: re.Match, t=t) -> str:
                out, last = [], 0
                for g in _GROUP.finditer(t.replacement):
                    literal = t.replacement[last:g.start()]
                    if literal.strip():
                        out.append(protect(literal.strip()))
                    out.append(f" {m.group(int(g.group(1))) or ''} ")
                    last = g.end()
                tail = t.replacement[last:]
                if tail.strip():
                    out.append(protect(tail.strip()))
                if changes is not None:
                    self._note_template(m.group(0), t.replacement, m, changes)
                return "".join(out)

            new = t.pattern.sub(expand, text)
            if new != text:
                fired.append(t.note or t.pattern.pattern)
                text = new
        return text

    def _note_template(self, matched: str, replacement: str, m: re.Match, changes: list[Change]) -> None:
        """Explain a sentence-level rewrite, so "no cap" shows up in the list of meanings."""
        original = " ".join(matched.split())
        said = " ".join(_GROUP.sub(lambda g: m.group(int(g.group(1))) or "", replacement).split())
        entry = self._lookup(original.lower())
        meaning = entry.default.meaning if entry else said
        changes.append(Change(original, said, meaning, "template", "template", 1.0))

    # -- word lookup -------------------------------------------------------
    def _lookup(self, key: str) -> Entry | None:
        for variant in normalize.squash_variants(key):
            if variant in self.entries:
                return self.entries[variant]
        return None

    def _known_word(self, word: str) -> str | None:
        """The everyday spelling of a word, e.g. "goooood" -> "good", or None."""
        found = [v for v in normalize.squash_variants(word.lower()) if v in self.common]
        if not found:
            return None
        return min(found, key=lambda v: self.common[v])

    def _is_unknown_slang(self, token: str, at_start: bool) -> bool:
        if not token.isalpha() or len(token) < 3:
            return False
        if token[0].isupper() and not at_start:
            return False  # probably a name
        if self._known_word(token):
            return False
        if self.detector is not None:
            return bool(self.detector.is_slang(token.lower()))
        return bool(self.common)  # without a word list we can't tell

    def _choose(self, entry: Entry, context: Sequence[str]) -> tuple[Sense, float]:
        if not entry.ambiguous:
            return entry.senses[0], 1.0
        return self.resolver.resolve(entry, context)

    # -- word-level gloss, used by the learner -----------------------------------
    def gloss(self, text: str) -> list[tuple[str, str | None]]:
        """Translate word by word (no templates, no grammar), tagging each output word
        with the slang term it came from. Lets corrections be lined up against what the
        translator would have said, so only the words someone actually changed count."""
        cleaned = normalize.clean(text, self.emoji).text
        toks = words(cleaned)
        out: list[tuple[str, str | None]] = []
        i = 0
        while i < len(toks):
            for n in range(min(MAX_PHRASE, len(toks) - i), 0, -1):
                entry = self._lookup(" ".join(toks[i:i + n]))
                if entry:
                    sense, _ = self._choose(entry, toks)
                    rep = entry.term if sense.is_literal else sense.replacement
                    for w in words(rep) or [""]:
                        out.append((w, entry.term))
                    i += n
                    break
            else:
                out.append((self._known_word(toks[i]) or toks[i], None))
                i += 1
        return [(w, o) for w, o in out if w or o]

    # -- main entry point ----------------------------------------------------
    def translate(self, text: str) -> Translation:
        cleaned = normalize.clean(text, self.emoji)
        body = cleaned.text
        if body.isupper():
            body = body.lower()

        protected: list[str] = []
        fired: list[str] = []
        changes: list[Change] = []
        body = self._apply_templates(body, protected, fired, changes)
        context = words(_PLACEHOLDER.sub(" ", body))

        tokens = _TOKEN.findall(body)
        out: list[str] = []
        unknown: list[str] = []
        trailing: list[str] = []
        plain_words = 0
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            ph = _PLACEHOLDER.fullmatch(tok)
            if ph:
                out.append(protected[int(ph.group(1))])
                i += 1
                continue
            if not tok[0].isalnum():
                out.append(tok)
                i += 1
                continue

            match = None
            for n in range(min(MAX_PHRASE, len(tokens) - i), 0, -1):
                span = tokens[i:i + n]
                if any(not t[0].isalnum() for t in span):
                    continue
                entry = self._lookup(" ".join(t.lower() for t in span))
                if entry:
                    match = (n, entry, " ".join(span))
                    break

            if match:
                n, entry, original = match
                sense, conf = self._choose(entry, context)
                replacement = original if sense.is_literal else sense.replacement
                if sense.is_literal and sense.replacement.lower() == original.lower():
                    replacement = sense.replacement  # keeps capitals for names like "Ohio"
                if not sense.is_literal:
                    changes.append(Change(original, replacement, sense.meaning, sense.sense, sense.category, round(conf, 3)))
                if sense.category == "tone":
                    if replacement:
                        trailing.append(replacement)  # "smh" reads better as its own sentence
                elif replacement:
                    out.append(replacement)
                i += n
                continue

            if tok.lower() not in FILLER:
                plain_words += 1
            fixed = self._known_word(tok)
            if fixed and fixed != tok.lower():
                out.append(fixed)
            else:
                if self._is_unknown_slang(tok, at_start=not out):
                    unknown.append(tok.lower())
                out.append(tok)
            i += 1

        output = grammar.polish(out)
        if (len(changes) >= 2 and plain_words == 0 and not fired
                and all(c.original.lower() in MEME_WORDS for c in changes)):
            output = MEME_ONLY
        tone = list(dict.fromkeys(trailing))
        if tone:
            output = (output + " " + " ".join(tone)).strip()
        if cleaned.runs:
            # Emoji are kept exactly as typed, at the end, rather than turned into words.
            output = (output + " " + " ".join(cleaned.runs)).strip()
        if not output:
            output = text.strip()
        return Translation(text, output, changes, unknown, cleaned.emoji, fired)
