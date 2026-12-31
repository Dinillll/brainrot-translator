from brainrot import grammar


def p(text):
    return grammar.polish(text.split())


def test_capitals_apostrophes_and_full_stop():
    assert p("im so tired and i dont care") == "I'm so tired and I don't care."


def test_question_mark():
    assert p("what are you doing") == "What are you doing?"


def test_articles():
    assert p("that was a amazing idea") == "That was an amazing idea."
    assert p("an big win") == "A big win."


def test_commas_and_run_on_split():
    out = p("honestly that outfit is really good seriously she did an amazing job")
    assert out == "Honestly, that outfit is really good, seriously. She did an amazing job."


def test_repeats_removed():
    assert p("seriously seriously") == "Seriously."


def test_question_after_vocative():
    assert p("dude, what are you doing right now") == "Dude, what are you doing right now?"


def test_vocative_at_end_gets_comma():
    assert p("tell me the gossip best friend") == "Tell me the gossip, best friend."


def test_multi_word_replacements_are_deduplicated():
    assert grammar.polish(["messi", "is", "the", "the greatest of all time"]) == "messi is the greatest of all time.".capitalize()


def test_your_vs_youre():
    assert p("let me know if your free tonight") == "Let me know if you're free tonight."
    assert p("is that your dog") == "Is that your dog?"


def test_my_bad_gets_comma():
    assert p("my bad I forgot") == "My bad, I forgot."


def test_missing_be():
    assert p("you so funny") == "You're so funny."
    assert p("he not coming") == "He's not coming."
    assert p("why you so mad") == "Why you so mad?"  # the templates add "are" here


def test_habitual_be():
    assert p("he be tweaking") == "He is always tweaking."


def test_agreement():
    assert p("she don't care") == "She doesn't care."
    assert p("we was there") == "We were there."


def test_repeated_punctuation():
    assert p("no way!!!") == "No way!"
    assert p("are you serious???") == "Are you serious?"
