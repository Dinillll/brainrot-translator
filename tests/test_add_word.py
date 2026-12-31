import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "add_word", Path(__file__).resolve().parent.parent / "scripts" / "add_word.py")
add_word = importlib.util.module_from_spec(spec)
spec.loader.exec_module(add_word)

ISSUE = """### Slang word or phrase

got no rizz

### What it means in plain English

has no charm

### Example message

he got no rizz

### What the translator said (if it got it wrong)

_No response_

### Better translation

He has no charm.
"""


def test_parse_issue_body():
    assert add_word.parse_issue_body(ISSUE) == {
        "term": "got no rizz", "meaning": "has no charm", "example": "he got no rizz", "better": "He has no charm."}


def test_add_and_replace(tmp_path):
    lex = tmp_path / "lexicon.tsv"
    lex.write_text("# header\nfire\tslang\tamazing\treally good\tgenz\nfire\tliteral\tfire\tflames\tgenz\n")
    assert add_word.add("Zorp", "cool", path=lex) == "added"
    with pytest.raises(SystemExit):
        add_word.add("zorp", "cooler", path=lex)
    assert add_word.add("fire", "excellent", replace=True, path=lex) == "updated"
    text = lex.read_text()
    assert "zorp\tmain\tcool\tcool\tgenz" in text
    assert "fire\tslang\texcellent" in text and "fire\tliteral\tfire" in text


def test_rejects_bad_input(tmp_path):
    lex = tmp_path / "lexicon.tsv"
    lex.write_text("")
    with pytest.raises(SystemExit):
        add_word.add("x" * 80, "too long", path=lex)
    with pytest.raises(SystemExit):
        add_word.add("ok", "fine", category="nonsense", path=lex)
