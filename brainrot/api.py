"""Web API and chat page.

    uvicorn brainrot.api:app --reload
    open http://127.0.0.1:8000

Endpoints
    POST /api/translate   {"text": "..."}                       -> translation
    POST /api/voice       multipart file=<voice note>           -> transcript + translation
    POST /api/correct     {"text", "corrected", "translation_id"} -> what was learned
    POST /api/confirm     {"text", "translation_id"}            -> thumbs-up, adds training data
    POST /api/teach       {"term", "meaning"}                   -> learn a word directly
    POST /api/suggest     {"term", "meaning", ...}              -> store a suggestion for review
    POST /api/train       retrain both models
    GET  /api/lookup/{term}, /api/unknown, /api/stats, /api/health
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import paths
from .service import BrainrotService
from .voice import AUDIO_TYPES, VoiceError

WEB_DIR = paths.ROOT / "web"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


class TextIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class CorrectIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    corrected: str = Field(..., min_length=1, max_length=2000)
    translation_id: int | None = None


class ConfirmIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    translation_id: int | None = None


class SuggestIn(BaseModel):
    term: str = Field(..., min_length=1, max_length=60)
    meaning: str = Field(..., min_length=1, max_length=200)
    example: str | None = Field(None, max_length=300)
    bot_said: str | None = Field(None, max_length=400)
    better: str | None = Field(None, max_length=400)


class TeachIn(BaseModel):
    term: str = Field(..., min_length=1, max_length=60)
    meaning: str = Field(..., min_length=1, max_length=200)


def create_app(service: BrainrotService | None = None) -> FastAPI:
    app = FastAPI(title="Brainrot Translator", version="0.1.0")
    app.state.service = service
    # Lets a copy of site/ hosted elsewhere (e.g. GitHub Pages) send suggestions here.
    origins = [o.strip() for o in os.environ.get("BRAINROT_ALLOWED_ORIGINS", "*").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])

    def svc() -> BrainrotService:
        if app.state.service is None:
            app.state.service = BrainrotService(
                os.environ.get("BRAINROT_DB", paths.DB_PATH),
                Path(os.environ.get("BRAINROT_MODELS_DIR", paths.MODELS_DIR)),
                auto_train=True,
            )
        return app.state.service

    def payload(result, tid):
        d = result.to_dict()
        d["translation_id"] = tid
        return d

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.post("/api/translate")
    def translate(body: TextIn):
        return payload(*svc().translate(body.text))

    @app.post("/api/voice")
    async def voice(file: UploadFile = File(...)):
        suffix = Path(file.filename or "voice.webm").suffix.lower() or ".webm"
        if suffix not in AUDIO_TYPES:
            raise HTTPException(415, f"Unsupported audio type {suffix}")
        data = await file.read()
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Voice message is too large (25 MB max).")
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        try:
            transcript, result, tid = svc().translate_voice(tmp_path)
        except VoiceError as e:
            raise HTTPException(422, str(e)) from e
        finally:
            tmp_path.unlink(missing_ok=True)
        out = payload(result, tid)
        out["transcript"] = {"text": transcript.text, "language": transcript.language,
                             "duration": transcript.duration, "backend": transcript.backend}
        return out

    @app.post("/api/correct")
    def correct(body: CorrectIn):
        return svc().correct(body.text, body.corrected, body.translation_id).to_dict()

    @app.post("/api/confirm")
    def confirm(body: ConfirmIn):
        return svc().confirm(body.text, body.translation_id).to_dict()

    @app.post("/api/suggest", status_code=201)
    def suggest(body: SuggestIn):
        """A visitor's suggestion. Stored for review; it changes nothing until approved."""
        sid = svc().db.add_suggestion(body.term, body.meaning, body.example, body.bot_said, body.better)
        return {"id": sid, "status": "pending"}

    @app.post("/api/teach")
    def teach(body: TeachIn):
        return svc().teach(body.term, body.meaning).to_dict()

    @app.post("/api/train")
    def train():
        return svc().train()

    @app.get("/api/lookup/{term}")
    def lookup(term: str):
        rows = svc().lookup(term)
        if not rows:
            raise HTTPException(404, f"'{term}' isn't in the dictionary yet")
        return rows

    @app.get("/api/unknown")
    def unknown(limit: int = 50):
        return svc().unknown(limit)

    @app.get("/api/stats")
    def stats():
        return svc().stats()

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

        @app.get("/")
        def index():
            return FileResponse(WEB_DIR / "index.html")

    return app


app = create_app()
