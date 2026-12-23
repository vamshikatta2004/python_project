# AI Negotiation Coach

An interactive **interview preparation, communication coaching, and salary negotiation platform** built with **Python, Streamlit, SQLite, Pandas, Plotly, FPDF2, and the Google Gemini API** (with complete **Offline Demo Mode** support).

---

## 1. Project Overview

**AI Negotiation Coach** helps students, freshers entering IT placements in India, and experienced developers switching roles practice realistic interviews, evaluate written communication skills, analyze resumes, simulate compensation/workplace negotiations, and monitor progress over time. Every simulation works offline out of the box using rule-based Demo Mode heuristics and can be upgraded dynamically using a Gemini API key without rewriting any application module.

---

## 2. Problem Statement

Job seekers often struggle with three practical barriers before real interviews and offer discussions:
1. **Unstructured answers and vague phrasing** — candidates know concepts technically but hedge or skip measurable impact.
2. **Lack of safe, interactive salary & workplace negotiation practice** — freshers and early-career engineers rarely rehearse counteroffers, non-base levers, or stakeholder pushback.
3. **Opaque progress tracking & privacy concerns** — static question banks give no adaptive difficulty, topic breakdown, or safe local-first progress storage.

---

## 3. Main Features

1. **Home Dashboard (`pages/dashboard.py`)**: Candidate KPI strip with **Readiness Indicator**, **Practice Streak**, opt-in **In-App Reminders**, transparent **Real vs. Preloaded Sample** toggle, **AI Memory & Skill Level** tracker, **Personalized Learning Paths** (`Beginner` / `Intermediate` / `Advanced`), adaptive **Daily Communication Challenges**, **Initial Communication Assessment**, **Communication Coach & Scenario Lab**, and **Resume Intelligence** (in-memory PDF/DOCX extraction, PII redaction, role-fit scoring, and **Resume-to-JD Matching & Roadmap**).
2. **AI Mock Interview (`pages/mock_interview.py`)**: One-question-at-a-time Technical, HR, Behavioral, and Situational interviews across 4 experience levels, 6 interviewer personalities, adaptive difficulty (`Easy` -> `Medium` -> `Hard`), resume- and **JD-based** question generation, optional **Voice Answer Input** (consent-gated, in-memory STT + WPM/filler stats), and detection of `incomplete` / `unclear` / `off_topic` responses.
3. **Quick Interview Mode (`pages/quick_interview.py`)**: Rapid preparation sprint with **lazy-loaded stages** (generates briefing upfront, then each stage on entry).
4. **Company Interview Intelligence (`pages/company_intelligence.py`)**: Separates verified public links/dates (Wikipedia REST summary + Hacker News Algolia when reachable) and pasted JD skill extraction from clearly labeled `Demo Mode Simulated Prediction (Offline)` or Gemini predictions — never fabricating insider leaks.
5. **Salary & Workplace Negotiation Simulator (`pages/negotiation_simulator.py`)**: Multi-turn adaptive simulations across 8 scenarios and 4 counterpart personas, plus **BATNA / ZOPA Planner** and **Compensation Package Comparison**.
6. **Performance Analytics & PDF Export (`pages/performance.py`)**: Weekly & Monthly Performance Reports, week-over-week / month-over-month deltas, interactive dark-themed Plotly charts, improvement challenges, Markdown summary download, and vector-charted **Weekly Performance PDF Report** (`fpdf2`).
7. **Multi-User Accounts, Dual AI, Language & Data Management (`app.py`, `pages/settings.py`)**: Local salted PBKDF2-HMAC-SHA256 user accounts with strict `user_id` isolation, optional RBAC-gated **Institute Cohort Monitor** (`instructor`/`admin`), **Dual AI Mode** switcher (`Offline Demo Mode` vs `Live Gemini AI`), **Multilingual Coaching** selector (`English`, `Hindi`, `Telugu`, `Tamil`, `Kannada`, `Malayalam`), opt-in reminder preferences, configurable API request cap (`60` default, failed calls excluded from cap) + usage telemetry, JSON/CSV backups, SQLite integrity diagnostics, and permanent account deletion.

---

## 4. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.14 (`.venv`) |
| **Web UI** | Streamlit (`>=1.40.0`) |
| **Database** | SQLite 3 (WAL mode, foreign keys enabled, indexed per user) |
| **Data & Charts** | Pandas (`>=2.2.0`), Plotly (`>=5.24.0`) |
| **AI Integration** | Official `google-genai` SDK (`>=1.0.0`, default `gemini-3.5-flash-lite`) |
| **Documents & PDFs** | `pypdf` (`>=5.0.0`), `python-docx` (`>=1.1.2`), `fpdf2` (`>=2.8.0`) |
| **Public Web & Env** | `requests`, `beautifulsoup4`, `python-dotenv` |
| **Testing** | `pytest` (`>=8.3.0`) |

---

## 5. System Architecture

```text
AI_Negotiation_Coach/
├── app.py                     # Auth portal (Sign In / Register / Demo) & 7-page navigation
├── config.py                  # Personas, scenarios, env management, API safeguard defaults
├── requirements.txt           # Pinned minimum Python dependencies
├── DEPLOYMENT.md              # Production configuration, HTTPS, WAL backup & deploy checklist
├── .env.example               # Placeholder template for Gemini API key & request limits
├── .gitignore                 # Excludes .venv/, .env, data/, caches
├── .streamlit/config.toml       # Theme, telemetry opt-out, 5 MB upload cap & XSRF protection
├── database/
│   └── db.py                  # SQLite schema, migrations, user-isolated CRUD, JSON/CSV backup & restore
├── modules/
│   ├── interviewer.py         # Interactive Q&A loop, adaptive difficulty & summary
│   ├── question_generator.py  # Dynamic/demo questions, follow-ups & Quick Mode time scaler
│   ├── answer_evaluator.py    # 6 communication skills + technical rubric & heuristics
│   ├── negotiation.py         # Multi-scenario negotiation engine & strategy detector
│   ├── company_research.py    # Public lookup with SSL/network diagnostics + honest predictions
│   ├── analytics.py           # Pandas KPIs, weekly/monthly reports & skill curves
│   ├── coach_engine.py        # Initial assessment, AI memory, drills & scenario library
│   ├── learning_paths.py      # Curriculum tracks, Daily Challenges & learning advice
│   ├── resume_analyzer.py     # In-memory PDF/DOCX extraction, PII redaction & analysis
│   └── report_generator.py    # FPDF2 Weekly Performance PDF generator
├── pages/                     # 7 modular Streamlit pages
├── utils/
│   ├── ai_client.py           # Gemini SDK wrapper (timeout, cache, retry, usage cap, fallback)
│   ├── auth.py                # Salted PBKDF2-HMAC-SHA256 hashing & registration validation
│   ├── ui_helpers.py          # Responsive CSS, active AI client binding & evaluation cards
│   └── validators.py          # Input sanitation & boundary checks
└── tests/
    └── test_mvp.py            # Automated unit, integration, isolation & security suite
```

---

## 6. Database Architecture

SQLite (`data/coach.db`) initializes automatically via `database/db.py:init_db()` with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`:
- **`users`**: User accounts (`id`, `username`, salted `password_hash`, `salt`, profile target role/experience/salary, `is_demo_account`). Account `id=1` (`demo`) preserves seeded sample data cleanly.
- **`interview_sessions` & `interview_qa`**: Session summaries (`session_type`, `category`, `company`, `overall_score`, `ai_mode`, `is_sample`, `user_id`) linked to question-by-question 6-skill scores.
- **`negotiation_sessions`**: Multi-turn salary & workplace negotiation transcripts, initial/final offers, and 6-dimension scores scoped by `user_id` and linked to `interview_sessions`.
- **`learning_progress` & `daily_challenges_log`**: Per-user curriculum module completion state and adaptive Daily Challenge history.
- **`improvement_challenges` & `company_research_logs`**: User-scoped improvement milestones and logged company briefings.
- **Indexes**: `idx_sessions_user_created`, `idx_qa_session`, `idx_neg_user_created`, and `idx_daily_user_created`.

---

## 7. Gemini API Integration & Cost/Reliability Controls

All LLM calls pass through `utils/ai_client.py` (`AIClient` using official `google-genai`):
1. Mock interview question generation & resume-personalized prompts
2. Context-aware adaptive follow-up questions
3. 6-skill communication + technical evaluation
4. Resume critique and rewrite suggestions
5. Multi-turn negotiation counterpart replies & scorecards
6. Personalized coaching drills
7. Daily Challenge feedback
8. Context-aware learning path recommendations (on-demand trigger)

**Safeguards built into `AIClient`**:
- **Request/Response Validation**: Empty prompts rejected; long inputs bounded (`24,000` chars); JSON outputs parsed defensively via `extract_json_object`.
- **Timeouts & Transient-Only Retry**: Passes `HttpOptions(timeout=...)` (`GEMINI_TIMEOUT_SECONDS`, default `25s`) and retries once on transient network/5xx errors without retrying `401/403` auth errors or `429` quota errors.
- **Response Caching & Session Call Cap**: Deterministic low-temperature queries (`temperature <= 0.45`) reuse in-session cache (`cache_hits`), and `GEMINI_MAX_CALLS_PER_SESSION` (default `60`, adjustable in Settings) caps successful live calls per session to prevent accidental API overages without penalizing failed/retried attempts. External quotas and billing remain controlled by your Google AI Studio account.

---

## 8. Offline Demo Mode

Without a `GEMINI_API_KEY` or internet connectivity, **Offline Demo Mode** powers every page deterministically using rule-based evaluation heuristics, keyword overlap/STAR/hedging checks, built-in scenario libraries, sample resumes, and simulated counterpart negotiation turns. All outputs are explicitly labeled `Demo Mode (Offline)` or `Demo Mode (Offline Heuristic)` — never presented as live Gemini AI.

---

## 9. Installation Instructions (Windows)

```powershell
cd AI_Negotiation_Coach
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run locally:
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

---

## 10. Gemini API Configuration Instructions

1. Copy `.env.example` to `.env` (or configure directly inside the **Settings** page):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Add your key from Google AI Studio (`GEMINI_API_KEY=...`), set `DEMO_MODE=false` and `AI_MODE=live`, or adjust settings in **Settings -> 2. Dual AI Mode & Gemini API Configuration** and click **Test Gemini Connection**.
3. Keep `.env` out of Git (`.gitignore` already excludes `.env` and `data/`).

---

## 11. Testing Results

Run the automated suite anytime:
```powershell
.\.venv\Scripts\python.exe -m compileall -q app.py config.py database modules pages utils tests
.\.venv\Scripts\python.exe -m pytest -v
```
- Automated unit, database, backup/restore, security, mocked live Gemini pipeline, PDF export, and heuristic evaluation checks pass offline.
- **Note**: Because no live Gemini API key is configured in `.env`, real network calls to Google Gemini endpoints remain **NOT VERIFIED** until you add credentials and test connection.

---

## 12. Security & Privacy Considerations

- **Password & Session Isolation**: PBKDF2-HMAC-SHA256 (`200,000` rounds, 16-byte CSPRNG salt, constant-time compare) in `utils/auth.py`; `user_id` scoping on every SQLite query; `clear_user_transient_state()` on sign-out.
- **SQL & Input Hardening**: Parameterized `?` SQLite queries throughout `database/db.py`; input sanitization in `utils/validators.py`.
- **Upload Privacy**: Uploaded `.pdf`/`.docx` resumes (`<= 5 MB`, enforced in `config.toml` and `resume_analyzer.py`) are parsed strictly in-memory with zero temporary disk files and automatic email/phone redaction (`redact_pii`).
- **Secret Masking**: Any `api_key` echoed in SDK exceptions is scrubbed as `[REDACTED]`.
- **Remaining Risks**: Local `streamlit run` serves plain HTTP (`localhost`); terminate HTTPS/TLS at a reverse proxy before remote exposure, keep dependencies updated, and note that `.env` API settings are instance-wide unless locked down for multi-tenant hosting.

---

## 13. Deployment Instructions

See [DEPLOYMENT.md](DEPLOYMENT.md) for hosting environment variables, SQLite WAL persistent volume requirements, HTTPS proxy setup, and pre-release checks.

---

## 14. Known Limitations

- Live Google Gemini responses cannot be generated without an active API key (`Offline Demo Mode` provides rule-based approximations).
- Company Intelligence live web checks (`Wikipedia` / `Hacker News`) require unrestricted outbound HTTPS; networks with SSL inspection proxies fall back cleanly to pasted-JD keyword extraction and transparent predictions.
- `Confidence*` reflects written phrasing signals only, never voice tone or body language.
- Single-node SQLite (`data/coach.db`) requires persistent storage on PaaS deployments.

---

## 15. Future Improvements

- Live end-to-end QA benchmark against real Gemini API responses once credentials are provisioned.
- Optional speech-to-text / audio pacing practice module for vocal delivery coaching.
- PostgreSQL storage backend adapter for multi-instance cloud scaling.
- Role-specific live coding sandbox integration for software technical rounds.

---

## Institute Demonstration Sequence

Use this structured flow during live demonstrations (`.\.venv\Scripts\python.exe -m streamlit run app.py`):

1. **Dashboard** (`Home Dashboard`): Introduce candidate KPIs, toggle `Include preloaded sample demo sessions` to prove real-vs-sample transparency, showcase **Learning Path & Daily Challenge** (submitting one short challenge answer), and explain how **AI Memory** adapts difficulty.
2. **Resume Analysis** (`Home Dashboard -> 📄 Resume Intelligence`): Load a built-in Sample Resume (or upload a `.pdf`/`.docx`), show automatic `[EMAIL_REDACTED]` / `[PHONE_REDACTED]` PII protection, and run **Analyze Resume** to display 6-criterion scoring and non-fabricating bullet suggestions.
3. **Mock Interview** (`AI Mock Interview`): Start a resume-personalized or Technical interview, submit an answer, and point out the 6-skill communication + technical scorecard, adaptive follow-up question generation, and `Demo Mode (Offline Heuristic)` transparency label.
4. **Negotiation Simulator** (`Salary Negotiation`): Select `New Job Offer Negotiation` or a workplace scenario (e.g., `Project Deadline Negotiation`), respond using collaborative framing, and show dynamic offer progression, detected strategy, and suggested next responses.
5. **Performance Analytics** (`Performance Analytics`): Show Weekly & Monthly Performance Reports, category comparison and communication-over-time charts, and personalized SQLite improvement challenges.
6. **PDF Report** (`Performance Analytics`): Click **📄 Export PDF Report** to download and open the generated vector-chart Weekly Performance PDF.
7. **Settings** (`Settings`): Show Dual AI Mode (`Offline Demo Mode` / `Live Gemini AI`), Session API Call Cap & Telemetry, **Run DB Integrity Check** (`ok · FK violations: 0`), **Export JSON Backup**, and **Sign Out / Switch Account** to demonstrate isolated multi-user registration.
