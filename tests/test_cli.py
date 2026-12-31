from brainrot.cli import main


def run(capsys, tmp_path, *args, stdin=None, monkeypatch=None):
    base = ["--db", str(tmp_path / "c.db"), "--models", str(tmp_path / "m")]
    code = main(base + list(args))
    return code, capsys.readouterr().out


def test_shorthand_translate(capsys, tmp_path):
    code, out = run(capsys, tmp_path, "ur so mid")
    assert code == 0 and out.strip() == "You're so mediocre."


def test_teach_then_lookup(capsys, tmp_path):
    run(capsys, tmp_path, "teach", "glimbo", "amazing")
    code, out = run(capsys, tmp_path, "lookup", "glimbo")
    assert "amazing" in out


def test_chat_fix_flow(capsys, tmp_path, monkeypatch):
    lines = iter(["that beat is snorky", "/fix That beat is catchy.", "that is snorky", "/quit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(lines))
    code, out = run(capsys, tmp_path, "chat")
    assert "learned: snorky = catchy" in out
    assert "That is catchy." in out


def test_verbose_explains_words(capsys, tmp_path):
    code, out = run(capsys, tmp_path, "-v", "translate", "that song slaps")
    assert "'slaps': is really good" in out


def test_eval_command(capsys, tmp_path):
    code, out = run(capsys, tmp_path, "eval", "--min-exact", "0.85")
    assert code == 0
    assert '"examples"' in out
