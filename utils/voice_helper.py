"""Privacy-first Voice Interview Helper (in-memory Speech-to-Text & measurable pace stats)."""

from __future__ import annotations

import re
from typing import Any

from utils.ai_client import AIClient

try:
    from google.genai import types
except ImportError:  # pragma: no cover
    types = None

VOICE_PRIVACY_NOTICE = (
    "Privacy & Consent: Audio is processed strictly in-memory for transcription and is NEVER saved to disk or SQLite. "
    "You can edit or delete your transcript at any time. Text input always remains available as a fallback."
)

FILLER_WORDS = ("um", "uh", "like", "you know", "basically", "actually", "literally", "sort of", "kind of")


def transcribe_audio_bytes(
    audio_bytes: bytes,
    mime_type: str = "audio/wav",
    ai_client: AIClient | None = None,
    language: str = "English",
) -> dict[str, Any]:
    """Transcribe in-memory audio bytes via Live Gemini AI, failing safely when offline."""
    if not audio_bytes:
        return {"ok": False, "text": "", "mode": "Demo Mode (Offline)", "error": "Empty audio recording."}

    client = ai_client or AIClient()
    if not client.live_enabled or types is None:
        return {
            "ok": False,
            "text": "",
            "mode": "Demo Mode (Offline)",
            "error": (
                "Live speech-to-text requires Live Gemini AI mode with an active API key. "
                "Please type or paste your answer in the text box below (no audio was stored)."
            ),
        }

    sdk_client = client._get_client()
    if sdk_client is None:
        return {
            "ok": False,
            "text": "",
            "mode": "Demo Mode (Offline)",
            "error": "Gemini client unavailable; please use text input instead.",
        }

    if int(client.usage.get("calls_made", 0)) >= client.max_calls:
        client.usage["calls_blocked_limit"] = int(client.usage.get("calls_blocked_limit", 0)) + 1
        return {
            "ok": False,
            "text": "",
            "mode": "Demo Mode (Fallback)",
            "error": f"Session API call limit reached ({client.max_calls} calls). Please use text input or increase limit in Settings.",
        }

    try:
        client.usage["calls_attempted"] = int(client.usage.get("calls_attempted", 0)) + 1
        lang_hint = f" (spoken primarily in {language})" if language and language != "English" else ""
        part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type or "audio/wav")
        response = sdk_client.models.generate_content(
            model=client.model_name,
            contents=[
                part,
                f"Transcribe this interview answer accurately and cleanly{lang_hint}. Return ONLY the spoken transcript text.",
            ],
        )
        client._record_usage_metadata(response)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            client.usage["calls_failed"] = int(client.usage.get("calls_failed", 0)) + 1
            return {
                "ok": False,
                "text": "",
                "mode": "Demo Mode (Fallback)",
                "error": "No speech detected in the recording. Try speaking closer to the microphone or type your answer.",
            }
        client.usage["calls_made"] = int(client.usage.get("calls_made", 0)) + 1
        return {
            "ok": True,
            "text": text,
            "mode": f"Live Gemini AI ({client.model_name})",
            "error": "",
        }
    except Exception as exc:
        client.usage["calls_failed"] = int(client.usage.get("calls_failed", 0)) + 1
        friendly = client._format_friendly_error(exc)
        client.last_error = friendly
        return {
            "ok": False,
            "text": "",
            "mode": "Demo Mode (Fallback)",
            "error": f"Transcription unavailable: {friendly}",
        }


def analyze_transcript_pacing(transcript: str, duration_seconds: float | None = None) -> dict[str, Any]:
    """Compute objective, measurable speaking pace and filler counts from transcript text."""
    text = (transcript or "").strip()
    words = re.findall(r"\b\w+\b", text.lower())
    word_count = len(words)
    filler_hits: dict[str, int] = {}
    lower = text.lower()
    for fw in FILLER_WORDS:
        count = len(re.findall(rf"(?<!\w){re.escape(fw)}(?!\w)", lower))
        if count > 0:
            filler_hits[fw] = count

    wpm = None
    pace_note = "Provide recording duration to measure words per minute (WPM)."
    if duration_seconds and duration_seconds >= 2.0 and word_count > 0:
        wpm = round((word_count / duration_seconds) * 60.0, 1)
        if wpm < 105:
            pace_note = "Measured pace is slow/deliberate (<105 WPM) — good for clarity, watch energy."
        elif wpm <= 165:
            pace_note = "Ideal interview speaking pace (105–165 WPM)."
        else:
            pace_note = "Fast pace (>165 WPM) — pause briefly between key points for clarity."

    return {
        "word_count": word_count,
        "wpm": wpm,
        "filler_count": sum(filler_hits.values()),
        "filler_breakdown": filler_hits,
        "pace_note": pace_note,
    }
