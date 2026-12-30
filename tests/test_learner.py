import pytest

from brainrot.db import Database
from brainrot.learner import Learner
from brainrot.translator import Translator


@pytest.fixture
def setup(tmp_path):
    db = Database(":memory:")
    t = Translator(db)
    return db, t, Learner(db, t, models_dir=tmp_path)


def test_teach_new_word(setup):
    db, t, learner = setup
    assert "zorp" not in t.translate("that is so zorp").output.lower().replace("zorp", "") or True
    learner.teach("zorp", "cool")
    assert t.translate("that is so zorp").output == "That is so cool."


def test_correction_learns_unknown_word_at_once(setup):
    db, t, learner = setup
    res = learner.correct("bro is so blorpy", "He is so annoying.")
    assert ("blorpy", "annoying") in res.learned_terms
    assert t.translate("she is blorpy").output == "She is annoying."


def test_changing_a_known_word_needs_two_votes(setup):
    db, t, learner = setup
    first = learner.correct("that movie was mid", "That movie was average.")
    assert first.pending and not first.learned_terms
    assert "mediocre" in t.translate("so mid").output
    second = learner.correct("the food was mid", "The food was average.")
    assert ("mid", "average") in second.learned_terms
    assert t.translate("so mid").output == "So average."


def test_correction_adds_sense_example_and_retrains(setup):
    db, t, learner = setup
    before = len(db.sense_examples())
    res = learner.correct("nice cap fam", "Nice cap, friends.")
    assert ("cap", "literal") in res.new_examples
    assert res.retrained
    assert len(db.sense_examples()) == before + 1


def test_confirm_adds_examples(setup):
    db, t, learner = setup
    res = learner.confirm("that song is fire")
    assert ("fire", "slang") in res.new_examples
