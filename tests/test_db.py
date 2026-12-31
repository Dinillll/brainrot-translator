def test_seeded_on_first_open(db):
    stats = db.stats()
    assert stats["terms"] > 250
    assert stats["examples"] > 100
    assert db.lookup("No Cap")[0]["replacement"] == "honestly"


def test_add_term_overrides_and_clears_unknown(db):
    db.note_unknown("zorp", "that is so zorp")
    assert db.unknown_terms()[0]["term"] == "zorp"
    db.add_term("zorp", "cool", meaning="cool")
    assert db.lookup("zorp")[0]["replacement"] == "cool"
    assert db.unknown_terms() == []


def test_candidate_votes_accumulate(db):
    assert db.vote_candidate("blorp", "awesome") == 1
    assert db.vote_candidate("blorp", "awesome") == 2
    db.mark_promoted("blorp", "awesome")
    assert db.candidates(promoted=True)[0]["term"] == "blorp"


def test_feedback_roundtrip(db):
    tid = db.log_translation("ur mid", "You're mediocre.")
    db.add_feedback("ur mid", "You're mediocre.", corrected="You're average.", translation_id=tid)
    assert db.corrections()[0]["corrected_output"] == "You're average."
    assert db.stats()["corrections"] == 1


def test_reseed_updates_seed_rows_but_keeps_learned(tmp_path, monkeypatch):
    from brainrot import db as dbmod
    from brainrot.db import Database

    path = tmp_path / "s.db"
    d = Database(path)
    d.add_term("mid", "average", source="correction")  # someone taught this
    d.close()
    with Database(path)._conn as c:  # pretend an old seed had a different meaning
        c.execute("UPDATE terms SET replacement = 'old' WHERE term = 'bussin'")
        c.execute("UPDATE meta SET value = 'stale' WHERE key = 'seed_hash'")
    d = Database(path)
    assert d.lookup("bussin")[0]["replacement"] == "really good"
    assert d.lookup("mid")[0]["replacement"] == "average"
