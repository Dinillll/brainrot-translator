"""Quality checks over many messages: no crashes, tidy output, stable, fast."""
import random
import re
import time

import pytest

from brainrot.evaluate import load_eval_set
from brainrot.translator import Translator

JUNK = ["!!!", "???", "...", '"', "(", ")", "💀", "🔥", "😭", "ශ්‍රී ලංකා", "மச்சான்", "123",
        "@user", "#tag", "\n", "ÀÉÎ", "ok.", "U", "I", "LOL", "w/", "y'all", "—"]
FILLER = "i you he she the that is was so really my your and but we they this it a an not to".split()


@pytest.fixture(scope="module")
def t():
    return Translator()


def random_messages(t, n=1500, seed=11):
    rng = random.Random(seed)
    vocab = sorted(t.entries)
    for _ in range(n):
        parts = []
        for _ in range(rng.randint(0, 12)):
            r = rng.random()
            parts.append(rng.choice(vocab) if r < 0.4 else rng.choice(JUNK) if r < 0.55 else rng.choice(FILLER))
        msg = " ".join(parts)
        yield msg.upper() if rng.random() < 0.15 else msg


def test_random_messages_translate_cleanly(t):
    problems = []
    for msg in random_messages(t):
        out = t.translate(msg).output
        if "\u27e6" in out or "\u27e7" in out:
            problems.append(("internal marker left in output", msg, out))
        if "  " in out:
            problems.append(("double space", msg, out))
        if re.search(r",[.!?]|,,", out):
            problems.append(("comma before full stop", msg, out))
        if msg.strip() and not out.strip():
            problems.append(("empty output", msg, out))
    assert problems == []


def test_other_scripts_stay_whole(t):
    assert t.translate("ශ්‍රී ලංකා is so fire machan").output == "ශ්‍රී ලංකා is so amazing machan."
    assert t.translate("மச்சான் ur so mid").output == "மச்சான் you're so mediocre."


def test_translating_twice_changes_nothing(t):
    """Plain English that comes out should not be 'translated' again."""
    changed = []
    for text, _ in load_eval_set():
        once = t.translate(text).output
        twice = t.translate(once).output
        if once != twice:
            changed.append((text, once, twice))
    assert changed == []


def test_plain_english_untouched(t):
    for s in ["I'm crying at this movie because it's sad.", "The meeting is at 3pm in room 4.",
              "Can you send me the report by Friday?", "She cooked dinner for everyone."]:
        assert t.translate(s).output == s


def test_speed(t):
    long = ("no cap that fit is bussin fr she ate " * 60)[:2000]
    start = time.perf_counter()
    for _ in range(20):
        t.translate(long)
    assert (time.perf_counter() - start) / 20 < 0.5


@pytest.mark.parametrize("text", ["", "   ", "💀", "!!!", "\n\n", "🔥🔥🔥"])
def test_odd_inputs(t, text):
    r = t.translate(text)
    assert isinstance(r.output, str)
