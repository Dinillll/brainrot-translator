"""Reviewing visitors' suggestions.

Suggestions arrive in one of two places:
  * Supabase, from the hosted page (set SUPABASE_URL and SUPABASE_SERVICE_KEY to read them;
    the service key is secret, so keep it in your shell, never in the page)
  * the local SQLite database, from your own copy of the web app (POST /api/suggest)

    python -m brainrot suggestions                 # list what's waiting
    python -m brainrot suggestions --approve 12    # add it to the dictionary
    python -m brainrot suggestions --reject 13
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .db import Database


@dataclass
class Suggestion:
    id: int
    source: str  # "supabase" or "local"
    term: str
    meaning: str
    example: str | None = None
    bot_said: str | None = None
    better: str | None = None


class Supabase:
    def __init__(self, url: str | None = None, key: str | None = None):
        self.url = (url or os.environ.get("SUPABASE_URL", "")).rstrip("/")
        self.key = key or os.environ.get("SUPABASE_SERVICE_KEY", "")

    @property
    def ready(self) -> bool:
        return bool(self.url and self.key)

    def _request(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(
            f"{self.url}/rest/v1/{path}",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "apikey": self.key,
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
        return json.loads(raw) if raw else None

    def pending(self) -> list[Suggestion]:
        rows = self._request("GET", "suggestions?status=eq.pending&order=id.asc") or []
        return [Suggestion(r["id"], "supabase", r["term"], r["meaning"], r.get("example"),
                           r.get("bot_said"), r.get("better")) for r in rows]

    def set_status(self, suggestion_id: int, status: str) -> None:
        self._request("PATCH", f"suggestions?id=eq.{int(suggestion_id)}", {"status": status})


def pending(db: Database, supabase: Supabase | None = None) -> list[Suggestion]:
    out = [Suggestion(r["id"], "local", r["term"], r["meaning"], r["example"], r["bot_said"], r["better"])
           for r in db.suggestions("pending")]
    supabase = supabase or Supabase()
    if supabase.ready:
        out = supabase.pending() + out
    return out


def find(items: list[Suggestion], suggestion_id: int, source: str | None) -> Suggestion:
    matches = [s for s in items if s.id == suggestion_id and (source is None or s.source == source)]
    if not matches:
        raise LookupError(f"No pending suggestion #{suggestion_id}")
    if len(matches) > 1:
        raise LookupError(f"#{suggestion_id} exists in both places; say --source supabase or --source local")
    return matches[0]


def decide(db: Database, item: Suggestion, approve: bool, supabase: Supabase | None = None,
           add_to_lexicon=None) -> None:
    """Approve (add the word) or reject a suggestion, and mark it in the place it came from."""
    status = "approved" if approve else "rejected"
    if approve:
        if add_to_lexicon is not None:
            add_to_lexicon(item.term, item.meaning)
        db.add_term(item.term, item.meaning, meaning=item.meaning, source="suggestion")
    if item.source == "local":
        db.set_suggestion_status(item.id, status)
    else:
        (supabase or Supabase()).set_status(item.id, status)
