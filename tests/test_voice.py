import shutil
import subprocess

import pytest

from brainrot import voice
from brainrot.service import BrainrotService


class FakeTranscriber:
    name = "fake"

    def __init__(self, text):
        self.text = text

    def transcribe(self, path):
        return voice.Transcript(self.text, "en", 0.0, self.name)


needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@pytest.fixture
def voice_note(tmp_path):
    """A 2-second WhatsApp-style .ogg (Opus) file."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    out = tmp_path / "note.ogg"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                    "-c:a", "libopus", str(out)], check=True)
    return out


def test_fix_transcript():
    assert voice.fix_transcript("bro got mad riz no capp") == "bro got mad rizz no cap"
    assert voice.fix_transcript("that's dead ass bussing") == "that's deadass bussin"
    assert voice.fix_transcript("Prism is fine") == "Prism is fine"


def test_rejects_wrong_file_type(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("hi")
    with pytest.raises(voice.VoiceError):
        voice.transcribe_file(f, FakeTranscriber("x"))


@needs_ffmpeg
def test_duration_and_wav(voice_note):
    assert voice.audio_duration(voice_note) == pytest.approx(2.0, abs=0.2)
    wav = voice.to_wav(voice_note)
    assert wav.stat().st_size > 1000
    wav.unlink()


@needs_ffmpeg
def test_voice_message_translated(tmp_path, voice_note):
    svc = BrainrotService(tmp_path / "v.db", tmp_path / "models")
    transcript, result, tid = svc.translate_voice(voice_note, FakeTranscriber("no cap that riz is bussing fr"))
    assert transcript.text == "no cap that rizz is bussin fr"
    assert transcript.duration == pytest.approx(2.0, abs=0.2)
    assert result.output == "Honestly, that charm is really good, seriously."
    assert svc.db.get_translation(tid)["mode"] == "voice"
