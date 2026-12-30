"""Voice messages: speech to text, then the usual translation.

Works with the files chat apps produce (WhatsApp .opus/.ogg, iPhone .m4a, browser .webm,
.mp3, .wav). Transcription runs locally with faster-whisper, so voice notes never leave
your machine. The first run downloads the Whisper model (about 150 MB for "base").

    pip install faster-whisper
    BRAINROT_WHISPER_MODEL=small   # optional: tiny, base, small, medium, large-v3
"""
from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from . import paths

SPOKEN_VARIANTS_TSV = paths.DATA_DIR / "spoken_variants.tsv"
AUDIO_TYPES = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".webm", ".flac", ".mp4", ".amr", ".3gp"}
MAX_SECONDS = 10 * 60

# Telling Whisper which words to expect makes it far more likely to spell slang correctly.
SLANG_PROMPT = (
    "Casual voice note with Gen Z and Gen Alpha slang: no cap, fr, frfr, ong, deadass, rizz, "
    "rizzler, gyatt, skibidi, bussin, sus, mid, slay, ate, cooked, delulu, sigma, Ohio, "
    "fanum tax, mewing, mogging, aura, glazing, yapping, lowkey, highkey, bet, bruh, bro."
)


class VoiceError(Exception):
    """A voice message could not be read or transcribed."""


@dataclass
class Transcript:
    text: str
    language: str = "en"
    duration: float = 0.0
    backend: str = ""


class Transcriber(Protocol):
    name: str

    def transcribe(self, path: Path) -> Transcript: ...


class FasterWhisperTranscriber:
    name = "faster-whisper"

    def __init__(self, model_size: str | None = None, device: str = "auto", compute_type: str = "int8"):
        self.model_size = model_size or os.environ.get("BRAINROT_WHISPER_MODEL", "base")
        self.device = device
        self.compute_type = compute_type
        self._model = None

    @staticmethod
    def available() -> bool:
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return False
        return True

    def _load(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:  # pragma: no cover - depends on install
                raise VoiceError("Voice needs faster-whisper: pip install faster-whisper") from e
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    def transcribe(self, path: Path) -> Transcript:
        model = self._load()
        segments, info = model.transcribe(
            str(path),
            initial_prompt=SLANG_PROMPT,
            vad_filter=True,
            beam_size=5,
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return Transcript(text, info.language, float(info.duration), self.name)


# -- audio helpers ----------------------------------------------------------------
def check_audio_file(path: Path) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise VoiceError("The voice message is empty.")
    if path.suffix.lower() not in AUDIO_TYPES:
        raise VoiceError(f"Unsupported audio type {path.suffix!r}. Try {', '.join(sorted(AUDIO_TYPES))}.")


def audio_duration(path: Path) -> float | None:
    """Length in seconds using ffprobe, or None when ffprobe isn't installed."""
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout.strip()
        return float(out) if out and out != "N/A" else None
    except (subprocess.SubprocessError, ValueError):
        return None


def to_wav(path: Path) -> Path:
    """Convert any audio file to 16 kHz mono WAV with ffmpeg (what Whisper uses inside)."""
    if not shutil.which("ffmpeg"):
        raise VoiceError("ffmpeg is needed to convert this audio file.")
    out = Path(tempfile.mkstemp(suffix=".wav")[1])
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "16000", str(out)],
            check=True, timeout=120,
        )
    except subprocess.SubprocessError as e:
        out.unlink(missing_ok=True)
        raise VoiceError("Could not read that audio file.") from e
    return out


# -- transcript cleanup --------------------------------------------------------------
@lru_cache(maxsize=1)
def spoken_variants() -> list[tuple[re.Pattern, str]]:
    rows = []
    with open(SPOKEN_VARIANTS_TSV, encoding="utf-8", newline="") as fh:
        for row in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) < 2 or not row[0].strip() or row[0].startswith("#"):
                continue
            heard, written = row[0].strip(), row[1].strip()
            if heard.lower() == written.lower():
                continue
            rows.append((re.compile(rf"(?<![\w']){re.escape(heard)}(?![\w'])", re.IGNORECASE), written))
    rows.sort(key=lambda r: len(r[0].pattern), reverse=True)
    return rows


def fix_transcript(text: str) -> str:
    """Undo common speech-to-text misspellings of slang ("riz" -> "rizz")."""
    for pattern, written in spoken_variants():
        text = pattern.sub(written, text)
    return text


def default_transcriber() -> Transcriber | None:
    return FasterWhisperTranscriber() if FasterWhisperTranscriber.available() else None


def transcribe_file(path: Path, transcriber: Transcriber | None = None) -> Transcript:
    check_audio_file(path)
    duration = audio_duration(path)
    if duration is not None and duration > MAX_SECONDS:
        raise VoiceError(f"Voice messages up to {MAX_SECONDS // 60} minutes are supported.")
    transcriber = transcriber or default_transcriber()
    if transcriber is None:
        raise VoiceError("Voice needs faster-whisper: pip install faster-whisper")
    result = transcriber.transcribe(path)
    if duration and not result.duration:
        result.duration = duration
    result.text = fix_transcript(result.text)
    return result
