"""Server transcription for the mic button. No real API calls: the HTTP layer is replaced in each test."""
import importlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "DEEPGRAM_API_KEY", "BB_TRANSCRIBE_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("BB_DB_PATH", str(tmp_path / "t.db"))
    import db, transcribe
    importlib.reload(db); importlib.reload(transcribe)
    db.init(reset=True)
    return monkeypatch, transcribe


def test_provider_choice(env):
    mp, t = env
    assert t.provider() is None
    mp.setenv("DEEPGRAM_API_KEY", "dg"); assert t.provider() == "deepgram"
    mp.setenv("OPENAI_API_KEY", "oa"); assert t.provider() == "openai"


def test_vocabulary_has_deal_and_contact_names(env):
    _, t = env
    v = t.vocabulary()
    assert "Northpoint Logistics Center" in v and "Priya Raman" in v and "Halvorsen Industrial Partners" in v


def test_openai_request_shape(env):
    mp, t = env
    mp.setenv("OPENAI_API_KEY", "oa")
    seen = {}

    def fake_post(req):
        seen["url"], seen["headers"], seen["body"] = req.full_url, dict(req.header_items()), req.data
        return {"text": " Debrief, Northpoint. "}
    mp.setattr(t, "_post", fake_post)
    assert t.transcribe(b"AUDIO", "audio/mp4") == "Debrief, Northpoint."
    assert seen["url"].endswith("/v1/audio/transcriptions")
    assert seen["headers"]["Authorization"] == "Bearer oa"
    assert b'filename="debrief.m4a"' in seen["body"] and b"gpt-4o-mini-transcribe" in seen["body"]
    assert b"Priya Raman" in seen["body"] and b"AUDIO" in seen["body"]


def test_deepgram_request_and_parse(env):
    mp, t = env
    mp.setenv("DEEPGRAM_API_KEY", "dg")
    seen = {}

    def fake_post(req):
        seen["url"], seen["headers"] = req.full_url, dict(req.header_items())
        return {"results": {"channels": [{"alternatives": [{"transcript": "Met Priya from Halvorsen."}]}]}}
    mp.setattr(t, "_post", fake_post)
    assert t.transcribe(b"AUDIO", "audio/webm;codecs=opus") == "Met Priya from Halvorsen."
    assert "model=nova-3" in seen["url"] and "keyterm=" in seen["url"]
    assert seen["headers"]["Authorization"] == "Token dg" and seen["headers"]["Content-type"] == "audio/webm"


def test_errors_are_readable(env):
    mp, t = env
    with pytest.raises(t.TranscribeError, match="not set up"):
        t.transcribe(b"x", "audio/webm")
    mp.setenv("OPENAI_API_KEY", "oa")
    with pytest.raises(t.TranscribeError, match="empty"):
        t.transcribe(b"", "audio/webm")
    with pytest.raises(t.TranscribeError, match="too long"):
        t.transcribe(b"0" * (t.MAX_BYTES + 1), "audio/webm")


def test_route(env):
    mp, t = env
    import app as appmod
    importlib.reload(appmod)
    c = appmod.app.test_client()
    r = c.post("/transcribe", data={"audio": (__import__("io").BytesIO(b"AUDIO"), "debrief", "audio/mp4")})
    assert r.status_code == 503 and r.get_json()["ok"] is False
    mp.setenv("OPENAI_API_KEY", "oa")
    mp.setattr(appmod.transcribe, "_post", lambda req: {"text": "Debrief, Northpoint."})
    r = c.post("/transcribe", data={"audio": (__import__("io").BytesIO(b"AUDIO"), "debrief", "audio/mp4")})
    assert r.status_code == 200 and r.get_json() == {"ok": True, "text": "Debrief, Northpoint."}
    page = c.get("/debrief").get_data(as_text=True)
    assert "const SERVER_STT=true" in page


def test_strip_signoff():
    import ai
    assert ai.strip_signoff("Hi Owen,\n\nPlease turn the draft.\n\nThank you,") == "Hi Owen,\n\nPlease turn the draft."
    assert ai.strip_signoff("Hi.\n\nThanks.\n\nBest regards\nAlex") == "Hi."
    assert ai.strip_signoff("Thank you for touring today.\n\nNext steps below.") == "Thank you for touring today.\n\nNext steps below."
