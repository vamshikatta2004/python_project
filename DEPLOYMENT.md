# Deployment & Production Guide — AI Negotiation Coach

This guide covers environment configuration, secret management, SQLite operations, security controls, and deployment options for **AI Negotiation Coach**.

> **Offline-First Guarantee:** The platform runs completely out of the box in **Offline Demo Mode** with zero API keys or external internet access required.

---

## 1. Environment & Secret Management

1. **Never commit `.env` or `data/coach.db` to version control.** Both are excluded in `.gitignore`.
2. Copy `.env.example` to `.env` for local or single-server deployments:
   ```ini
   GEMINI_API_KEY=your_key_here_or_leave_blank
   GEMINI_MODEL=gemini-4-hydrogen
   DEMO_MODE=false
   ```
3. **Streamlit Community Cloud / Hosted Containers:**
   - Do not upload `.env`. Configure `GEMINI_API_KEY`, `GEMINI_MODEL`, and `DEMO_MODE` via the hosting provider's encrypted Secrets / Environment Variables UI.
   - `config.py` reads environment variables safely without logging or rendering secrets in UI controls (`type="password"`, `[REDACTED]` sanitization on errors in `utils/ai_client.py`).

---

## 2. Database & Persistence (`SQLite` in WAL Mode)

- **Storage path:** `AI_Negotiation_Coach/data/coach.db` (created automatically on startup via `database/db.py:init_db()`).
- **Concurrency & Performance:** SQLite runs with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`, plus composite indexes (`idx_sessions_user_created`, `idx_qa_session`, `idx_neg_user_created`, `idx_daily_user_created`) for fast multi-user analytics reads.
- **Backups & Portability:**
  - Users can download a full per-account JSON backup or CSV history from **Settings → Data Management & Backups** at any time.
  - Run **Check Database Integrity** in **Settings** (executes SQLite `PRAGMA integrity_check` and `PRAGMA foreign_key_check`).
- **Ephemeral Cloud Filesystems:** On containers with ephemeral disks (such as free-tier PaaS dynos), local SQLite files reset on redeploy. Advise users to export JSON backups from Settings before container restarts, or mount a persistent volume at `/app/data`.

---

## 3. Security Controls Checklist

| Area | Control Implemented |
| :--- | :--- |
| **Authentication** | Per-user accounts in `utils/auth.py` using `hashlib.pbkdf2_hmac("sha256", ..., 200_000)` with 16-byte random CSPRNG salts and `hmac.compare_digest`. |
| **Data Isolation** | All session, Q&A, negotiation, challenge, learning progress, and daily challenge queries filter strictly by `user_id`; `clear_user_transient_state()` wipes Streamlit session buffers on sign-out. |
| **SQL Safety** | All user-supplied fields use `?` parameterized queries in `database/db.py`. |
| **Upload Limits & Privacy** | `.streamlit/config.toml` sets `[server] maxUploadSize = 5` and `enableXsrfProtection = true`; `modules/resume_analyzer.py` validates extensions (`.pdf`/`.docx`) and size (`<= 5 MB`), parses strictly in-memory, and redacts emails/phones (`redact_pii`). |
| **Secret Protection** | API keys live only in `.env` / environment variables and are masked as `[REDACTED]` if an error message echoes credentials. |

---

## 4. Running Locally in Production-Style Mode (Windows)

```powershell
cd AI_Negotiation_Coach
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.port 8501
```

Before exposing externally over a LAN or reverse proxy:
- Terminate HTTPS/TLS at your reverse proxy (Nginx, Caddy, Cloudflare Tunnel, or platform load balancer) so login credentials and API settings are encrypted in transit.
- Keep `gatherUsageStats = false` and `enableXsrfProtection = true` in `.streamlit/config.toml`.

---

## 5. Pre-Deployment Verification

Run the automated test suite and syntax check before every release:

```powershell
cd AI_Negotiation_Coach
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m compileall -q app.py config.py database modules pages utils tests
```
