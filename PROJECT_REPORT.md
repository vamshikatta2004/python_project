# AI Negotiation Coach — Project Report

## 1. Overview
**AI Negotiation Coach** is an interactive, privacy-first web application that helps students, freshers, and experienced developers prepare for technical/HR/behavioral interviews, evaluate written communication, analyze resumes against job descriptions, practice salary and workplace negotiations, and track long-term growth.

## 2. Architecture & Technology Stack
- **Frontend:** Streamlit (7-page multipage app with custom SVG logo and 4 runtime themes: Dark Navy, Midnight Emerald, Royal Obsidian, Classic Light)
- **AI Engine:** Official `google-genai` SDK (`gemini-3.5-flash-lite` default, plus `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`) paired with a complete deterministic **Offline Demo Mode**
- **Database:** SQLite 3 (`WAL` mode, foreign keys enabled, user-isolated schema, JSON/CSV backup & restore)
- **Analytics & Reports:** Pandas, Plotly (`plotly_dark` charts), FPDF2 (Weekly PDF reports)
- **Document & Web Tools:** `pypdf`, `python-docx`, `requests`, `beautifulsoup4`, `python-dotenv`
- **Testing:** `pytest` (25 automated tests)

## 3. Key Features
1. **Home Dashboard & AI Memory:** KPIs (Readiness Indicator, Practice Streak), Real vs. Sample toggle, Personalized Learning Paths, Daily Challenges, Initial 6-Skill Assessment, Coaching Lab, and opt-in in-app reminders.
2. **Resume Intelligence & Career Matching:** In-memory PDF/DOCX extraction, PII redaction, role-fit scoring, Resume-to-JD matching, skill-gap analysis, and learning roadmap.
3. **Adaptive AI Mock Interview:** Technical, HR, Behavioral, and Situational rounds, 6 interviewer personalities, dynamic difficulty (`Easy` ↔ `Medium` ↔ `Hard`), resume/JD-based prompts, context-aware follow-ups, and optional consent-gated in-memory voice STT.
4. **Quick Interview Mode:** Timed 5-stage sprint with lazy-loaded stages (minimizes upfront API calls).
5. **Salary & Workplace Negotiation Studio:** 8 compensation and workplace scenarios, 4 counterpart personas, strategy detection, BATNA/ZOPA worksheet, and Offer A vs. B comparison table.
6. **Company Intelligence:** Separates verified public links (Wikipedia, Hacker News) from clearly labeled AI/demo predictions.
7. **Performance Analytics & Settings:** Weekly/monthly trend charts, PDF report downloads, Dual AI switcher, configurable call cap (`60` default, failed calls excluded), multilingual coaching selector, DB integrity checks, and RBAC cohort monitor.

## 4. Database Persistence & Deployment Notes
- Local deployments persist data in `data/coach.db`.
- On **Streamlit Community Cloud**, the local filesystem is **ephemeral**—SQLite records reset on app redeploy/sleep unless backed up via **Settings → Export JSON Backup** or migrated to an external database (e.g., PostgreSQL/Supabase) in future versions.

## 5. Known Limitations & Future Scope
- Free-tier Gemini API quotas are governed by Google AI Studio; rate-limit errors fall back gracefully to Offline Demo Mode.
- `Confidence*` reflects written text indicators only (never vocal tone or body language).
- Voice input is turn-based speech-to-text without real-time streaming audio or TTS playback.
- Future enhancements: external PostgreSQL adapter, real-time bidirectional voice coaching, and instructor assignment authoring UI.
