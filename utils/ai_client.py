"""Clean Gemini AI integration layer with timeouts, caching, request caps, usage tracking, and Demo fallback."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any

from config import (
    DEFAULT_API_TIMEOUT_SECONDS,
    DEFAULT_GEMINI_MODEL,
    get_api_key,
    get_max_api_calls,
    is_demo_mode,
    normalize_gemini_model,
)

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - handled cleanly if SDK is unavailable
    genai = None
    types = None

MAX_PROMPT_CHARS = 24_000


@dataclass
class AIResult:
    """Structured wrapper indicating whether live Gemini AI or offline Demo Mode produced a result."""

    ok: bool
    text: str = ""
    data: dict[str, Any] | None = None
    used_live_ai: bool = False
    mode_label: str = "Demo Mode (Offline)"
    error: str | None = None
    cached: bool = False


class AIClient:
    """Unified interface for Gemini API calls with reliability & cost-control safeguards."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        force_demo: bool | None = None,
        timeout_seconds: int | None = None,
        max_calls: int | None = None,
        usage_tracker: dict[str, int] | None = None,
        response_cache: dict[str, AIResult] | None = None,
        language: str = "English",
    ) -> None:
        self.api_key = get_api_key(api_key)
        self.model_name = normalize_gemini_model(model_name or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL))
        self.force_demo = force_demo
        self.language = (language or "English").strip() or "English"
        self.timeout_seconds = max(5, min(120, int(timeout_seconds or DEFAULT_API_TIMEOUT_SECONDS)))
        self.max_calls = get_max_api_calls(max_calls)
        self.usage: dict[str, int] = usage_tracker if usage_tracker is not None else {
            "calls_made": 0,
            "calls_attempted": 0,
            "calls_failed": 0,
            "cache_hits": 0,
            "calls_blocked_limit": 0,
            "prompt_tokens": 0,
            "response_tokens": 0,
            "total_tokens": 0,
        }
        self._cache: dict[str, AIResult] = response_cache if response_cache is not None else {}
        self.last_error: str | None = None

    @property
    def live_enabled(self) -> bool:
        """Return True if live Gemini calls are configured and available."""
        if is_demo_mode(self.api_key, self.force_demo):
            return False
        return genai is not None and bool(self.api_key)

    @property
    def mode_label(self) -> str:
        """Human-readable label describing the active execution mode."""
        return f"Live Gemini AI ({self.model_name})" if self.live_enabled else "Demo Mode (Offline)"

    def remaining_calls(self) -> int:
        """Return how many live API calls remain before hitting the session safeguard cap."""
        used = int(self.usage.get("calls_made", 0))
        return max(0, self.max_calls - used)

    def _get_client(self):
        if not self.live_enabled:
            return None
        if types is not None:
            try:
                http_opts = types.HttpOptions(timeout=int(self.timeout_seconds * 1000))
                return genai.Client(api_key=self.api_key, http_options=http_opts)
            except Exception:
                pass
        return genai.Client(api_key=self.api_key)

    def _is_transient_error(self, exc: Exception) -> bool:
        """Retry only transient network/timeout/5xx server errors; never retry auth or quota exhaustion."""
        combined = f"{type(exc).__name__} {exc}".lower()
        if any(
            tok in combined
            for tok in [
                "400",
                "401",
                "403",
                "404",
                "429",
                "api_key_invalid",
                "api key not valid",
                "invalid_argument",
                "permission_denied",
                "resource_exhausted",
                "quota",
            ]
        ):
            return False
        return any(
            tok in combined
            for tok in [
                "timeout",
                "timed out",
                "deadline",
                "503",
                "500",
                "502",
                "504",
                "unavailable",
                "connection",
                "connecterror",
                "getaddrinfo",
                "reset",
                "readerror",
            ]
        )

    def _format_friendly_error(self, exc: Exception) -> str:
        """Convert raw SDK/network errors into clear user-facing messages without leaking secrets."""
        raw = str(exc)
        if self.api_key and self.api_key in raw:
            raw = raw.replace(self.api_key, "[REDACTED]")
        raw = re.sub(r"AIza[A-Za-z0-9_-]{8,}", "[REDACTED]", raw)
        combined = f"{type(exc).__name__} {raw}".lower()

        if any(tok in combined for tok in ["api_key_invalid", "api key not valid", "401", "403", "permission_denied"]):
            return "Invalid or unauthorized Gemini API key. Verify your key in Settings or use Offline Demo Mode."
        if any(tok in combined for tok in ["429", "resource_exhausted", "quota", "rate limit"]):
            return "Gemini API rate limit or quota exceeded. Using Offline Demo Mode fallback automatically."
        if "404" in combined or ("not found" in combined and "model" in combined) or "no longer available" in combined:
            return f"Selected Gemini model '{self.model_name}' is unavailable. Try `gemini-3.5-flash-lite` in Settings."
        if any(
            tok in combined
            for tok in [
                "connect",
                "timeout",
                "timed out",
                "deadline",
                "nameresolution",
                "getaddrinfo",
                "network",
                "dns",
                "ssl",
                "readerror",
            ]
        ):
            return "Cannot reach Gemini API (network unavailable or timed out). Using Offline Demo Mode fallback automatically."
        return f"Gemini API unavailable ({type(exc).__name__}). Using Offline Demo Mode fallback automatically."

    def _record_usage_metadata(self, response: Any) -> None:
        meta = getattr(response, "usage_metadata", None)
        if not meta:
            return
        p_tok = int(getattr(meta, "prompt_token_count", 0) or 0)
        c_tok = int(getattr(meta, "candidates_token_count", 0) or 0)
        t_tok = int(getattr(meta, "total_token_count", 0) or (p_tok + c_tok))
        self.usage["prompt_tokens"] = int(self.usage.get("prompt_tokens", 0)) + p_tok
        self.usage["response_tokens"] = int(self.usage.get("response_tokens", 0)) + c_tok
        self.usage["total_tokens"] = int(self.usage.get("total_tokens", 0)) + t_tok

    def test_connection(self) -> tuple[bool, str]:
        """Verify Gemini connectivity without exposing API credentials."""
        if genai is None:
            return False, "google-genai package is not installed. Using Demo Mode."
        if not self.api_key:
            return False, "No Gemini API key configured. Enter a key or continue in Demo Mode."
        if self.force_demo:
            return False, "Offline Demo Mode is selected. Switch to Live Gemini AI to test connectivity."
        res = self.generate_text_with_meta("Reply with exactly: OK", temperature=0.0, use_cache=False)
        if res.used_live_ai and res.ok:
            return True, f"Connected to {self.model_name}! Live Gemini AI is ready."
        return False, res.error or "Could not reach Gemini API; Demo Mode fallback remains active."

    def generate_text_with_meta(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.6,
        use_cache: bool = True,
        response_mime_type: str | None = None,
    ) -> AIResult:
        """Generate plain text with validation, caching, session cap, transient retry, and Demo fallback."""
        self.last_error = None
        cleaned_prompt = (prompt or "").strip()
        if not cleaned_prompt:
            self.last_error = "Rejected empty AI prompt."
            return AIResult(ok=False, used_live_ai=False, mode_label="Demo Mode (Fallback)", error=self.last_error)

        if len(cleaned_prompt) > MAX_PROMPT_CHARS:
            cleaned_prompt = cleaned_prompt[:MAX_PROMPT_CHARS]

        client = self._get_client()
        if client is None:
            return AIResult(
                ok=False,
                used_live_ai=False,
                mode_label="Demo Mode (Offline)",
                error="Gemini API key not active",
            )

        effective_sys = system_instruction or ""
        if self.language and not self.language.lower().startswith("english"):
            lang_note = (
                f"Respond to the candidate (explanations, questions, tips, and feedback values) in {self.language}. "
                "Keep all JSON keys strictly in English. Maintain a professional, accurate tone."
            )
            effective_sys = f"{effective_sys}\n\n{lang_note}".strip()

        # Serve deterministic/analytical repeat queries from cache to save API quota
        cache_key = ""
        if use_cache and temperature <= 0.45:
            digest = hashlib.sha256(f"{self.model_name}|{self.language}|{effective_sys}|{cleaned_prompt}".encode("utf-8")).hexdigest()
            cache_key = digest
            if digest in self._cache:
                self.usage["cache_hits"] = int(self.usage.get("cache_hits", 0)) + 1
                cached_res = self._cache[digest]
                return AIResult(
                    ok=cached_res.ok,
                    text=cached_res.text,
                    data=cached_res.data,
                    used_live_ai=cached_res.used_live_ai,
                    mode_label=cached_res.mode_label,
                    cached=True,
                )

        if int(self.usage.get("calls_made", 0)) >= self.max_calls:
            self.usage["calls_blocked_limit"] = int(self.usage.get("calls_blocked_limit", 0)) + 1
            self.last_error = (
                f"Session API call limit reached ({self.max_calls} calls). "
                "Using Offline Demo Mode fallback to protect quota/cost (increase limit in Settings if needed)."
            )
            return AIResult(ok=False, used_live_ai=False, mode_label="Demo Mode (Fallback)", error=self.last_error)

        config_kwargs: dict[str, Any] = {"temperature": temperature}
        if effective_sys and types is not None:
            config_kwargs["system_instruction"] = effective_sys
        if response_mime_type and types is not None:
            config_kwargs["response_mime_type"] = response_mime_type
        if self.model_name.startswith("gemini-4-") and types is not None and hasattr(types, "ThinkingConfig"):
            config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")
        config = types.GenerateContentConfig(**config_kwargs) if types is not None else None

        attempts = 2
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                self.usage["calls_attempted"] = int(self.usage.get("calls_attempted", 0)) + 1
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=cleaned_prompt,
                    config=config,
                )
                self._record_usage_metadata(response)
                try:
                    text = (getattr(response, "text", None) or "").strip()
                except Exception:
                    text = ""
                if not text:
                    self.usage["calls_failed"] = int(self.usage.get("calls_failed", 0)) + 1
                    self.last_error = "Gemini returned an empty response. Using Demo Mode fallback."
                    return AIResult(ok=False, used_live_ai=False, mode_label="Demo Mode (Fallback)", error=self.last_error)
                self.usage["calls_made"] = int(self.usage.get("calls_made", 0)) + 1
                res = AIResult(
                    ok=True,
                    text=text,
                    used_live_ai=True,
                    mode_label=f"Live Gemini AI ({self.model_name})",
                )
                if cache_key:
                    self._cache[cache_key] = res
                return res
            except Exception as exc:
                last_exc = exc
                self.usage["calls_failed"] = int(self.usage.get("calls_failed", 0)) + 1
                if attempt == 0 and self._is_transient_error(exc) and int(self.usage.get("calls_made", 0)) < self.max_calls:
                    time.sleep(0.3)
                    continue
                break

        self.last_error = self._format_friendly_error(last_exc or RuntimeError("Unknown error"))
        return AIResult(
            ok=False,
            used_live_ai=False,
            mode_label="Demo Mode (Fallback)",
            error=self.last_error,
        )

    def generate_json_with_meta(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.4,
        use_cache: bool = True,
    ) -> AIResult:
        """Generate and parse a JSON object with explicit live-AI status tracking."""
        json_instruction = (
            f"{system_instruction}\n\n"
            "IMPORTANT: Respond ONLY with valid JSON. Do not include markdown fences or commentary outside JSON."
        ).strip()
        text_res = self.generate_text_with_meta(
            prompt,
            system_instruction=json_instruction,
            temperature=temperature,
            use_cache=use_cache,
            response_mime_type="application/json",
        )
        if not text_res.ok:
            return text_res

        parsed = extract_json_object(text_res.text)
        if parsed is None:
            self.last_error = "Gemini returned an unexpected format (non-JSON). Using Demo Mode fallback."
            return AIResult(
                ok=False,
                text=text_res.text,
                used_live_ai=False,
                mode_label="Demo Mode (Fallback)",
                error=self.last_error,
            )
        return AIResult(
            ok=True,
            text=text_res.text,
            data=parsed,
            used_live_ai=True,
            mode_label=text_res.mode_label,
            cached=text_res.cached,
        )

    def generate_text(self, prompt: str, system_instruction: str = "", temperature: float = 0.6) -> str | None:
        """Call Gemini to generate plain text, returning None on fallback/error."""
        res = self.generate_text_with_meta(prompt, system_instruction=system_instruction, temperature=temperature)
        return res.text if res.ok else None

    def generate_json(self, prompt: str, system_instruction: str = "", temperature: float = 0.4) -> dict[str, Any] | None:
        """Call Gemini and parse a JSON object from the response, returning None on failure."""
        res = self.generate_json_with_meta(prompt, system_instruction=system_instruction, temperature=temperature)
        return res.data if res.ok else None


def extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Safely extract the first JSON object from an LLM response string."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
