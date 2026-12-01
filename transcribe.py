"""Speech to text for the mic button, done on the server so it works the same in every browser:
Safari, Chrome, and the iPhone home-screen app.

The phone records the audio (MediaRecorder) and uploads it here; we send it to a transcription
service and return the text. Claude reads text but does not transcribe audio, so this needs a
separate key. Set ONE of these on Render (Environment):

    OPENAI_API_KEY    -> OpenAI transcription (model: BB_TRANSCRIBE_MODEL, default gpt-4o-mini-transcribe)
    DEEPGRAM_API_KEY  -> Deepgram (model: BB_TRANSCRIBE_MODEL, default nova-3)

With neither set, the app falls back to the browser's own dictation.
Only the standard library is used for the HTTP calls.
"""
import json
import os
import urllib.error
import urllib.request
import uuid

import db

MAX_BYTES = 24 * 1024 * 1024  # OpenAI's upload limit is 25 MB; a 5-minute phone recording is far smaller
TIMEOUT = 90


class TranscribeError(Exception):
    pass


def provider():
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("DEEPGRAM_API_KEY"):
        return "deepgram"
    return None


def vocabulary():
    """Deal and contact names, so the service spells 'Halvorsen' and 'Northpoint' right."""
    names = [r["name"] for r in db.rows("SELECT name FROM deals")]
    names += [r["name"] for r in db.rows("SELECT name FROM contacts")]
    names += [r["company"] for r in db.rows("SELECT DISTINCT company FROM contacts") if r["company"]]
    seen, out = set(), []
    for n in names:
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def _ext(content_type):
    ct = (content_type or "").split(";")[0].strip().lower()
    return {"audio/webm": "webm", "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/m4a": "m4a", "audio/aac": "m4a",
            "audio/mpeg": "mp3", "audio/ogg": "ogg", "audio/wav": "wav", "audio/x-wav": "wav", "video/mp4": "mp4"}.get(ct, "webm")


def _post(req):
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:300]
        raise TranscribeError(f"Transcription service error {e.code}: {detail}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise TranscribeError(f"Could not reach the transcription service: {e}") from e


def _openai(audio, content_type):
    model = os.environ.get("BB_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")
    boundary = uuid.uuid4().hex
    hint = "Commercial real estate broker debrief. Names: " + ", ".join(vocabulary()[:60])

    def field(name, value):
        return (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n").encode()

    body = field("model", model) + field("language", "en") + field("prompt", hint) + field("response_format", "json")
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"debrief.{_ext(content_type)}\"\r\n"
             f"Content-Type: {(content_type or 'audio/webm').split(';')[0]}\r\n\r\n").encode() + audio + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body, method="POST", headers={
        "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    return (_post(req).get("text") or "").strip()


def _deepgram(audio, content_type):
    model = os.environ.get("BB_TRANSCRIBE_MODEL", "nova-3")
    terms = "&".join("keyterm=" + urllib.request.quote(n) for n in vocabulary()[:50])
    url = f"https://api.deepgram.com/v1/listen?model={model}&language=en&smart_format=true&punctuate=true&{terms}"
    req = urllib.request.Request(url, data=audio, method="POST", headers={
        "Authorization": f"Token {os.environ['DEEPGRAM_API_KEY']}", "Content-Type": (content_type or "audio/webm").split(";")[0]})
    data = _post(req)
    try:
        return data["results"]["channels"][0]["alternatives"][0]["transcript"].strip()
    except (KeyError, IndexError) as e:
        raise TranscribeError("Unexpected response from the transcription service.") from e


def transcribe(audio, content_type):
    """Audio bytes in, text out. Raises TranscribeError with a message the broker can read."""
    p = provider()
    if p is None:
        raise TranscribeError("Transcription is not set up on this server.")
    if not audio:
        raise TranscribeError("The recording was empty. Try again and speak after the timer starts.")
    if len(audio) > MAX_BYTES:
        raise TranscribeError("The recording is too long. Keep debriefs under about 10 minutes.")
    return _openai(audio, content_type) if p == "openai" else _deepgram(audio, content_type)
