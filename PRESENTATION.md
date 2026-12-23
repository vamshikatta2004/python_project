# AI Negotiation Coach — Institute Presentation & Viva Package

## 1. Project Overview
**AI Negotiation Coach** is an interactive, privacy-first **interview preparation, communication coaching, career intelligence, and salary negotiation platform** built with **Python, Streamlit, SQLite (WAL), Pandas, Plotly, FPDF2, and the Google Gemini API (`google-genai`)**. It operates seamlessly in both **Live Gemini AI** mode and **Offline Demo Mode** with clear source labeling.

## 2. Problem Statement
Job seekers—especially freshers and early-career engineers—face three practical gaps:
1. Unstructured answers with hedging language and missing measurable impact.
2. Limited safe, realistic practice for salary counteroffers, benefits, and workplace conflicts.
3. Fragmented tools that lack adaptive difficulty, resume-to-JD alignment, privacy controls, and long-term analytics.

## 3. Project Objectives
- Provide realistic Technical, HR, Behavioral, and Situational mock interviews with adaptive difficulty and context-aware follow-ups.
- Evaluate written communication across 6 measurable skills without claiming vocal emotion or body-language detection from text.
- Enable safe salary and workplace negotiation practice backed by BATNA/ZOPA worksheets and offer comparison.
- Offer in-memory resume parsing (with PII redaction), Resume-to-JD matching, skill-gap analysis, and JD-based question generation.
- Deliver optional privacy-first voice-to-text practice, multilingual AI coaching, opt-in reminders, and RBAC-gated institute cohort analytics.
- Guarantee 100% offline usability and strict per-user SQLite data isolation.

## 4. Existing System vs. Proposed System

| Aspect | Traditional / Static Prep Platforms | AI Negotiation Coach (Proposed) |
| :--- | :--- | :--- |
| **Questions** | Static lists | Adaptive, resume-grounded & JD-grounded with dynamic follow-ups |
| **Evaluation** | Self-grading or generic tips | 6-skill communication + technical rubric with coaching templates |
| **Negotiation** | Static articles | Interactive multi-turn simulator + BATNA/ZOPA + offer comparator |
| **Privacy** | Cloud-stored resumes & audio | In-memory PDF/DOCX/audio processing, PII redaction, local SQLite |
| **Availability** | Breaks without API key/internet | Dual AI architecture: Live Gemini AI + complete Offline Demo Mode |
| **Analytics** | Little historical insight | Weekly/monthly trends, streaks, readiness indicator, PDF exports |

## 5. System Architecture
```text
User Browser (Dark-Theme Streamlit UI — 7 Pages)
    │
    ├── app.py / config.py (.env secrets, model normalization, call caps)
    ├── utils/ai_client.py (AIClient: Live Gemini AI + Offline Demo fallback)
    ├── utils/voice_helper.py (In-memory STT via Gemini + WPM/filler stats)
    ├── utils/auth.py & validators.py (PBKDF2-HMAC-SHA256, sanitization)
    ├── modules/
    │   ├── interviewer.py, question_generator.py, answer_evaluator.py
    │   ├── negotiation.py (simulator + BATNA/ZOPA + offer comparison)
    │   ├── resume_analyzer.py, career_intelligence.py (Resume ↔ JD)
    │   ├── coach_engine.py, learning_paths.py, company_research.py
    │   └── analytics.py (streaks, readiness, trends), report_generator.py
    └── database/db.py (SQLite WAL, FK constraints, user_id isolation, RBAC)
```

## 6. Presentation Outline (8–10 Slides)
1. **Title & Motivation** — Problem facing freshers/developers in interviews & salary talks.
2. **Objectives & Existing vs. Proposed System** — Dual AI + privacy-first approach.
3. **Architecture & Technology Stack** — Streamlit, SQLite WAL, `google-genai`, Plotly, FPDF2.
4. **Core AI Integration** — How `AIClient` manages Live Gemini AI, caching, retries, key redaction, and Offline Demo fallback.
5. **Interview, Voice & Career Intelligence** — Adaptive mock interviews, Resume PII redaction, JD matching, optional in-memory STT.
6. **Negotiation Studio** — Multi-turn scenarios, strategy detection, BATNA/ZOPA planner, offer comparator.
7. **Analytics, Multilingual Coaching & Security** — Streaks, readiness, Weekly PDF, RBAC cohort view, PBKDF2 hashing.
8. **Testing Results & Live Demo** — Automated pytest suite + verified live browser walkthrough.
9. **Limitations & Future Scope** — Real-time bidirectional voice streaming, PostgreSQL multi-instance scaling.
10. **Conclusion & Q&A**.

## 7. Demonstration Script (5–7 Minutes)
1. **Home Dashboard (`/`):** Show dark theme, real vs. sample toggle, Practice Streak, Readiness Indicator, and `Live Gemini AI` badge.
2. **Resume Intelligence & JD Match:** Load a sample resume → show `[PHONE_REDACTED]` PII masking → run **Analyze Resume** → expand **Job Description (JD) Match** and show matched/missing skills + roadmap.
3. **AI Mock Interview:** Start a session (mention optional JD input & Voice STT consent box), submit one answer, highlight the 6-skill scorecard and adaptive follow-up.
4. **Quick Interview Mode:** Show lazy-loaded 5-stage sprint (only 1 call upfront).
5. **Salary Negotiation:** Run a turn against a recruiter persona, then open **BATNA / ZOPA Planner & Compare Two Offers**.
6. **Performance Analytics:** Showcase dark Plotly charts and download a **Weekly PDF Report**.
7. **Settings:** Show Dual AI switcher, configurable call cap (`60`), token telemetry, **Test Gemini Connection**, **Run DB Integrity Check**, Language selector, and Opt-In Reminders.

## 8. Likely Viva Questions & Answers
- **Q: How do you prevent API keys from leaking?**
  - Keys live only in gitignored `.env` / environment variables, never in source code. `utils/ai_client.py` masks `self.api_key` and any `AIza...` pattern as `[REDACTED]` in all error messages.
- **Q: What happens if the Gemini API is down or quota is exceeded?**
  - `AIClient` never retries `400/401/403/429` errors, retries transient errors once, logs no secrets, displays an automatic fallback banner, and switches cleanly to deterministic Offline Demo Mode without losing user data.
- **Q: How does the app handle the session call limit?**
  - It is a configurable application safeguard (`GEMINI_MAX_CALLS_PER_SESSION`, default `60`, adjustable `5–200` in Settings). Only **successful** live calls count against the cap; failed/retried attempts are tracked separately, deterministic queries are cached, and telemetry resets on sign-out.
- **Q: How do you isolate user data and prevent SQL injection?**
  - All SQL queries use `?` parameterized placeholders and filter by `user_id`. Passwords use `PBKDF2-HMAC-SHA256` (`200,000` iterations + 16-byte CSPRNG salt). Institute cohort summaries strictly verify `role IN ('instructor', 'admin')`.
- **Q: Does text analysis measure vocal confidence or body language?**
  - No. The UI explicitly states `Confidence*` reflects written phrasing indicators (specificity, assertiveness, minimal hedging) only.
- **Q: How is audio/resume privacy protected?**
  - Both uploaded resumes (`.pdf`/`.docx`, `<= 5 MB`) and optional voice recordings are processed strictly in-memory, with automatic email/phone redaction on resumes and zero raw audio persistence.
