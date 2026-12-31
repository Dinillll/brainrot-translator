import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from brainrot.api import create_app
from brainrot.service import BrainrotService
from brainrot.voice import Transcript


class FakeTranscriber:
    name = "fake"

    def transcribe(self, path):
        return Transcript("we so cooked fr", "en", 0.0, self.name)


@pytest.fixture
def client(tmp_path):
    svc = BrainrotService(tmp_path / "api.db", tmp_path / "models")
    svc.transcriber = FakeTranscriber()
    return TestClient(create_app(svc))


def test_translate_and_correct(client):
    r = client.post("/api/translate", json={"text": "ur so mid"}).json()
    assert r["output"] == "You're so mediocre."
    assert r["translation_id"] == 1
    learned = client.post("/api/correct", json={
        "text": "this flarnky beat", "corrected": "This catchy beat.", "translation_id": None}).json()
    assert learned["learned_terms"] == [{"term": "flarnky", "replacement": "catchy"}]
    assert client.post("/api/translate", json={"text": "so flarnky"}).json()["output"] == "So catchy."


def test_teach_lookup_stats(client):
    client.post("/api/teach", json={"term": "Zibzab", "meaning": "awesome"})
    assert client.get("/api/lookup/zibzab").json()[0]["replacement"] == "awesome"
    assert client.get("/api/lookup/nothinghere").status_code == 404
    assert client.get("/api/stats").json()["learned_terms"] >= 1


def test_voice_upload(client, tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    note = tmp_path / "n.ogg"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=duration=1",
                    "-c:a", "libopus", str(note)], check=True)
    with open(note, "rb") as fh:
        r = client.post("/api/voice", files={"file": ("n.ogg", fh, "audio/ogg")}).json()
    assert r["transcript"]["text"] == "we so cooked fr"
    assert r["output"] == "We're in big trouble, seriously."


def test_voice_rejects_text_file(client):
    r = client.post("/api/voice", files={"file": ("x.txt", b"hello", "text/plain")})
    assert r.status_code == 415


def test_empty_text_rejected(client):
    assert client.post("/api/translate", json={"text": ""}).status_code == 422


def test_chat_page_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "Brainrot Translator" in r.text
    assert client.get("/static/app.js").status_code == 200


def test_limits_and_bad_input(client):
    assert client.post("/api/translate", json={"text": "x" * 2001}).status_code == 422
    assert client.post("/api/translate", json={}).status_code == 422
    assert client.post("/api/teach", json={"term": "", "meaning": "x"}).status_code == 422
    r = client.post("/api/voice", files={"file": ("empty.ogg", b"", "audio/ogg")})
    assert r.status_code == 422


def test_sql_like_input_is_stored_as_text(client):
    term = "zz'); DROP TABLE terms;--"
    assert client.post("/api/teach", json={"term": term, "meaning": "nothing"}).status_code == 200
    assert client.get("/api/stats").json()["terms"] > 300


def test_concurrent_requests(client):
    from concurrent.futures import ThreadPoolExecutor
    texts = ["ur so mid", "no cap fr", "why u so salty", "chat is this real"] * 25
    with ThreadPoolExecutor(8) as pool:
        outs = list(pool.map(lambda t: client.post("/api/translate", json={"text": t}).json()["output"], texts))
    assert outs[:4] == ["You're so mediocre.", "Honestly, seriously.", "Why are you so bitter?",
                        "Everyone, is this actually happening?"]
    assert len(set(outs)) == 4
