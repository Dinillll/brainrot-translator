"""Turning a string of translated words into tidy sentences.

Handles apostrophes people leave out, "i" -> "I", a/an, repeated words, commas around
sentence adverbs like "honestly" and "seriously", sentence breaks in run-on texts,
capital letters and end punctuation.
"""
from __future__ import annotations

import re

APOSTROPHES = {
    "im": "I'm", "i": "I", "ive": "I've", "ill": "I'll", "id": "I'd",
    "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "cant": "can't", "wont": "won't",
    "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't", "werent": "weren't",
    "havent": "haven't", "hasnt": "hasn't", "hadnt": "hadn't", "couldnt": "couldn't",
    "shouldnt": "shouldn't", "wouldnt": "wouldn't", "aint": "isn't",
    "thats": "that's", "whats": "what's", "wheres": "where's", "hows": "how's", "whos": "who's",
    "theres": "there's", "heres": "here's", "hes": "he's", "shes": "she's",
    "theyre": "they're", "youre": "you're", "youve": "you've", "youll": "you'll", "youd": "you'd",
    "theyve": "they've", "theyll": "they'll", "weve": "we've", "lets": "let's",
    "i'm": "I'm", "i've": "I've", "i'll": "I'll", "i'd": "I'd",
}
# Ambiguous without apostrophes ("ill", "id", "lets", "shes" can be real words), so only
# fix them when the next word makes the contraction clear.
_RISKY = {"ill", "id", "lets"}

LEAD_PHRASES = [
    "to be honest", "in my opinion", "in my honest opinion", "by the way", "oh my god",
    "honestly", "seriously", "okay", "alright", "yes", "no", "wow", "dude", "come on",
    "I guess", "I swear", "for your information", "just kidding", "to be fair", "ouch", "oops",
    "everyone", "come on", "anyway", "well", "my bad", "good morning", "good night", "happy birthday",
]
TAIL_PHRASES = ["seriously", "I swear", "honestly", "though", "I guess", "by the way", "to be honest"]
VOCATIVES = ["dude", "best friend", "everyone", "friends", "buddy", "sweetheart", "man"]
PRONOUN_STARTS = {"i", "i'm", "you", "you're", "he", "he's", "she", "she's", "they", "they're",
                  "we", "we're", "it", "it's", "this", "that", "that's", "my", "your", "his", "her"}
QUESTION_STARTS = (
    "what", "why", "how", "where", "who", "when", "which", "are you", "is it", "is this",
    "is that", "do you", "did you", "does", "can you", "could you", "would you", "will you",
    "should", "have you", "were you", "was it", "am i",
)
_AN_EXCEPTIONS = re.compile(r"^(uni|use|usu|one|once|eu|ur)", re.IGNORECASE)
_AN_SILENT_H = re.compile(r"^(hour|honest|honor|heir)", re.IGNORECASE)


def fix_apostrophes(words: list[str]) -> list[str]:
    out = []
    for i, w in enumerate(words):
        low = w.lower()
        nxt = words[i + 1].lower() if i + 1 < len(words) else ""
        if low in APOSTROPHES and (low not in _RISKY or nxt in {"be", "go", "do", "get", "have", "need", "love", "like", "rather", "say", "tell", "see"}):
            out.append(APOSTROPHES[low])
        else:
            out.append(w)
    return out


_YOURE_NEXT = {
    "so", "not", "too", "very", "welcome", "right", "wrong", "late", "early", "free", "busy", "sure",
    "gonna", "going", "being", "always", "never", "really", "literally", "actually", "kind", "such",
    "crazy", "funny", "cute", "mean", "rude", "joking", "kidding", "lying", "done", "here", "there",
}


def fix_your(words: list[str]) -> list[str]:
    """"your so funny" -> "you're so funny" (texting rarely tells the two apart)."""
    out = list(words)
    for i in range(len(out) - 1):
        if out[i].lower() == "your" and out[i + 1].lower().strip(",.!?") in _YOURE_NEXT:
            out[i] = "You're" if out[i][0].isupper() else "you're"
    return out


def fix_articles(words: list[str]) -> list[str]:
    out = list(words)
    for i in range(len(out) - 1):
        nxt = out[i + 1]
        if out[i].lower() not in {"a", "an"} or not nxt[:1].isalpha():
            continue
        vowel = (nxt[0].lower() in "aeiou" and not _AN_EXCEPTIONS.match(nxt)) or bool(_AN_SILENT_H.match(nxt))
        want = "an" if vowel else "a"
        out[i] = want.capitalize() if out[i][0].isupper() else want
    return out


def drop_repeats(words: list[str]) -> list[str]:
    out: list[str] = []
    for w in words:
        bare = w.strip(",.!?").lower()
        if out and bare == out[-1].strip(",.!?").lower() and bare.isalpha() and bare not in {"very", "so", "ha"}:
            if w[-1:] in ",.!?" and out[-1][-1:] not in ",.!?":
                out[-1] += w[-1]  # keep the punctuation of the dropped copy
            continue
        out.append(w)
    return out


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def break_run_ons(sentence: str) -> list[str]:
    """Split "... seriously she did ..." into two sentences after a tail adverb."""
    tails = "|".join(re.escape(t) for t in sorted(TAIL_PHRASES, key=len, reverse=True))
    pron = "|".join(re.escape(p) for p in sorted(PRONOUN_STARTS, key=len, reverse=True))
    pattern = re.compile(rf"\b({tails})\s+(?=(?:{pron})\b)", re.IGNORECASE)
    pieces, last = [], 0
    for m in pattern.finditer(sentence):
        before = sentence[last:m.end(1)].strip()
        if len(before.split()) > len(m.group(1).split()):  # don't split a bare "seriously"
            pieces.append(before)
            last = m.end()
    pieces.append(sentence[last:].strip())
    return [p for p in pieces if p]


def add_commas(sentence: str) -> str:
    s = sentence
    for lead in sorted(LEAD_PHRASES, key=len, reverse=True):
        m = re.match(rf"({re.escape(lead)})\s+(?![,.!?])(\S)", s, re.IGNORECASE)
        if m:
            s = s[: m.end(1)] + "," + s[m.end(1):]
            break
    for tail in sorted(TAIL_PHRASES + VOCATIVES, key=len, reverse=True):
        m = re.search(rf"(?<![,])\s+({re.escape(tail)})\s*([.!?]*)$", s, re.IGNORECASE)
        if m and len(s[: m.start()].split()) >= 2:
            s = s[: m.start()] + ", " + m.group(1) + m.group(2)
            break
    return s


def is_question(sentence: str) -> bool:
    low = sentence.lower()
    if low.startswith(QUESTION_STARTS):
        return True
    # "Dude, what are you doing" / "Everyone, is this real"
    head, _, rest = low.partition(", ")
    return bool(rest) and head in {p.lower() for p in LEAD_PHRASES + VOCATIVES} and rest.startswith(QUESTION_STARTS)


def finish(sentence: str) -> str:
    s = sentence.strip(" ,")
    if not s:
        return s
    s = s[0].upper() + s[1:]
    if s[-1] not in ".!?)":
        s += "?" if is_question(s) else "."
    return s


def tidy_spacing(text: str) -> str:
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    text = re.sub(r"([,;:])(?=\S)", r"\1 ", text)
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def polish(words: list[str]) -> str:
    """Join translated words and return clean, punctuated sentences."""
    words = " ".join(w for w in words if w).split()
    words = fix_apostrophes(drop_repeats(words))
    words = fix_articles(fix_your(words))
    text = tidy_spacing(" ".join(words))
    sentences: list[str] = []
    for chunk in split_sentences(text):
        for piece in break_run_ons(chunk):
            sentences.append(finish(add_commas(piece)))
    return " ".join(s for s in sentences if s)
