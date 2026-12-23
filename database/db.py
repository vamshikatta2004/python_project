"""SQLite database layer for storing user profile, interviews, evaluations, and negotiations."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from config import DB_PATH
from utils.auth import hash_password, validate_registration, verify_password


def _utc_now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_connection(db_path: Path | str = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row_factory enabled and safe commit/rollback."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Safely add a column to an existing SQLite table if missing."""
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(db_path: Path | str = DB_PATH, seed_if_empty: bool = True) -> None:
    """Create database tables if they do not exist and optionally seed sample data."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT NOT NULL DEFAULT 'Candidate',
                target_role TEXT NOT NULL DEFAULT 'Software Engineer',
                experience_level TEXT NOT NULL DEFAULT 'Fresher',
                current_salary_lpa REAL NOT NULL DEFAULT 0.0,
                expected_salary_lpa REAL NOT NULL DEFAULT 6.0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interview_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_type TEXT NOT NULL,
                category TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT 'General Practice',
                role TEXT NOT NULL DEFAULT 'Software Developer',
                experience_level TEXT NOT NULL DEFAULT 'Fresher',
                personality TEXT NOT NULL DEFAULT 'Friendly interviewer',
                overall_score REAL NOT NULL DEFAULT 0.0,
                duration_minutes INTEGER NOT NULL DEFAULT 15,
                summary TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                is_sample INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS interview_qa (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                question_number INTEGER NOT NULL,
                topic TEXT NOT NULL DEFAULT 'General',
                question_text TEXT NOT NULL,
                answer_text TEXT NOT NULL,
                score REAL NOT NULL,
                technical_score REAL NOT NULL,
                communication_score REAL NOT NULL,
                structure_score REAL NOT NULL,
                relevance_score REAL NOT NULL,
                confidence_score REAL NOT NULL,
                strengths TEXT NOT NULL DEFAULT '[]',
                weaknesses TEXT NOT NULL DEFAULT '[]',
                improved_answer TEXT NOT NULL DEFAULT '',
                recommendations TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS negotiation_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                experience_level TEXT NOT NULL,
                persona TEXT NOT NULL,
                current_salary_lpa REAL NOT NULL,
                expected_salary_lpa REAL NOT NULL,
                initial_offer_lpa REAL NOT NULL,
                final_offer_lpa REAL NOT NULL,
                confidence_score REAL NOT NULL,
                communication_score REAL NOT NULL,
                strategy_score REAL NOT NULL,
                justification_score REAL NOT NULL,
                counteroffer_score REAL NOT NULL,
                overall_score REAL NOT NULL,
                feedback_summary TEXT NOT NULL DEFAULT '',
                transcript_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                is_sample INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS company_research_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                mode TEXT NOT NULL,
                summary TEXT NOT NULL,
                sources_json TEXT NOT NULL DEFAULT '[]',
                questions_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS improvement_challenges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                challenge_key TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                target_score REAL NOT NULL DEFAULT 7.5,
                status TEXT NOT NULL DEFAULT 'active',
                progress_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS learning_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                module_key TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'not_started',
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, module_key)
            );

            CREATE TABLE IF NOT EXISTS daily_challenges_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                challenge_date TEXT NOT NULL,
                challenge_key TEXT NOT NULL,
                title TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                prompt TEXT NOT NULL,
                response_text TEXT NOT NULL,
                score REAL NOT NULL,
                feedback_summary TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL DEFAULT 'Demo Mode (Offline)',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT 'Candidate',
                target_role TEXT NOT NULL DEFAULT 'Software Developer',
                experience_level TEXT NOT NULL DEFAULT 'Fresher',
                current_salary_lpa REAL NOT NULL DEFAULT 0.0,
                expected_salary_lpa REAL NOT NULL DEFAULT 6.5,
                is_demo_account INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )

        # Safe schema upgrades for existing databases
        _ensure_column(conn, "interview_sessions", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "interview_sessions", "ai_mode", "TEXT NOT NULL DEFAULT 'Demo Mode (Offline)'")
        _ensure_column(conn, "interview_qa", "problem_solving_score", "REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "interview_qa", "clarity_score", "REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "interview_qa", "active_listening_score", "REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "interview_qa", "persuasion_score", "REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "interview_qa", "professionalism_score", "REAL NOT NULL DEFAULT 0.0")
        _ensure_column(conn, "interview_qa", "evaluation_mode", "TEXT NOT NULL DEFAULT 'Demo Mode (Offline)'")
        _ensure_column(conn, "negotiation_sessions", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "negotiation_sessions", "scenario_type", "TEXT NOT NULL DEFAULT 'New Job Offer Negotiation'")
        _ensure_column(conn, "negotiation_sessions", "evaluation_mode", "TEXT NOT NULL DEFAULT 'Demo Mode (Offline)'")
        _ensure_column(conn, "company_research_logs", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "improvement_challenges", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'student'")
        _ensure_column(conn, "users", "reminder_daily", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "users", "reminder_weekly", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "users", "reminder_goal", "INTEGER NOT NULL DEFAULT 0")

        # Performance indexes
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_user_created ON interview_sessions(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_qa_session ON interview_qa(session_id);
            CREATE INDEX IF NOT EXISTS idx_neg_user_created ON negotiation_sessions(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_daily_user_created ON daily_challenges_log(user_id, created_at DESC);
            """
        )

        existing_profile = conn.execute("SELECT id FROM user_profile WHERE id = 1").fetchone()
        if not existing_profile:
            conn.execute(
                """
                INSERT INTO user_profile (id, name, target_role, experience_level, current_salary_lpa, expected_salary_lpa, updated_at)
                VALUES (1, 'Aarav Sharma', 'Software Developer', 'Fresher', 0.0, 6.5, ?)
                """,
                (_utc_now_iso(),),
            )

        # Ensure default demo account (id=1) exists, preserving existing profile data
        demo_user = conn.execute("SELECT id FROM users WHERE id = 1").fetchone()
        if not demo_user:
            prof = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
            pw_hash, pw_salt = hash_password("demo123")
            now_ts = _utc_now_iso()
            conn.execute(
                """
                INSERT INTO users (
                    id, username, password_hash, salt, name, target_role,
                    experience_level, current_salary_lpa, expected_salary_lpa,
                    is_demo_account, created_at, updated_at
                )
                VALUES (1, 'demo', ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    pw_hash,
                    pw_salt,
                    prof["name"] if prof else "Aarav Sharma",
                    prof["target_role"] if prof else "Software Developer",
                    prof["experience_level"] if prof else "Fresher",
                    float(prof["current_salary_lpa"]) if prof else 0.0,
                    float(prof["expected_salary_lpa"]) if prof else 6.5,
                    now_ts,
                    now_ts,
                ),
            )

    if seed_if_empty and count_sessions(db_path) == 0:
        seed_sample_data(db_path)


def count_sessions(db_path: Path | str = DB_PATH, user_id: int | None = None) -> int:
    """Return count of interview sessions (optionally scoped to a user)."""
    with get_connection(db_path) as conn:
        if user_id is None:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM interview_sessions").fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM interview_sessions WHERE user_id = ?", (int(user_id),)).fetchone()
        return int(row["cnt"]) if row else 0


def save_reminder_preferences(
    user_id: int,
    reminder_daily: bool = False,
    reminder_weekly: bool = False,
    reminder_goal: bool = False,
    db_path: Path | str = DB_PATH,
) -> None:
    """Save opt-in in-app reminder preferences for the signed-in user."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE users
            SET reminder_daily = ?, reminder_weekly = ?, reminder_goal = ?, updated_at = ?
            WHERE id = ?
            """,
            (int(bool(reminder_daily)), int(bool(reminder_weekly)), int(bool(reminder_goal)), _utc_now_iso(), int(user_id)),
        )


def set_user_role(
    target_user_id: int,
    new_role: str,
    db_path: Path | str = DB_PATH,
) -> tuple[bool, str]:
    """Update a user's RBAC role ('student', 'instructor', 'admin')."""
    role_clean = (new_role or "").strip().lower()
    if role_clean not in {"student", "instructor", "admin"}:
        return False, "Role must be one of: student, instructor, admin."
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
            (role_clean, _utc_now_iso(), int(target_user_id)),
        )
        if cur.rowcount == 0:
            return False, "User not found."
    return True, f"Role updated to '{role_clean}'."


def fetch_cohort_summary(
    requesting_user_id: int,
    db_path: Path | str = DB_PATH,
) -> dict[str, Any]:
    """Return authorized group-level cohort metrics strictly for instructor/admin accounts."""
    with get_connection(db_path) as conn:
        req = conn.execute("SELECT role FROM users WHERE id = ?", (int(requesting_user_id),)).fetchone()
        if not req or str(req["role"]).lower() not in {"instructor", "admin"}:
            return {"authorized": False, "error": "Access denied: Instructor or Admin role required.", "students": []}

        rows = conn.execute(
            """
            SELECT u.id, u.username, u.name, u.target_role, u.experience_level, u.role,
                   COUNT(DISTINCT s.id) AS total_sessions,
                   ROUND(AVG(CASE WHEN s.is_sample = 0 THEN s.overall_score END), 2) AS avg_real_score,
                   COUNT(DISTINCT n.id) AS total_negotiations
            FROM users u
            LEFT JOIN interview_sessions s ON s.user_id = u.id
            LEFT JOIN negotiation_sessions n ON n.user_id = u.id
            WHERE u.role = 'student'
            GROUP BY u.id
            ORDER BY u.id ASC
            """
        ).fetchall()
        students = [dict(r) for r in rows]
        total_real = sum(int(st_row["total_sessions"] or 0) for st_row in students)
        return {
            "authorized": True,
            "error": "",
            "student_count": len(students),
            "total_group_sessions": total_real,
            "students": students,
        }


def register_user(
    username: str,
    password: str,
    name: str,
    target_role: str = "Software Developer",
    experience_level: str = "Fresher",
    current_salary_lpa: float = 0.0,
    expected_salary_lpa: float = 6.5,
    db_path: Path | str = DB_PATH,
) -> tuple[bool, str, int | None]:
    """Register a new private user account with PBKDF2-hashed password."""
    ok, msg = validate_registration(username, password, name)
    if not ok:
        return False, msg, None

    uname = username.strip().lower()
    pw_hash, pw_salt = hash_password(password)
    now_ts = _utc_now_iso()
    try:
        with get_connection(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO users (
                    username, password_hash, salt, name, target_role, experience_level,
                    current_salary_lpa, expected_salary_lpa, is_demo_account, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    uname,
                    pw_hash,
                    pw_salt,
                    name.strip(),
                    target_role.strip() or "Software Developer",
                    experience_level,
                    float(current_salary_lpa),
                    float(expected_salary_lpa),
                    now_ts,
                    now_ts,
                ),
            )
            return True, f"Account '@{uname}' created successfully!", int(cur.lastrowid)
    except sqlite3.IntegrityError:
        return False, f"Username '@{uname}' is already taken. Please pick another.", None


def authenticate_user(username: str, password: str, db_path: Path | str = DB_PATH) -> tuple[bool, str, dict[str, Any] | None]:
    """Verify user credentials and return safe user profile dict (never exposing password hash/salt)."""
    uname = (username or "").strip().lower()
    if not uname or not password:
        return False, "Please enter both username and password.", None

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
        if not row or not verify_password(password, row["salt"], row["password_hash"]):
            return False, "Invalid username or password.", None
        user_dict = {k: row[k] for k in row.keys() if k not in {"password_hash", "salt"}}
        return True, "Signed in successfully!", user_dict


def get_user_profile(user_id: int = 1, db_path: Path | str = DB_PATH) -> dict[str, Any]:
    """Fetch the active user's profile (excluding password credentials)."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, username, name, target_role, experience_level,
                   current_salary_lpa, expected_salary_lpa, is_demo_account,
                   role, reminder_daily, reminder_weekly, reminder_goal,
                   created_at, updated_at
            FROM users WHERE id = ?
            """,
            (int(user_id),),
        ).fetchone()
        if row:
            return dict(row)
        if int(user_id) == 1:
            legacy = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
            if legacy:
                d = dict(legacy)
                d["username"] = "demo"
                d["is_demo_account"] = 1
                return d
    return {
        "id": int(user_id),
        "username": "candidate",
        "name": "Candidate",
        "target_role": "Software Developer",
        "experience_level": "Fresher",
        "current_salary_lpa": 0.0,
        "expected_salary_lpa": 6.5,
        "is_demo_account": 1 if int(user_id) == 1 else 0,
        "updated_at": _utc_now_iso(),
    }


def save_user_profile(
    name: str,
    target_role: str,
    experience_level: str,
    current_salary_lpa: float,
    expected_salary_lpa: float,
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> None:
    """Update the active user's profile."""
    now_ts = _utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE users
            SET name = ?, target_role = ?, experience_level = ?,
                current_salary_lpa = ?, expected_salary_lpa = ?, updated_at = ?
            WHERE id = ?
            """,
            (name, target_role, experience_level, current_salary_lpa, expected_salary_lpa, now_ts, int(user_id)),
        )
        if int(user_id) == 1:
            conn.execute(
                """
                INSERT INTO user_profile (id, name, target_role, experience_level, current_salary_lpa, expected_salary_lpa, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    target_role = excluded.target_role,
                    experience_level = excluded.experience_level,
                    current_salary_lpa = excluded.current_salary_lpa,
                    expected_salary_lpa = excluded.expected_salary_lpa,
                    updated_at = excluded.updated_at
                """,
                (name, target_role, experience_level, current_salary_lpa, expected_salary_lpa, now_ts),
            )


def create_interview_session(
    session_type: str,
    category: str,
    company: str,
    role: str,
    experience_level: str,
    personality: str,
    overall_score: float = 0.0,
    duration_minutes: int = 15,
    summary: str = "",
    created_at: str | None = None,
    is_sample: int = 0,
    ai_mode: str = "Demo Mode (Offline)",
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> int:
    """Insert a new interview session row scoped to user_id and return its ID."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO interview_sessions (
                user_id, session_type, category, company, role, experience_level,
                personality, overall_score, duration_minutes, summary, created_at, is_sample, ai_mode
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                session_type,
                category,
                company,
                role,
                experience_level,
                personality,
                round(float(overall_score), 2),
                int(duration_minutes),
                summary,
                created_at or _utc_now_iso(),
                int(is_sample),
                ai_mode,
            ),
        )
        return int(cur.lastrowid)


def update_interview_session_score(
    session_id: int,
    overall_score: float,
    summary: str = "",
    ai_mode: str | None = None,
    user_id: int | None = None,
    db_path: Path | str = DB_PATH,
) -> None:
    """Update overall score, summary, and optionally ai_mode of an existing interview session."""
    with get_connection(db_path) as conn:
        if user_id is not None:
            if ai_mode is not None:
                conn.execute(
                    "UPDATE interview_sessions SET overall_score = ?, summary = ?, ai_mode = ? WHERE id = ? AND user_id = ?",
                    (round(float(overall_score), 2), summary, ai_mode, session_id, int(user_id)),
                )
            else:
                conn.execute(
                    "UPDATE interview_sessions SET overall_score = ?, summary = ? WHERE id = ? AND user_id = ?",
                    (round(float(overall_score), 2), summary, session_id, int(user_id)),
                )
        elif ai_mode is not None:
            conn.execute(
                "UPDATE interview_sessions SET overall_score = ?, summary = ?, ai_mode = ? WHERE id = ?",
                (round(float(overall_score), 2), summary, ai_mode, session_id),
            )
        else:
            conn.execute(
                "UPDATE interview_sessions SET overall_score = ?, summary = ? WHERE id = ?",
                (round(float(overall_score), 2), summary, session_id),
            )


def add_interview_qa(
    session_id: int,
    question_number: int,
    topic: str,
    question_text: str,
    answer_text: str,
    evaluation: dict[str, Any],
    created_at: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    """Save one evaluated question-answer pair for an interview session."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO interview_qa (
                session_id, question_number, topic, question_text, answer_text,
                score, technical_score, communication_score, structure_score,
                relevance_score, confidence_score, problem_solving_score,
                clarity_score, active_listening_score, persuasion_score,
                professionalism_score, evaluation_mode, strengths, weaknesses,
                improved_answer, recommendations, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                int(question_number),
                topic,
                question_text,
                answer_text,
                float(evaluation.get("overall_score", 0.0)),
                float(evaluation.get("technical_correctness", 0.0)),
                float(evaluation.get("communication_skills", 0.0)),
                float(evaluation.get("answer_structure", 0.0)),
                float(evaluation.get("relevance", 0.0)),
                float(evaluation.get("confidence_indicators", 0.0)),
                float(evaluation.get("problem_solving", evaluation.get("relevance", 0.0))),
                float(evaluation.get("clarity", evaluation.get("answer_structure", 0.0))),
                float(evaluation.get("active_listening", evaluation.get("relevance", 0.0))),
                float(evaluation.get("persuasion", evaluation.get("communication_skills", 0.0))),
                float(evaluation.get("professionalism", 7.5)),
                str(evaluation.get("mode", "Demo Mode (Offline)")),
                json.dumps(evaluation.get("strengths", [])),
                json.dumps(evaluation.get("weaknesses", [])),
                str(evaluation.get("improved_sample_answer", "")),
                json.dumps(evaluation.get("recommendations", [])),
                created_at or _utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def save_negotiation_session(
    company: str,
    role: str,
    experience_level: str,
    persona: str,
    current_salary_lpa: float,
    expected_salary_lpa: float,
    initial_offer_lpa: float,
    final_offer_lpa: float,
    scores: dict[str, Any],
    feedback_summary: str,
    transcript: list[dict[str, Any]],
    created_at: str | None = None,
    is_sample: int = 0,
    scenario_type: str = "New Job Offer Negotiation",
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> int:
    """Persist a completed negotiation simulation scoped to user_id and link an analytics session."""
    overall = float(scores.get("overall_score", 0.0))
    ts = created_at or _utc_now_iso()
    neg_mode = str(scores.get("mode", "Demo Mode (Offline)"))
    session_id = create_interview_session(
        session_type="negotiation",
        category="Negotiation",
        company=company,
        role=role,
        experience_level=experience_level,
        personality=f"{persona} ({scenario_type})",
        overall_score=overall,
        duration_minutes=10,
        summary=feedback_summary,
        created_at=ts,
        is_sample=is_sample,
        ai_mode=neg_mode,
        user_id=user_id,
        db_path=db_path,
    )

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO negotiation_sessions (
                user_id, session_id, company, role, experience_level, persona,
                scenario_type, evaluation_mode,
                current_salary_lpa, expected_salary_lpa, initial_offer_lpa, final_offer_lpa,
                confidence_score, communication_score, strategy_score,
                justification_score, counteroffer_score, overall_score,
                feedback_summary, transcript_json, created_at, is_sample
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                session_id,
                company,
                role,
                experience_level,
                persona,
                scenario_type,
                str(scores.get("mode", "Demo Mode (Offline)")),
                float(current_salary_lpa),
                float(expected_salary_lpa),
                float(initial_offer_lpa),
                float(final_offer_lpa),
                float(scores.get("confidence", 0.0)),
                float(scores.get("communication", 0.0)),
                float(scores.get("strategy", 0.0)),
                float(scores.get("justification", 0.0)),
                float(scores.get("counteroffer_handling", 0.0)),
                overall,
                feedback_summary,
                json.dumps(transcript),
                ts,
                int(is_sample),
            ),
        )
        return int(cur.lastrowid)


def save_company_research_log(
    company: str,
    role: str,
    mode: str,
    summary: str,
    sources: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> int:
    """Log company research output scoped to user_id."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO company_research_logs (user_id, company, role, mode, summary, sources_json, questions_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                company,
                role,
                mode,
                summary,
                json.dumps(sources),
                json.dumps(questions),
                _utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def fetch_interview_sessions(user_id: int = 1, db_path: Path | str = DB_PATH, limit: int = 200) -> list[dict[str, Any]]:
    """Fetch recent interview sessions for the active user ordered newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM interview_sessions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (int(user_id), int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_all_qa(user_id: int = 1, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Fetch all Q&A evaluations belonging to the active user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT q.*, s.category, s.company, s.role, s.experience_level, s.session_type, s.is_sample
            FROM interview_qa q
            JOIN interview_sessions s ON s.id = q.session_id
            WHERE s.user_id = ?
            ORDER BY q.created_at DESC, q.id DESC
            """,
            (int(user_id),),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_negotiation_sessions(user_id: int = 1, db_path: Path | str = DB_PATH, limit: int = 100) -> list[dict[str, Any]]:
    """Fetch recent negotiation sessions for the active user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM negotiation_sessions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (int(user_id), int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_recent_company_logs(user_id: int = 1, db_path: Path | str = DB_PATH, limit: int = 10) -> list[dict[str, Any]]:
    """Fetch recent company intelligence lookups for the active user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM company_research_logs WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (int(user_id), int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]


def upsert_challenge(
    challenge_key: str,
    title: str,
    description: str,
    category: str,
    target_score: float = 7.5,
    status: str = "active",
    progress_note: str = "",
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> None:
    """Create or update a user-scoped improvement challenge."""
    now = _utc_now_iso()
    completed_at = now if status == "completed" else None
    scoped_key = f"u{int(user_id)}_{challenge_key}"
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO improvement_challenges (
                user_id, challenge_key, title, description, category, target_score,
                status, progress_note, created_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(challenge_key) DO UPDATE SET
                title = excluded.title,
                description = excluded.description,
                target_score = excluded.target_score,
                status = CASE
                    WHEN improvement_challenges.status = 'completed' THEN 'completed'
                    ELSE excluded.status
                END,
                progress_note = excluded.progress_note,
                completed_at = COALESCE(improvement_challenges.completed_at, excluded.completed_at)
            """,
            (int(user_id), scoped_key, title, description, category, float(target_score), status, progress_note, now, completed_at),
        )


def fetch_challenges(user_id: int = 1, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Fetch improvement challenges for the active user ordered active first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM improvement_challenges WHERE user_id = ? ORDER BY CASE WHEN status='active' THEN 0 ELSE 1 END, id DESC",
            (int(user_id),),
        ).fetchall()
        return [dict(r) for r in rows]


def set_challenge_status(challenge_id: int, status: str, user_id: int | None = None, db_path: Path | str = DB_PATH) -> None:
    """Manually mark a challenge active or completed (optionally checking ownership)."""
    completed_at = _utc_now_iso() if status == "completed" else None
    with get_connection(db_path) as conn:
        if user_id is not None:
            conn.execute(
                "UPDATE improvement_challenges SET status = ?, completed_at = ? WHERE id = ? AND user_id = ?",
                (status, completed_at, int(challenge_id), int(user_id)),
            )
        else:
            conn.execute(
                "UPDATE improvement_challenges SET status = ?, completed_at = ? WHERE id = ?",
                (status, completed_at, int(challenge_id)),
            )


def set_learning_module_status(
    module_key: str,
    status: str,
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> None:
    """Persist completion state for a personalized learning path module."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO learning_progress (user_id, module_key, status, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, module_key) DO UPDATE SET
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (int(user_id), module_key, status, _utc_now_iso()),
        )


def fetch_learning_progress(user_id: int = 1, db_path: Path | str = DB_PATH) -> dict[str, str]:
    """Return mapping of module_key -> status for the active user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT module_key, status FROM learning_progress WHERE user_id = ?",
            (int(user_id),),
        ).fetchall()
        return {r["module_key"]: r["status"] for r in rows}


def save_daily_challenge_attempt(
    challenge_date: str,
    challenge_key: str,
    title: str,
    difficulty: str,
    prompt: str,
    response_text: str,
    score: float,
    feedback_summary: str,
    mode: str,
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> int:
    """Record a completed Daily Communication Challenge attempt in SQLite."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO daily_challenges_log (
                user_id, challenge_date, challenge_key, title, difficulty,
                prompt, response_text, score, feedback_summary, mode, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                challenge_date,
                challenge_key,
                title,
                difficulty,
                prompt,
                response_text,
                round(float(score), 1),
                feedback_summary,
                mode,
                _utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def fetch_daily_challenges(user_id: int = 1, limit: int = 30, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Fetch recent Daily Challenge completions for the active user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM daily_challenges_log WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (int(user_id), int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]


def clear_sample_data(user_id: int = 1, db_path: Path | str = DB_PATH) -> None:
    """Delete only seeded sample sessions for the active user while preserving real history."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM negotiation_sessions WHERE is_sample = 1 AND user_id = ?", (int(user_id),))
        conn.execute("DELETE FROM interview_sessions WHERE is_sample = 1 AND user_id = ?", (int(user_id),))


def reset_all_data(user_id: int = 1, db_path: Path | str = DB_PATH, reseed_sample: bool = False) -> None:
    """Wipe interview, negotiation, challenge, learning, and research history ONLY for the specified user."""
    uid = int(user_id)
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM interview_qa WHERE session_id IN (SELECT id FROM interview_sessions WHERE user_id = ?)",
            (uid,),
        )
        conn.execute("DELETE FROM negotiation_sessions WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM interview_sessions WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM company_research_logs WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM improvement_challenges WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM learning_progress WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM daily_challenges_log WHERE user_id = ?", (uid,))
    if reseed_sample and uid == 1:
        seed_sample_data(db_path)


def delete_user_account(user_id: int, db_path: Path | str = DB_PATH) -> tuple[bool, str]:
    """Delete a non-demo user account and all its associated records cleanly."""
    uid = int(user_id)
    if uid == 1:
        return False, "The default Demo account cannot be deleted (you can reset its history instead)."
    reset_all_data(user_id=uid, db_path=db_path, reseed_sample=False)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    return True, "Account and all associated personal data deleted."


def export_user_backup_json(user_id: int = 1, db_path: Path | str = DB_PATH) -> str:
    """Export ONLY the specified user's profile and history (never password hashes) as JSON."""
    uid = int(user_id)
    profile = get_user_profile(user_id=uid, db_path=db_path)
    sessions = fetch_interview_sessions(user_id=uid, db_path=db_path, limit=1000)
    qa_rows = fetch_all_qa(user_id=uid, db_path=db_path)
    negotiations = fetch_negotiation_sessions(user_id=uid, db_path=db_path, limit=1000)
    learning = fetch_learning_progress(user_id=uid, db_path=db_path)
    daily = fetch_daily_challenges(user_id=uid, limit=1000, db_path=db_path)
    payload = {
        "schema_version": 1,
        "exported_at": _utc_now_iso(),
        "profile": {
            "name": profile.get("name"),
            "target_role": profile.get("target_role"),
            "experience_level": profile.get("experience_level"),
            "current_salary_lpa": profile.get("current_salary_lpa"),
            "expected_salary_lpa": profile.get("expected_salary_lpa"),
        },
        "interview_sessions": sessions,
        "interview_qa": qa_rows,
        "negotiation_sessions": negotiations,
        "learning_progress": learning,
        "daily_challenges": daily,
    }
    return json.dumps(payload, indent=2)


def import_user_backup_json(raw_json: str, user_id: int = 1, db_path: Path | str = DB_PATH) -> tuple[bool, str]:
    """Validate and restore a JSON backup strictly into the active user's account."""
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError:
        return False, "Invalid JSON backup file."
    if not isinstance(payload, dict) or "interview_sessions" not in payload:
        return False, "Unrecognized backup format (missing interview_sessions)."

    uid = int(user_id)
    prof = payload.get("profile")
    if isinstance(prof, dict):
        save_user_profile(
            name=str(prof.get("name") or "Candidate")[:80],
            target_role=str(prof.get("target_role") or "Software Developer")[:100],
            experience_level=str(prof.get("experience_level") or "Fresher"),
            current_salary_lpa=float(prof.get("current_salary_lpa") or 0.0),
            expected_salary_lpa=float(prof.get("expected_salary_lpa") or 6.5),
            user_id=uid,
            db_path=db_path,
        )

    old_to_new_sid: dict[int, int] = {}
    restored_sessions = 0
    for s in payload.get("interview_sessions") or []:
        if not isinstance(s, dict):
            continue
        new_sid = create_interview_session(
            session_type=str(s.get("session_type", "mock")),
            category=str(s.get("category", "Technical")),
            company=str(s.get("company", "Practice")),
            role=str(s.get("role", "Developer")),
            experience_level=str(s.get("experience_level", "Fresher")),
            personality=str(s.get("personality", "Friendly interviewer")),
            overall_score=float(s.get("overall_score", 0.0)),
            duration_minutes=int(s.get("duration_minutes", 15)),
            summary=str(s.get("summary", "")),
            created_at=s.get("created_at"),
            is_sample=int(s.get("is_sample", 0)),
            ai_mode=str(s.get("ai_mode", "Demo Mode (Offline)")),
            user_id=uid,
            db_path=db_path,
        )
        if "id" in s:
            old_to_new_sid[int(s["id"])] = new_sid
        restored_sessions += 1

    for q in payload.get("interview_qa") or []:
        if not isinstance(q, dict):
            continue
        mapped_sid = old_to_new_sid.get(int(q.get("session_id", -1)))
        if mapped_sid is None:
            continue
        add_interview_qa(
            session_id=mapped_sid,
            question_number=int(q.get("question_number", 1)),
            topic=str(q.get("topic", "General")),
            question_text=str(q.get("question_text", "")),
            answer_text=str(q.get("answer_text", "")),
            evaluation={
                "overall_score": q.get("score", 0.0),
                "technical_correctness": q.get("technical_score", 0.0),
                "communication_skills": q.get("communication_score", 0.0),
                "answer_structure": q.get("structure_score", 0.0),
                "relevance": q.get("relevance_score", 0.0),
                "confidence_indicators": q.get("confidence_score", 0.0),
                "problem_solving": q.get("problem_solving_score", 0.0),
                "clarity": q.get("clarity_score", 0.0),
                "active_listening": q.get("active_listening_score", 0.0),
                "persuasion": q.get("persuasion_score", 0.0),
                "professionalism": q.get("professionalism_score", 7.5),
                "mode": q.get("evaluation_mode", "Demo Mode (Offline)"),
                "strengths": json.loads(q.get("strengths") or "[]") if isinstance(q.get("strengths"), str) else q.get("strengths", []),
                "weaknesses": json.loads(q.get("weaknesses") or "[]") if isinstance(q.get("weaknesses"), str) else q.get("weaknesses", []),
                "improved_sample_answer": q.get("improved_answer", ""),
                "recommendations": json.loads(q.get("recommendations") or "[]") if isinstance(q.get("recommendations"), str) else q.get("recommendations", []),
            },
            created_at=q.get("created_at"),
            db_path=db_path,
        )

    for mk, st_val in (payload.get("learning_progress") or {}).items():
        set_learning_module_status(str(mk), str(st_val), user_id=uid, db_path=db_path)

    restored_negs = 0
    with get_connection(db_path) as conn:
        for neg in payload.get("negotiation_sessions") or []:
            if not isinstance(neg, dict):
                continue
            transcript_val = neg.get("transcript")
            if transcript_val is None and isinstance(neg.get("transcript_json"), str):
                try:
                    transcript_val = json.loads(neg["transcript_json"])
                except json.JSONDecodeError:
                    transcript_val = []
            raw_old_sid = neg.get("session_id")
            mapped_sid = old_to_new_sid.get(int(raw_old_sid)) if raw_old_sid is not None else None
            if mapped_sid is None:
                # Fallback if backup only contains negotiation rows without mirrored interview_sessions
                mapped_sid = create_interview_session(
                    session_type="negotiation",
                    category="Negotiation",
                    company=str(neg.get("company", "Practice")),
                    role=str(neg.get("role", "Software Developer")),
                    experience_level=str(neg.get("experience_level", "Fresher")),
                    personality=f"{neg.get('persona', 'Collaborative HR Partner')} ({neg.get('scenario_type', 'New Job Offer Negotiation')})",
                    overall_score=float(neg.get("overall_score", 7.0)),
                    duration_minutes=10,
                    summary=str(neg.get("feedback_summary", "")),
                    created_at=neg.get("created_at"),
                    is_sample=int(neg.get("is_sample", 0)),
                    ai_mode=str(neg.get("evaluation_mode") or "Demo Mode (Offline)"),
                    user_id=uid,
                    db_path=db_path,
                )
            conn.execute(
                """
                INSERT INTO negotiation_sessions (
                    user_id, session_id, company, role, experience_level, persona,
                    scenario_type, evaluation_mode,
                    current_salary_lpa, expected_salary_lpa, initial_offer_lpa, final_offer_lpa,
                    confidence_score, communication_score, strategy_score,
                    justification_score, counteroffer_score, overall_score,
                    feedback_summary, transcript_json, created_at, is_sample
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    mapped_sid,
                    str(neg.get("company", "Practice")),
                    str(neg.get("role", "Software Developer")),
                    str(neg.get("experience_level", "Fresher")),
                    str(neg.get("persona", "Collaborative HR Partner")),
                    str(neg.get("scenario_type", "New Job Offer Negotiation")),
                    str(neg.get("evaluation_mode") or "Demo Mode (Offline)"),
                    float(neg.get("current_salary_lpa", 0.0)),
                    float(neg.get("expected_salary_lpa", 6.5)),
                    float(neg.get("initial_offer_lpa", 5.5)),
                    float(neg.get("final_offer_lpa", 6.0)),
                    float(neg.get("confidence_score", 7.0)),
                    float(neg.get("communication_score", 7.0)),
                    float(neg.get("strategy_score", 7.0)),
                    float(neg.get("justification_score", 7.0)),
                    float(neg.get("counteroffer_score", 7.0)),
                    float(neg.get("overall_score", 7.0)),
                    str(neg.get("feedback_summary", "")),
                    json.dumps(transcript_val or []),
                    str(neg.get("created_at") or _utc_now_iso()),
                    int(neg.get("is_sample", 0)),
                ),
            )
            restored_negs += 1

    restored_daily = 0
    with get_connection(db_path) as conn:
        for dc in payload.get("daily_challenges") or []:
            if not isinstance(dc, dict):
                continue
            conn.execute(
                """
                INSERT INTO daily_challenges_log (
                    user_id, challenge_date, challenge_key, title, difficulty,
                    prompt, response_text, score, feedback_summary, mode, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    str(dc.get("challenge_date", _utc_now_iso()[:10])),
                    str(dc.get("challenge_key", "restored_challenge")),
                    str(dc.get("title", "Daily Challenge")),
                    str(dc.get("difficulty", "Medium")),
                    str(dc.get("prompt", "")),
                    str(dc.get("response_text", "")),
                    round(float(dc.get("score", 7.0)), 1),
                    str(dc.get("feedback_summary", "")),
                    str(dc.get("mode", "Demo Mode (Offline)")),
                    str(dc.get("created_at", _utc_now_iso())),
                ),
            )
            restored_daily += 1

    return True, (
        f"Restored {restored_sessions} interview session(s), "
        f"{restored_negs} negotiation(s), and {restored_daily} daily challenge(s) into your account!"
    )


def export_user_sessions_csv(user_id: int = 1, db_path: Path | str = DB_PATH) -> str:
    """Export the active user's session history as CSV text."""
    import pandas as pd

    sessions = fetch_interview_sessions(user_id=int(user_id), db_path=db_path, limit=1000)
    if not sessions:
        return "id,session_type,category,company,role,experience_level,overall_score,ai_mode,created_at,summary\n"
    df = pd.DataFrame(sessions)
    cols = [c for c in ["id", "session_type", "category", "company", "role", "experience_level", "overall_score", "ai_mode", "created_at", "summary"] if c in df.columns]
    return df[cols].to_csv(index=False)


def check_db_integrity(db_path: Path | str = DB_PATH) -> dict[str, Any]:
    """Run SQLite PRAGMA integrity_check and foreign_key_check plus table counts."""
    with get_connection(db_path) as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        counts = {
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "interview_sessions": conn.execute("SELECT COUNT(*) FROM interview_sessions").fetchone()[0],
            "interview_qa": conn.execute("SELECT COUNT(*) FROM interview_qa").fetchone()[0],
            "negotiation_sessions": conn.execute("SELECT COUNT(*) FROM negotiation_sessions").fetchone()[0],
            "learning_progress": conn.execute("SELECT COUNT(*) FROM learning_progress").fetchone()[0],
            "daily_challenges_log": conn.execute("SELECT COUNT(*) FROM daily_challenges_log").fetchone()[0],
        }
    return {
        "ok": (integrity == "ok" and len(fk_violations) == 0),
        "integrity_check": integrity,
        "foreign_key_violations": len(fk_violations),
        "table_counts": counts,
    }


def seed_sample_data(db_path: Path | str = DB_PATH) -> None:
    """Populate realistic sample sessions across recent weeks for demonstration."""
    now = datetime.now()

    sample_interviews = [
        {
            "days_ago": 35,
            "session_type": "mock",
            "category": "Technical",
            "company": "TCS",
            "role": "Software Engineer (Fresher)",
            "experience_level": "Fresher",
            "personality": "Technical interviewer",
            "overall_score": 6.4,
            "duration_minutes": 20,
            "summary": "Good Python basics; needs stronger time-complexity analysis.",
            "qa": [
                (
                    "Data Structures & Algorithms",
                    "Explain the difference between a list and a tuple in Python, and when you would choose each.",
                    "A list is mutable and uses square brackets while a tuple is immutable and uses parentheses. I use tuples when data should not change.",
                    6.5,
                    7.0,
                    6.5,
                    6.0,
                    7.0,
                    6.0,
                ),
                (
                    "SQL & Databases",
                    "What is the difference between INNER JOIN and LEFT JOIN in SQL?",
                    "INNER JOIN returns matching rows from both tables. LEFT JOIN returns all rows from the left table and matched rows from the right.",
                    6.3,
                    6.5,
                    6.0,
                    6.0,
                    6.8,
                    6.2,
                ),
            ],
        },
        {
            "days_ago": 24,
            "session_type": "mock",
            "category": "HR",
            "company": "Infosys",
            "role": "Systems Engineer",
            "experience_level": "Fresher",
            "personality": "HR interviewer",
            "overall_score": 7.3,
            "duration_minutes": 15,
            "summary": "Clear career goals; add concrete project outcomes.",
            "qa": [
                (
                    "Career Motivation",
                    "Why do you want to start your engineering career with our company?",
                    "I admire the structured training programs and large-scale enterprise projects, and I want to apply my Python and SQL skills.",
                    7.3,
                    7.0,
                    7.8,
                    7.2,
                    7.5,
                    7.0,
                ),
            ],
        },
        {
            "days_ago": 14,
            "session_type": "mock",
            "category": "Behavioral",
            "company": "Zoho",
            "role": "Member Technical Staff",
            "experience_level": "1–3 years",
            "personality": "Experienced senior interviewer",
            "overall_score": 7.8,
            "duration_minutes": 25,
            "summary": "Strong STAR storytelling; quantify production impact more clearly.",
            "qa": [
                (
                    "Conflict Resolution & Ownership",
                    "Tell me about a time you disagreed with a teammate on a technical approach.",
                    "We disagreed on caching vs indexing for slow queries. I benchmarked both on staging data, showed query latency dropped by 45%, and we aligned.",
                    7.8,
                    8.0,
                    7.8,
                    8.0,
                    8.0,
                    7.4,
                ),
            ],
        },
        {
            "days_ago": 7,
            "session_type": "quick",
            "category": "Mixed",
            "company": "Flipkart",
            "role": "Backend Developer",
            "experience_level": "1–3 years",
            "personality": "Experienced senior interviewer",
            "overall_score": 8.1,
            "duration_minutes": 25,
            "summary": "Great quick-prep pacing across APIs, STAR example, and compensation framing.",
            "qa": [
                (
                    "REST APIs & System Design",
                    "How would you prevent duplicate order creation if a client retries a payment API request?",
                    "I would use an idempotency key sent by the client in headers, store it with a unique constraint in Redis or Postgres, and return the cached outcome on retries.",
                    8.4,
                    8.6,
                    8.2,
                    8.4,
                    8.5,
                    8.3,
                ),
                (
                    "System Reliability",
                    "How do you investigate sudden latency spikes in a microservice?",
                    "First check error rates, p95/p99 traces, DB slow queries, connection pool saturation, and recent deployments.",
                    7.8,
                    8.0,
                    7.6,
                    7.7,
                    8.0,
                    7.7,
                ),
            ],
        },
        {
            "days_ago": 2,
            "session_type": "mock",
            "category": "Technical",
            "company": "Razorpay",
            "role": "Python Backend Engineer",
            "experience_level": "1–3 years",
            "personality": "Strict interviewer",
            "overall_score": 8.5,
            "duration_minutes": 20,
            "summary": "Crisp explanation of concurrency and database indexing trade-offs.",
            "qa": [
                (
                    "System Design & Concurrency",
                    "When would you choose asyncio vs multiprocessing in Python?",
                    "Asyncio fits I/O-bound workloads like HTTP calls and DB queries because of single-threaded event loops, while multiprocessing bypasses the GIL for CPU-bound tasks.",
                    8.5,
                    8.8,
                    8.4,
                    8.4,
                    8.7,
                    8.2,
                ),
            ],
        },
    ]

    for item in sample_interviews:
        ts = (now - timedelta(days=item["days_ago"])).strftime("%Y-%m-%d %H:%M:%S")
        sid = create_interview_session(
            session_type=item["session_type"],
            category=item["category"],
            company=item["company"],
            role=item["role"],
            experience_level=item["experience_level"],
            personality=item["personality"],
            overall_score=item["overall_score"],
            duration_minutes=item["duration_minutes"],
            summary=item["summary"],
            created_at=ts,
            is_sample=1,
            db_path=db_path,
        )
        for idx, qa in enumerate(item["qa"], start=1):
            topic, q_txt, a_txt, score, tech, comm, struct, rel, conf = qa
            add_interview_qa(
                session_id=sid,
                question_number=idx,
                topic=topic,
                question_text=q_txt,
                answer_text=a_txt,
                evaluation={
                    "overall_score": score,
                    "technical_correctness": tech,
                    "communication_skills": comm,
                    "answer_structure": struct,
                    "relevance": rel,
                    "confidence_indicators": conf,
                    "strengths": ["Clear core explanation", "Relevant example"],
                    "weaknesses": ["Could include edge cases or metrics"],
                    "improved_sample_answer": a_txt,
                    "recommendations": ["Add measurable outcomes and trade-offs."],
                },
                created_at=ts,
                db_path=db_path,
            )

    # Seed two sample negotiation sessions
    save_negotiation_session(
        company="FinTech Labs",
        role="Software Developer",
        experience_level="1–3 years",
        persona="Budget-Conscious Recruiter",
        current_salary_lpa=7.5,
        expected_salary_lpa=11.0,
        initial_offer_lpa=9.2,
        final_offer_lpa=10.4,
        scores={
            "confidence": 7.6,
            "communication": 8.0,
            "strategy": 7.4,
            "justification": 7.8,
            "counteroffer_handling": 7.5,
            "overall_score": 7.7,
        },
        feedback_summary="Anchored constructively with project impact and recovered +1.2 LPA over initial offer.",
        transcript=[
            {"role": "recruiter", "content": "We are excited to extend an initial offer of 9.2 LPA CTC."},
            {"role": "candidate", "content": "Thank you! Based on my backend ownership and market range, I am targeting 11.0 LPA."},
            {"role": "recruiter", "content": "Our band is tight, but we can stretch to 10.4 LPA including a performance bonus."},
        ],
        created_at=(now - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"),
        is_sample=1,
        db_path=db_path,
    )
    save_negotiation_session(
        company="CloudScale India",
        role="Associate Software Engineer",
        experience_level="Fresher",
        persona="Collaborative HR Partner",
        current_salary_lpa=0.0,
        expected_salary_lpa=6.5,
        initial_offer_lpa=5.2,
        final_offer_lpa=5.8,
        scores={
            "confidence": 7.1,
            "communication": 7.5,
            "strategy": 6.9,
            "justification": 6.8,
            "counteroffer_handling": 7.0,
            "overall_score": 7.1,
        },
        feedback_summary="Polite tone; strengthen fresher negotiation by highlighting internship deliverables and joining bonus flexibility.",
        transcript=[
            {"role": "recruiter", "content": "For campus hires, our standard package starts at 5.2 LPA."},
            {"role": "candidate", "content": "I appreciate the offer. Given my 6-month internship in Python APIs, is there room around 6.0-6.5 LPA?"},
            {"role": "recruiter", "content": "We can revise to 5.8 LPA with a relocation allowance."},
        ],
        created_at=(now - timedelta(days=19)).strftime("%Y-%m-%d %H:%M:%S"),
        is_sample=1,
        db_path=db_path,
    )
