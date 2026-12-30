from brainrot.service import BrainrotService


def test_service_end_to_end(tmp_path):
    svc = BrainrotService(tmp_path / "b.db", tmp_path / "models")
    assert not svc.trained
    report = svc.train(evaluate=False)
    assert svc.trained and "sense_model" in report

    result, tid = svc.translate("that is so rizzmaxxing fr")
    assert tid == 1
    assert "rizzmaxxing" in result.unknown
    assert svc.unknown()[0]["term"] == "rizzmaxxing"

    learned = svc.correct("that is so rizzmaxxing fr", "That is so charming, seriously.", tid)
    assert ("rizzmaxxing", "charming") in learned.learned_terms
    assert svc.translate("ur so rizzmaxxing")[0].output == "You're so charming."
    assert svc.unknown() == []
    assert svc.stats()["corrections"] == 1

    # A fresh service on the same files remembers what was learned.
    again = BrainrotService(tmp_path / "b.db", tmp_path / "models")
    assert again.trained
    assert again.translate("so rizzmaxxing", log=False)[0].output == "So charming."
