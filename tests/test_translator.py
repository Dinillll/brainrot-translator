import pytest

from brainrot.translator import Translator


@pytest.fixture(scope="module")
def t():
    return Translator()


@pytest.mark.parametrize("text,expected", [
    ("no cap that fit is bussin fr she ate",
     "Honestly, that outfit is really good, seriously. She did an amazing job."),
    ("ur so mid", "You're so mediocre."),
    ("whats ur name", "What's your name?"),
    ("y r u like this lol", "Why are you like this?"),
    ("im tired af tbh", "I'm extremely tired, to be honest."),
    ("brooooo wyd rn", "Dude, what are you doing right now?"),
    ("messi is the goat", "Messi is the greatest of all time."),
    ("the goat ate grass on the farm", "The goat ate grass on the farm."),
    ("not me crying at a cartoon", "I can't believe I'm crying at a cartoon."),
    ("thats cap", "That's a lie."),
    ("we're so cooked for the exam", "We're in big trouble for the exam."),
    ("chat is this real", "Everyone, is this actually happening?"),
    ("sooooo goooood", "So good."),
    ("i ate pizza", "I ate pizza."),
])
def test_examples(t, text, expected):
    assert t.translate(text).output == expected


def test_emoji_are_kept_as_typed(t):
    assert t.translate("bro thinks he's sigma 💀").output == "He thinks he's cool and independent. 💀"
    assert t.translate("💀💀💀").output == "💀💀💀"
    assert t.translate("that's fire 🔥 fr 😭").output == "That's amazing, seriously. 🔥 😭"


def test_changes_are_reported(t):
    r = t.translate("that song slaps")
    assert [c.original for c in r.changes] == ["slaps"]
    assert r.changes[0].replacement == "is really good"


def test_unknown_slang_is_flagged(t):
    r = t.translate("that is so zorbulent")
    assert r.unknown == ["zorbulent"]


def test_names_are_not_flagged(t):
    assert t.translate("i saw Zorbulent yesterday").unknown == []


def test_plain_english_passes_through(t):
    assert t.translate("I will see you at the station tomorrow.").output == "I will see you at the station tomorrow."


def test_its_giving(t):
    assert t.translate("its giving sigma").output == "It gives off this vibe: cool and independent."


def test_smh_becomes_its_own_sentence(t):
    assert t.translate("he forgot my bday smh").output == "He forgot my birthday. That's disappointing."


@pytest.mark.parametrize("text,expected", [
    ("u good bro", "Are you okay, dude?"),
    ("im done with this", "I've had enough of this."),
    ("he be tweaking fr", "He is always acting irrationally, seriously."),
    ("she dont even care", "She doesn't even care."),
    ("we was cooked", "We were in big trouble."),
    ("imma head out", "I'm going to head out."),
    ("gm bestie", "Good morning, best friend."),
    ("lmk if ur free tn", "Let me know if you're free tonight."),
    ("i carried the whole team gg", "I did all the work for the whole team. Good game."),
])
def test_sentence_repair_examples(t, text, expected):
    assert t.translate(text).output == expected
