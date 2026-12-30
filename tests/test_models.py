import pytest

from brainrot.training import load_models, train_all
from brainrot.translator import Translator


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    from brainrot.db import Database
    db = Database(":memory:")
    models = tmp_path_factory.mktemp("models")
    report = train_all(db, models)
    sense, detector = load_models(models)
    return db, report, sense, detector


def test_report_beats_baseline(trained):
    _, report, _, _ = trained
    m = report["sense_model"]
    assert m["accuracy"] > m["majority_baseline"]
    assert report["slang_detector"]["held_out_accuracy"] > 0.8


@pytest.mark.parametrize("text,expected", [
    ("this soup is salty", "This soup is salty."),
    ("why u so salty", "Why are you so bitter?"),
    ("that curry was fire", "That curry was amazing."),
    ("the building is on fire", "The building is on fire."),
    ("i like ur shoes", "I like your shoes."),
    ("ur crazy bro", "You're crazy, dude."),
])
def test_trained_model_picks_meanings(trained, text, expected):
    db, _, sense, detector = trained
    t = Translator(db, resolver=sense, detector=detector)
    assert t.translate(text).output == expected


def test_detector(trained):
    *_, detector = trained
    assert detector.is_slang("rizzmaxxing")
    assert not detector.is_slang("photosynthesis")
