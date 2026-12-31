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
    "i'm": "I'm", "i've": "I've", "i'll": "I'll", "i'd": "I'd", "ain't": "isn't",
}
# Ambiguous without apostrophes ("ill", "id", "lets", "shes" can be real words), so only
# fix them when the next word makes the contraction clear.
_RISKY = {"ill", "id", "lets"}

LEAD_PHRASES = [
    "to be honest", "in my opinion", "in my honest opinion", "by the way", "oh my god",
    "honestly", "seriously", "okay", "alright", "yes", "no", "wow", "dude", "come on",
    "I guess", "I swear", "for your information", "just kidding", "to be fair", "ouch", "oops",
    "everyone", "come on", "anyway", "well", "my bad", "good morning", "good night", "happy birthday",
    "hey", "hi", "hello", "yo", "um", "be quiet", "I know, right", "if I remember correctly",
    "for what it's worth", "as far as I can tell", "friends", "man", "buddy",
]
TAIL_PHRASES = ["seriously", "I swear", "honestly", "though", "I guess", "by the way", "to be honest"]
VOCATIVES = ["dude", "best friend", "everyone", "friends", "buddy", "sweetheart", "man"]
_VOC_WORDS = {"dude", "friends", "everyone", "buddy", "sweetheart", "man", "friend"}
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


_ING_NOUNS = {"wedding", "building", "morning", "evening", "feeling", "thing", "ring", "king", "clothing",
              "meeting", "painting", "drawing", "setting", "ending", "training", "booking", "outing"}


def fix_your(words: list[str]) -> list[str]:
    """"your so funny" -> "you're so funny" (texting rarely tells the two apart)."""
    out = list(words)
    for i in range(len(out) - 1):
        nxt = out[i + 1].lower().strip(",.!?")
        if out[i].lower() == "your" and (nxt in _YOURE_NEXT or (nxt.endswith("ing") and len(nxt) > 4 and nxt not in _ING_NOUNS)):
            out[i] = "You're" if out[i][0].isupper() else "you're"
    return out


_BE = {"i": "I'm", "you": "you're", "we": "we're", "they": "they're",
       "he": "he's", "she": "she's", "it": "it's", "that": "that's", "this": "this is"}
_BE_PLAIN = {"i": "am", "you": "are", "we": "are", "they": "are", "he": "is", "she": "is", "it": "is"}
_THIRD_PERSON = {"he", "she", "it", "this", "that"}
_PLURAL = {"we", "they", "you"}


_PERSONAL = {"i", "you", "we", "they", "he", "she"}
_ING_ADVERBS = {"really", "just", "literally", "actually", "still", "lowkey", "always", "never"}
_ING_NOT_VERBS = {"thing", "something", "nothing", "anything", "everything", "king", "ring", "sing", "spring", "string", "wing", "morning", "evening"}


def _is_ing(word: str) -> bool:
    return word.endswith("ing") and len(word) > 4 and word not in _ING_NOT_VERBS


def starts_clause_prev(out: list[str]) -> bool:
    """True when the word just added (out[-1]) starts a clause."""
    if len(out) < 2:
        return True
    before = out[-2]
    return before[-1:] in ",.!?" or before.lower() in {"and", "but", "because", "so", "if", "when"} | _VOC_WORDS


def fix_missing_be(words: list[str]) -> list[str]:
    """Texts often drop "is/are": "you so funny" -> "you're so funny", "he not coming" -> "he's not coming"."""
    out: list[str] = []
    for i, w in enumerate(words):
        low = w.lower()
        nxt = words[i + 1].lower() if i + 1 < len(words) else ""
        prev = out[-1].lower().strip(",") if out else ""
        starts_clause = (not out or out[-1][-1:] in ",.!?"
                         or prev in {"and", "but", "cuz", "because", "so", "if", "when", "why", "how"}
                         or prev in _VOC_WORDS)
        nxt2 = words[i + 2].lower() if i + 2 < len(words) else ""
        ing_next = (_is_ing(nxt) or (nxt in _ING_ADVERBS and _is_ing(nxt2))) and low in _PERSONAL
        if low in _BE and (nxt in {"so", "too", "not"} or ing_next) and starts_clause:
            # "why you so" needs the verb in front: handled by the templates, so leave questions alone.
            if prev in {"why", "how", "where"}:
                out.append(w)
                continue
            rep = _BE[low]
            out.append(rep[0].upper() + rep[1:] if w[0].isupper() else rep)
            continue
        prev2 = out[-2].lower() if len(out) > 1 else ""
        if low == "be" and (prev in _BE_PLAIN or (prev == "all" and prev2 == "you")) and nxt not in {"", "able", "like"}:
            # Habitual "be": "he be tweaking" -> "he is always tweaking"
            out.extend([_BE_PLAIN.get(prev, "are"), "always"])
            continue
        if low == "been" and prev in {"i", "you", "we", "they"} and starts_clause_prev(out):
            # "u been aura farming" -> "you've been ..."
            out[-1] = out[-1] + "'ve"
            out.append(w)
            continue
        out.append(w)
    return out


def fix_agreement(words: list[str]) -> list[str]:
    """"she don't" -> "she doesn't", "we was" -> "we were"."""
    out = list(words)
    for i in range(1, len(out)):
        prev, low = out[i - 1].lower(), out[i].lower()
        if low == "don't" and prev in _THIRD_PERSON:
            out[i] = "doesn't"
        elif low == "was" and prev in _PLURAL:
            out[i] = "were"
        elif low == "is" and prev in {"they", "we", "you"}:
            out[i] = "are"
        elif low == "isn't" and prev in {"they", "we", "you"}:
            out[i] = "aren't"
    return out


def fix_someone(text: str) -> str:
    """"a someone who" (from a slang word replaced inside "a ___") -> "someone who"."""
    return re.sub(r"\b(?:a|an|the) (someone|something)\b", r"\1", text, flags=re.IGNORECASE)


def squash_punctuation(text: str) -> str:
    text = re.sub(r"([!?])\1+", r"\1", text)
    text = re.sub(r"\.{4,}", "...", text)
    return re.sub(r"(?<!\.)\.\.(?!\.)", ".", text)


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


_SHORT_LEADS = {"no", "yes", "well", "okay", "alright", "anyway", "friends", "man", "buddy"}
_CLAUSE_STARTS = PRONOUN_STARTS | {"not", "thanks", "thank", "sorry", "please", "let's", "what", "why", "how",
                                   "dude", "the", "there", "so", "honestly", "seriously", "because"}


# "dinner for everyone", "even though", "talk to man": the tail word is part of the sentence.
_NO_COMMA_BEFORE = {
    "for", "to", "with", "at", "from", "of", "by", "about", "like", "than", "and", "or", "the", "all",
    "my", "your", "his", "her", "our", "their", "this", "that", "every", "some", "any", "no", "even",
    "as", "is", "are", "was", "were", "be", "tell", "thank", "love", "miss", "see", "call", "ask", "meet",
    "told", "called", "asked", "met", "saw", "a", "an",
}


_VOC_FIRST = {v.split()[0].lower() for v in VOCATIVES}


def _comma_after_vocative(s: str, start: int) -> str:
    """"Hey, best friend how are you" -> "Hey, best friend, how are you"."""
    rest = s[start:]
    for voc in sorted(VOCATIVES, key=len, reverse=True):
        m = re.match(rf"(\s*{re.escape(voc)})\s+(?![,.!?])(?=\S)", rest, re.IGNORECASE)
        if m:
            return s[: start + m.end(1)] + "," + s[start + m.end(1):]
    return s


def add_commas(sentence: str) -> str:
    s = sentence
    for lead in sorted(LEAD_PHRASES, key=len, reverse=True):
        m = re.match(rf"({re.escape(lead)})\s+(?![,.!?])(\S+)", s, re.IGNORECASE)
        if m and lead.lower() in {"hi", "hey", "hello"} and m.group(2).lower().strip(",.!?") == "there":
            break  # "hello there" stays together
        if m and lead.lower() in _SHORT_LEADS and m.group(2).lower().strip(",.!?") not in _CLAUSE_STARTS | _VOC_FIRST:
            break  # "no way", "well done", "okay then" are not interjections
        if m:
            s = s[: m.end(1)] + "," + s[m.end(1):]
            s = _comma_after_vocative(s, m.end(1) + 1)
            break
    for tail in sorted(TAIL_PHRASES + VOCATIVES, key=len, reverse=True):
        m = re.search(rf"(?<![,])\s+({re.escape(tail)})\s*([.!?]*)$", s, re.IGNORECASE)
        before = s[: m.start()].split() if m else []
        last_word = before[-1].lower() if before else ""
        if (m and len(before) >= 2 and last_word not in _NO_COMMA_BEFORE
                and not (tail in VOCATIVES and re.search(r"(ing|ed)$", last_word))):
            s = s[: m.start()] + ", " + m.group(1) + m.group(2)
            break
    return s


_INNER_QUESTION = re.compile(r"^(?:\w+,? )?(?:because|but|and|so|like) (?:why|how|what|who) (?:is|are|do|does|did|was|were|would|can)\b")


def is_question(sentence: str) -> bool:
    low = sentence.lower()
    if low.startswith(QUESTION_STARTS) or _INNER_QUESTION.match(low):
        return True
    # "Dude, what are you doing" / "Everyone, is this real"
    leads = {p.lower() for p in LEAD_PHRASES + VOCATIVES}
    parts = low.split(", ")
    while len(parts) > 1 and parts[0] in leads:
        parts = parts[1:]
        if ", ".join(parts).startswith(QUESTION_STARTS):
            return True
    return False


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
    text = re.sub(r"(\w)\s+('(?:s|re|ve|ll|d|m))\b", r"\1\2", text)
    text = re.sub(r"(\d)\s+%", r"\1%", text)
    text = re.sub(r"([,;:])(?=\S)", r"\1 ", text)
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def polish(words: list[str]) -> str:
    """Join translated words and return clean, punctuated sentences."""
    words = " ".join(w for w in words if w).split()
    words = fix_apostrophes(drop_repeats(words))
    words = fix_agreement(fix_missing_be(fix_articles(fix_your(words))))
    text = fix_someone(squash_punctuation(tidy_spacing(" ".join(words))))
    sentences: list[str] = []
    for chunk in split_sentences(text):
        for piece in break_run_ons(chunk):
            sentences.append(finish(add_commas(piece)))
    return " ".join(s for s in sentences if s)
