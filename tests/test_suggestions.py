import json

import pytest
from fastapi.testclient import TestClient

from brainrot import suggestions as sg
from brainrot.api import create_app
from brainrot.db import Database
from brainrot.service import BrainrotService


@pytest.fixture
def svc(tmp_path):
    return BrainrotService(tmp_path / "s.db", tmp_path / "m")


def test_api_stores_suggestion_for_review(svc):
    client = TestClient(create_app(svc))
    r = client.post("/api/suggest", json={"term": "zorp", "meaning": "cool", "example": "so zorp"})
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert svc.db.suggestions()[0]["term"] == "zorp"
    # Nothing changes until it's approved.
    assert client.post("/api/translate", json={"text": "so zorp"}).json()["output"] == "So zorp."
    assert client.post("/api/suggest", json={"term": "", "meaning": "x"}).status_code == 422
    assert client.post("/api/suggest", json={"term": "x" * 61, "meaning": "x"}).status_code == 422


def test_cors_allows_hosted_page(svc):
    client = TestClient(create_app(svc))
    r = client.options("/api/suggest", headers={"Origin": "https://example.github.io",
                                                "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") in ("*", "https://example.github.io")


def test_approve_and_reject_local():
    db = Database(":memory:")
    a = db.add_suggestion("zorp", "cool")
    b = db.add_suggestion("blip", "rubbish")
    added = []
    items = sg.pending(db, sg.Supabase("", ""))
    sg.decide(db, sg.find(items, a, None), approve=True, add_to_lexicon=lambda t, m: added.append((t, m)))
    sg.decide(db, sg.find(items, b, None), approve=False)
    assert added == [("zorp", "cool")]
    assert db.lookup("zorp")[0]["replacement"] == "cool"
    assert db.lookup("blip") == []
    assert db.suggestions("pending") == []
    with pytest.raises(LookupError):
        sg.find(sg.pending(db, sg.Supabase("", "")), a, None)


def test_supabase_client(monkeypatch):
    sent = []

    class Resp:
        def __init__(self, body): self.body = body
        def read(self): return self.body
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(req, timeout=0):
        sent.append((req.get_method(), req.full_url, req.headers.get("Apikey"), req.data))
        if req.get_method() == "GET":
            return Resp(json.dumps([{"id": 7, "term": "zorp", "meaning": "cool", "example": None}]).encode())
        return Resp(b"")

    monkeypatch.setattr(sg.urllib.request, "urlopen", fake_urlopen)
    sb = sg.Supabase("https://x.supabase.co", "secret")
    items = sb.pending()
    assert items[0].term == "zorp" and items[0].source == "supabase"
    sb.set_status(7, "approved")
    assert sent[0][:3] == ("GET", "https://x.supabase.co/rest/v1/suggestions?status=eq.pending&order=id.asc", "secret")
    assert sent[1][0] == "PATCH" and sent[1][1].endswith("suggestions?id=eq.7")
    assert json.loads(sent[1][3]) == {"status": "approved"}
