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
