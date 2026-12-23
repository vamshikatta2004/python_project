"""Central configuration for AI Negotiation Coach."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "coach.db"
ENV_PATH = BASE_DIR / ".env"

# Load environment variables from .env if present (never hardcode secrets here).
load_dotenv(dotenv_path=ENV_PATH, override=False)

APP_TITLE = "AI Negotiation Coach"
APP_SUBTITLE = "Interview Prep & Salary Negotiation Studio"
SUPPORTED_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
]
DEPRECATED_MODEL_PREFIXES = ("gemini-2.5-", "gemini-2.0-", "gemini-1.5-", "gemini-1.0-")


def normalize_gemini_model(model_name: str | None) -> str:
    """Return a current supported Gemini model ID, upgrading deprecated 1.x/2.x IDs."""
    cleaned = (model_name or "").strip()
    if not cleaned:
        return "gemini-3.5-flash-lite"
    lower = cleaned.lower()
    if any(lower.startswith(prefix) for prefix in DEPRECATED_MODEL_PREFIXES):
        return "gemini-4-hydrogen" if "pro" in lower else "gemini-3.5-flash-lite"
    if lower == "gemini-4-argon":
        return "gemini-4-hydrogen"
    return cleaned


DEFAULT_GEMINI_MODEL = normalize_gemini_model(os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
DEFAULT_API_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "25") or "25")
DEFAULT_MAX_API_CALLS = int(os.getenv("GEMINI_MAX_CALLS_PER_SESSION", "60") or "60")

INTERVIEW_CATEGORIES = ["Technical", "HR", "Behavioral", "Situational"]

DIFFICULTY_LEVELS = ["Easy", "Medium", "Hard"]

EXPERIENCE_LEVELS = [
    "Fresher",
    "1–3 years",
    "3–5 years",
    "5+ years",
]

INTERVIEWER_PERSONALITIES = {
    "Friendly interviewer": {
        "short": "Supportive, warm, and encouraging",
        "tone": "Warm, reassuring, and conversational. Gently guides candidates when stuck.",
        "style": "Encourages structured thinking and acknowledges effort before probing deeper.",
    },
    "Strict interviewer": {
        "short": "Direct, high-bar, and detail-oriented",
        "tone": "Formal, concise, and uncompromising on precision and edge cases.",
        "style": "Challenges vague statements immediately and expects concrete examples.",
    },
    "Technical interviewer": {
        "short": "Deep-dive engineering and problem solving",
        "tone": "Analytical, curious, and focused on fundamentals, trade-offs, and complexity.",
        "style": "Asks follow-ups on time/space complexity, debugging, architecture, and real code.",
    },
    "HR interviewer": {
        "short": "Culture fit, career goals, and values",
        "tone": "People-focused, empathetic, yet observant of professionalism and consistency.",
        "style": "Explores motivation, teamwork, adaptability, relocation/notice period, and expectations.",
    },
    "Stress interviewer": {
        "short": "Fast-paced pressure and pushback testing",
        "tone": "Skeptical, challenging, and urgent (while remaining professional and respectful).",
        "style": "Tests composure under tight constraints, ambiguous prompts, and pointed follow-ups.",
    },
    "Experienced senior interviewer": {
        "short": "System-level ownership and judgment",
        "tone": "Pragmatic, insightful, and mentoring yet rigorous on ownership and impact.",
        "style": "Looks for trade-off awareness, production readiness, and leadership maturity.",
    },
}

RECRUITER_PERSONAS = {
    "Collaborative HR Partner": {
        "description": "Friendly and transparent, tries to find a win-win package within band.",
        "flexibility": 0.75,
        "tone": "Constructive and open to total compensation discussion (base + bonus + perks).",
    },
    "Budget-Conscious Recruiter": {
        "description": "Cites strict salary bands and budget freezes; tests your justification.",
        "flexibility": 0.45,
        "tone": "Polite but firm on constraints; pushes back on hikes above 25-30%.",
    },
    "Tough Compensation Lead": {
        "description": "Data-driven, anchors low, questions competing offers and market benchmarks.",
        "flexibility": 0.55,
        "tone": "Analytical and skeptical; rewards clear value metrics and calm counteroffers.",
    },
    "Startup Founder / Hiring Manager": {
        "description": "Cash-conscious early/growth-stage leader who trades lower fixed pay for ownership, ESOPs, and faster reviews.",
        "flexibility": 0.65,
        "tone": "Direct, mission-driven, values builder mindset and creative total-comp structures.",
    },
}

NEGOTIATION_SCENARIOS = {
    "New Job Offer Negotiation": {
        "mode": "compensation",
        "description": "Negotiate an initial job offer CTC closer to your market target.",
        "focus": "Anchoring, justifying value, and bridging fixed/variable pay.",
    },
    "Annual Appraisal / Salary Raise": {
        "mode": "compensation",
        "description": "Discuss a merit hike or promotion raise with your manager or HR.",
        "focus": "Quantifying past-year deliverables, scope expansion, and market parity.",
    },
    "Competing Offer Discussion": {
        "mode": "compensation",
        "description": "Leverage another offer respectfully without sounding adversarial.",
        "focus": "Stating genuine interest while requesting an aligned compensation match.",
    },
    "Joining Bonus & Relocation Package": {
        "mode": "compensation",
        "description": "Negotiate non-base perks when fixed CTC bands are strictly capped.",
        "focus": "Signing bonus, relocation reimbursement, WFH stipend, and 6-month review.",
    },
    "Workplace Conflict Resolution": {
        "mode": "workplace",
        "description": "De-escalate tension with a teammate or cross-functional peer over ownership or priorities.",
        "focus": "Empathy, active listening, shared goals, and neutral problem-solving.",
    },
    "Project Deadline Negotiation": {
        "mode": "workplace",
        "description": "Negotiate realistic delivery timelines or scope trade-offs with a demanding stakeholder.",
        "focus": "Risk transparency, scope slicing (MVP vs Phase 2), and quality protection.",
    },
    "Team Collaboration & Ownership": {
        "mode": "workplace",
        "description": "Align two teams with competing priorities on shared dependencies and handoffs.",
        "focus": "Win-win sequencing, clear SLAs, and collaborative accountability.",
    },
    "Professional Disagreement Resolution": {
        "mode": "workplace",
        "description": "Push back constructively on a senior lead's technical or product decision.",
        "focus": "Data-backed reasoning, respectful tone, and commit-after-alignment.",
    },
}

# Standard 25-minute Quick Interview breakdown (weights sum to 25).
QUICK_MODE_PHASES = [
    {"key": "briefing", "label": "Company & Role Briefing", "default_minutes": 2},
    {"key": "technical", "label": "Technical Questions", "default_minutes": 10},
    {"key": "hr_behavioral", "label": "HR & Behavioral Questions", "default_minutes": 5},
    {"key": "negotiation", "label": "Salary Negotiation Simulation", "default_minutes": 5},
    {"key": "feedback", "label": "Final Feedback", "default_minutes": 3},
]


AI_MODES = ["Offline Demo Mode", "Live Gemini AI"]

SUPPORTED_LANGUAGES = [
    "English",
    "Hindi (हिन्दी)",
    "Telugu (తెలుగు)",
    "Tamil (தமிழ்)",
    "Kannada (ಕನ್ನಡ)",
    "Malayalam (മലയാളം)",
]

USER_ROLES = ["student", "instructor", "admin"]


def get_api_key(override_key: str | None = None) -> str:
    """Return the active Gemini API key from session override or environment."""
    if override_key and override_key.strip():
        return override_key.strip()
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_configured_mode(override_key: str | None = None, force_demo: bool | None = None) -> str:
    """Return the user's selected Dual AI mode ('Offline Demo Mode' or 'Live Gemini AI')."""
    if force_demo is True:
        return "Offline Demo Mode"
    if force_demo is False:
        return "Live Gemini AI"
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    env_mode = os.getenv("AI_MODE", "").strip().lower()
    if env_mode in {"demo", "offline", "offline demo mode"}:
        return "Offline Demo Mode"
    if env_mode in {"live", "gemini", "live gemini ai"}:
        return "Live Gemini AI"
    env_demo = os.getenv("DEMO_MODE", "false").strip().lower() in {"1", "true", "yes"}
    if env_demo:
        return "Offline Demo Mode"
    return "Live Gemini AI" if get_api_key(override_key) else "Offline Demo Mode"


def is_demo_mode(override_key: str | None = None, force_demo: bool | None = None) -> bool:
    """Return True when the app should run in offline Demo Mode."""
    if get_configured_mode(override_key, force_demo) == "Offline Demo Mode":
        return True
    return not bool(get_api_key(override_key))


def get_max_api_calls(override_limit: int | None = None) -> int:
    """Return the configured per-session live API call limit for cost/quota protection."""
    if override_limit is not None and int(override_limit) >= 1:
        return int(override_limit)
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    raw = os.getenv("GEMINI_MAX_CALLS_PER_SESSION", str(DEFAULT_MAX_API_CALLS)).strip()
    try:
        return max(1, min(200, int(raw)))
    except ValueError:
        return DEFAULT_MAX_API_CALLS


def save_env_settings(
    api_key: str | None = None,
    model_name: str | None = None,
    demo_mode: bool | None = None,
    ai_mode: str | None = None,
    max_api_calls: int | None = None,
) -> None:
    """Persist configuration updates to the local .env file without exposing secrets."""
    existing: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            k, v = stripped.split("=", 1)
            existing[k.strip()] = v.strip()

    if api_key is not None:
        existing["GEMINI_API_KEY"] = api_key.strip()
        os.environ["GEMINI_API_KEY"] = api_key.strip()
    if model_name is not None and model_name.strip():
        normalized_model = normalize_gemini_model(model_name)
        existing["GEMINI_MODEL"] = normalized_model
        os.environ["GEMINI_MODEL"] = normalized_model
    if ai_mode is not None:
        normalized_demo = ai_mode == "Offline Demo Mode"
        demo_mode = normalized_demo
        existing["AI_MODE"] = "demo" if normalized_demo else "live"
        os.environ["AI_MODE"] = existing["AI_MODE"]
    if demo_mode is not None:
        val = "true" if demo_mode else "false"
        existing["DEMO_MODE"] = val
        os.environ["DEMO_MODE"] = val
        if "AI_MODE" not in existing or ai_mode is None:
            existing["AI_MODE"] = "demo" if demo_mode else "live"
            os.environ["AI_MODE"] = existing["AI_MODE"]
    if max_api_calls is not None:
        capped = str(max(1, min(200, int(max_api_calls))))
        existing["GEMINI_MAX_CALLS_PER_SESSION"] = capped
        os.environ["GEMINI_MAX_CALLS_PER_SESSION"] = capped

    lines = [
        "# Local environment configuration for AI Negotiation Coach",
        f"GEMINI_API_KEY={existing.get('GEMINI_API_KEY', '')}",
        f"GEMINI_MODEL={normalize_gemini_model(existing.get('GEMINI_MODEL', DEFAULT_GEMINI_MODEL))}",
        f"DEMO_MODE={existing.get('DEMO_MODE', 'false')}",
        f"AI_MODE={existing.get('AI_MODE', 'demo')}",
        f"GEMINI_TIMEOUT_SECONDS={existing.get('GEMINI_TIMEOUT_SECONDS', str(DEFAULT_API_TIMEOUT_SECONDS))}",
        f"GEMINI_MAX_CALLS_PER_SESSION={existing.get('GEMINI_MAX_CALLS_PER_SESSION', str(DEFAULT_MAX_API_CALLS))}",
    ]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
