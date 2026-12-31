"""The browser version (site/brainrot.js) must translate exactly like the Python one."""
import importlib.util
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from brainrot.db import Database
from brainrot.evaluate import load_eval_set
from brainrot.models.sense_model import SenseModel
from brainrot.training import slang_vocab
from brainrot.translator import Translator

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")

spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)

EXTRA = [
    "", "   ", "hello there", "hey there bestie", "💀💀💀", "that's fire 🔥 fr 😭", "👍🏽 ok", "😮‍💨 we cooked", "LOL THATS SO FIRE", "Hello there, how are you today?",
    "ur mom is calling", "y'all wanna pull up tn?", "no cap no cap no cap", "it's giving main character energy",
    "she ate!!!", "a apple a day", "i'm so done with this 😭🔥", "the house is on fire omg call 911",
    "Messi is the GOAT fr", "brooooooo", "skibidi toilet rizz ohio", "hey bestie how r u",
    "nah fam that's cap", "idk what ur saying", "he's mogging everyone", "he's literally an npc", "She cooked dinner for everyone.", "ශ්‍රී ලංකා is fire", "he said “no cap” lol", "wyd...", "gm ☀️ bestie",
]


def fuzz_inputs(n=150, seed=3):
    rng = random.Random(seed)
    db = Database(":memory:")
    vocab = sorted({s.term for s in db.senses()})
    filler = "i you he she the that is was so really my your and but we they this it a an not".split()
    out = []
    for _ in range(n):
        k = rng.randint(1, 9)
        out.append(" ".join(rng.choice(vocab if rng.random() < 0.45 else filler) for _ in range(k)))
    return out


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("site")
    db = Database(tmp / "s.db")
    model = SenseModel.train(db.sense_examples(), slang_vocab(db))
    data_file = tmp / "data.json"
    build_site.build(db, model, data_file)
    return Translator(db, resolver=model), data_file


def assert_same(py, inputs, js):
    mismatches = []
    for text, j in zip(inputs, js):
        r = py.translate(text)
        mine = {"output": r.output, "changes": [[c.original, c.replacement] for c in r.changes]}
        if mine != j:
            mismatches.append((text, mine, j))
    assert mismatches == []


def run_js(data_file, inputs):
    proc = subprocess.run(["node", str(ROOT / "site" / "parity.js")], input=json.dumps(
        {"data": str(data_file), "inputs": inputs}), capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def test_parity_on_eval_set_and_edge_cases(both):
    py, data_file = both
    inputs = [t for t, _ in load_eval_set()] + EXTRA
    js = run_js(data_file, inputs)
    assert_same(py, inputs, js)


def test_parity_on_random_slang(both):
    py, data_file = both
    inputs = fuzz_inputs()
    assert_same(py, inputs, run_js(data_file, inputs))


def test_committed_data_file_is_current(tmp_path):
    """site/data.json must be rebuilt whenever the data files change."""
    fresh = tmp_path / "data.json"
    build_site.main(["--out", str(fresh)])
    committed = json.loads((ROOT / "site" / "data.json").read_text())
    new = json.loads(fresh.read_text())
    for key in ("entries", "templates", "emoji", "grammar", "examples"):
        assert committed[key] == new[key], f"site/data.json is out of date ({key}); run scripts/build_site.py"
