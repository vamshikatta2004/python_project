# Security & Privacy Policy — AI Negotiation Coach

## 1. Secret & API Key Protection
- `GEMINI_API_KEY` is loaded exclusively from `.env` or environment/cloud secrets (never hardcoded in Python source).
- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `.streamlit/secrets.toml`, `data/`, `*.db`, `*.sqlite*`, `.venv/`, `__pycache__/`, and `.pytest_cache/`.
- `utils/ai_client.py` masks `self.api_key` and any `AIza...` pattern as `[REDACTED]` in error messages before display.

## 2. Authentication & Access Control
- User accounts use salted `PBKDF2-HMAC-SHA256` (`200,000` iterations, 16-byte CSPRNG salt) verified with constant-time `hmac.compare_digest` in `utils/auth.py`.
- All SQLite records are scoped by `user_id` so users cannot read or modify other users' sessions, transcripts, or analytics.
- Signing out calls `clear_user_transient_state()`, clearing cached responses, active practice state, and session API telemetry (`api_usage_stats`).
- The optional **Institute Cohort Monitor** in **Settings** strictly enforces `role IN ('instructor', 'admin')` and never returns `password_hash` or `salt`.

## 3. Database & Input Safety
- All SQLite queries in `database/db.py` use parameterized `?` placeholders (SQL-injection safe).
- SQLite runs with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`.
- User inputs are sanitized and validated via `utils/validators.py`.

## 4. Resume & Voice Privacy
- Uploaded resumes (`.pdf`/`.docx`, max `5 MB` enforced in both `.streamlit/config.toml` and `modules/resume_analyzer.py`) are parsed strictly **in memory** with zero temporary disk files and automatic email/phone redaction (`redact_pii`).
- Optional voice input requires explicit user consent via checkbox, processes audio strictly in memory for transcription, never saves raw audio to disk/SQLite, and lets users clear transcripts anytime.

## 5. Cloud & Transport Security
- `.streamlit/config.toml` enforces `enableXsrfProtection = true`, `gatherUsageStats = false`, and `maxUploadSize = 5`.
- Streamlit Community Cloud terminates **HTTPS/TLS** automatically; for self-hosted deployments, place Nginx, Caddy, or a cloud load balancer with TLS in front of port `8501`.
