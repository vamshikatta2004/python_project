"""Shared Streamlit styling, session AI client helper, and reusable UI components."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import DEFAULT_GEMINI_MODEL, get_configured_mode, is_demo_mode, normalize_gemini_model
from utils.ai_client import AIClient


APP_THEMES: dict[str, dict[str, str]] = {
    "Dark Navy (Default)": {
        "bg": "#0b1120",
        "sidebar": "#0f172a",
        "card": "#111827",
        "border": "#1e293b",
        "text": "#f1f5f9",
        "muted": "#94a3b8",
        "primary": "#38bdf8",
        "hero": "linear-gradient(135deg, #0f172a 0%, #1e3a8a 58%, #0f766e 100%)",
    },
    "Midnight Emerald": {
        "bg": "#071312",
        "sidebar": "#0b1d1b",
        "card": "#0f2422",
        "border": "#1c3d38",
        "text": "#ecfdf5",
        "muted": "#6ee7b7",
        "primary": "#10b981",
        "hero": "linear-gradient(135deg, #064e3b 0%, #0f766e 55%, #115e59 100%)",
    },
    "Royal Obsidian": {
        "bg": "#0d0b1a",
        "sidebar": "#131026",
        "card": "#1a1530",
        "border": "#2e2654",
        "text": "#f5f3ff",
        "muted": "#c4b5fd",
        "primary": "#a78bfa",
        "hero": "linear-gradient(135deg, #1e1b4b 0%, #4c1d95 55%, #0f766e 100%)",
    },
    "Classic Light": {
        "bg": "#f8fafc",
        "sidebar": "#f1f5f9",
        "card": "#ffffff",
        "border": "#cbd5e1",
        "text": "#0f172a",
        "muted": "#475569",
        "primary": "#2563eb",
        "hero": "linear-gradient(135deg, #1e3a8a 0%, #2563eb 55%, #0f766e 100%)",
    },
}


def inject_custom_css() -> None:
    """Apply clean, modern styling and runtime theme selection across all Streamlit pages."""
    theme_name = st.session_state.get("ui_theme", "Dark Navy (Default)")
    t = APP_THEMES.get(theme_name, APP_THEMES["Dark Navy (Default)"])
    is_light = theme_name == "Classic Light"
    metric_bg = "rgba(255, 255, 255, 0.9)" if is_light else "rgba(17, 24, 39, 0.72)"
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {t["bg"]};
            color: {t["text"]};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {t["sidebar"]};
            border-right: 1px solid {t["border"]};
        }}
        section[data-testid="stSidebar"] * {{
            color: {t["text"]};
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }}
        .hero-banner {{
            background: {t["hero"]};
            color: #f8fafc;
            padding: 1.5rem 1.75rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            border: 1px solid {t["primary"]}47;
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
        }}
        .hero-banner h1, .hero-banner h2, .hero-banner p {{
            color: #ffffff !important;
            margin: 0;
        }}
        .hero-sub {{
            opacity: 0.92;
            margin-top: 0.4rem !important;
            font-size: 0.98rem;
        }}
        .coach-card {{
            background: {t["card"]};
            border: 1px solid {t["border"]};
            color: {t["text"]};
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.85rem;
        }}
        .badge-live {{
            display: inline-block;
            background: rgba(16, 185, 129, 0.16);
            color: {"#047857" if is_light else "#6ee7b7"};
            font-weight: 600;
            font-size: 0.78rem;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            border: 1px solid rgba(52, 211, 153, 0.45);
        }}
        .badge-demo {{
            display: inline-block;
            background: rgba(245, 158, 11, 0.16);
            color: {"#b45309" if is_light else "#fcd34d"};
            font-weight: 600;
            font-size: 0.78rem;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            border: 1px solid rgba(251, 191, 36, 0.45);
        }}
        .badge-verified {{
            display: inline-block;
            background: rgba(56, 189, 248, 0.16);
            color: {"#0369a1" if is_light else "#7dd3fc"};
            font-weight: 600;
            font-size: 0.75rem;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.35);
        }}
        .badge-predicted {{
            display: inline-block;
            background: rgba(167, 139, 250, 0.16);
            color: {"#6d28d9" if is_light else "#ddd6fe"};
            font-weight: 600;
            font-size: 0.75rem;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            border: 1px solid rgba(167, 139, 250, 0.35);
        }}
        .phase-pill {{
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            border: 1px solid {t["border"]};
            background: {t["card"]};
            color: {t["text"]};
            text-align: center;
            font-size: 0.84rem;
        }}
        .phase-pill-active {{
            border: 2px solid {t["primary"]};
            background: {t["primary"]}26;
            font-weight: 600;
            color: {t["text"]};
        }}
        .phase-pill-done {{
            border: 1px solid #10b981;
            background: rgba(16, 185, 129, 0.15);
            color: {"#065f46" if is_light else "#a7f3d0"};
        }}
        div[data-testid="stMetric"] {{
            background: {metric_bg};
            border: 1px solid {t["border"]};
            border-radius: 10px;
            padding: 0.65rem 0.85rem;
        }}
        button:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible {{
            outline: 2px solid {t["primary"]} !important;
            outline-offset: 2px;
        }}
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-top: 1rem !important;
            }}
            .hero-banner {{
                padding: 1rem 1.1rem;
            }}
            .hero-banner h2 {{
                font-size: 1.25rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_active_ai_client() -> AIClient:
    """Return an AIClient reflecting Settings overrides, usage tracking, and response cache."""
    api_key = st.session_state.get("api_key_override")
    model = normalize_gemini_model(st.session_state.get("model_override") or DEFAULT_GEMINI_MODEL)
    force_demo = st.session_state.get("force_demo_mode")
    max_calls = st.session_state.get("max_api_calls_override")
    usage = st.session_state.setdefault(
        "api_usage_stats",
        {
            "calls_made": 0,
            "calls_attempted": 0,
            "calls_failed": 0,
            "cache_hits": 0,
            "calls_blocked_limit": 0,
            "prompt_tokens": 0,
            "response_tokens": 0,
            "total_tokens": 0,
        },
    )
    cache = st.session_state.setdefault("api_response_cache", {})
    return AIClient(
        api_key=api_key,
        model_name=model,
        force_demo=force_demo,
        max_calls=max_calls,
        usage_tracker=usage,
        response_cache=cache,
        language=str(st.session_state.get("coaching_language", "English")),
    )


def render_mode_badge(ai_client: AIClient | None = None) -> None:
    """Render a crisp Live Gemini vs Offline Demo Mode status pill."""
    client = ai_client or get_active_ai_client()
    configured = get_configured_mode(st.session_state.get("api_key_override"), st.session_state.get("force_demo_mode"))
    if client.live_enabled:
        used = client.usage.get("calls_made", 0)
        st.markdown(
            f'<span class="badge-live">Live Gemini AI ({client.model_name}) · {used}/{client.max_calls} calls</span>',
            unsafe_allow_html=True,
        )
    elif configured == "Live Gemini AI":
        st.markdown('<span class="badge-demo">Offline Demo Mode (Auto-Fallback: Missing Key)</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="badge-demo">Offline Demo Mode</span>', unsafe_allow_html=True)


def render_evaluation_card(evaluation: dict[str, Any], title: str = "AI Answer Evaluation") -> None:
    """Display a structured answer evaluation scorecard and communication analysis."""
    with st.container(border=True):
        top_left, top_right = st.columns([3, 1])
        with top_left:
            st.subheader(title)
            st.caption(f"Evaluator Mode: {evaluation.get('mode', 'Demo Mode (Offline)')}")
        with top_right:
            st.metric("Overall Score", f"{evaluation.get('overall_score', 0.0)} / 10")

        r1 = st.columns(4)
        r1[0].metric("Technical", f"{evaluation.get('technical_correctness', 0)}/10")
        r1[1].metric("Clarity", f"{evaluation.get('communication_clarity', evaluation.get('clarity', 0))}/10")
        r1[2].metric("Confidence*", f"{evaluation.get('confidence_indicators', 0)}/10")
        r1[3].metric("Active Listening", f"{evaluation.get('active_listening', evaluation.get('relevance', 0))}/10")

        r2 = st.columns(3)
        r2[0].metric("Persuasion", f"{evaluation.get('persuasion', evaluation.get('communication_skills', 0))}/10")
        r2[1].metric("Professionalism", f"{evaluation.get('professionalism', 8.0)}/10")
        r2[2].metric("Problem Solving", f"{evaluation.get('problem_solving', 0)}/10")

        st.caption(evaluation.get("confidence_note", ""))

        q_flag = evaluation.get("response_quality_flag", "adequate")
        q_reason = evaluation.get("response_quality_reason", "")
        if q_flag in {"incomplete", "unclear", "off_topic"} and q_reason:
            st.warning(f"**Response Diagnosis ({q_flag.replace('_', ' ').title()}):** {q_reason}")

        if evaluation.get("beginner_coaching_tip"):
            st.success(f"**Personalized Coaching Template:** {evaluation['beginner_coaching_tip']}")

        comm_meta = evaluation.get("communication_analysis") or {}
        if comm_meta:
            impact_label = "Yes" if comm_meta.get("has_quantified_impact") else "No"
            ai_insight = comm_meta.get("ai_communication_insight")
            extra = f"\n\n**AI Communication Note:** {ai_insight}" if ai_insight else ""
            st.info(
                f"**Communication Analysis:** {comm_meta.get('word_count', 0)} words · "
                f"{comm_meta.get('sentence_count', 0)} sentences · "
                f"Hedging phrases: {comm_meta.get('hedging_count', 0)} · "
                f"STAR signals: {comm_meta.get('star_signals', 0)} · "
                f"Quantified impact: {impact_label} — *{comm_meta.get('pacing_summary', '')}*{extra}"
            )

        col_s, col_w = st.columns(2)
        with col_s:
            st.markdown("**Strengths**")
            for item in evaluation.get("strengths", []):
                st.markdown(f"- {item}")
        with col_w:
            st.markdown("**Weaknesses / Gaps**")
            for item in evaluation.get("weaknesses", []):
                st.markdown(f"- {item}")

        if evaluation.get("improved_sample_answer"):
            with st.expander("View Improved Sample Answer", expanded=True):
                st.write(evaluation["improved_sample_answer"])

        if evaluation.get("recommendations"):
            st.markdown("**Specific Recommendations**")
            for rec in evaluation["recommendations"]:
                st.markdown(f"- {rec}")


def check_live_status_label() -> str:
    """Return human-readable mode string for sidebar."""
    api_key = st.session_state.get("api_key_override")
    force_demo = st.session_state.get("force_demo_mode")
    return "Offline Demo Mode" if is_demo_mode(api_key, force_demo) else "Live Gemini AI"


def record_ai_fallback_status(ai_client: AIClient) -> None:
    """Track the latest Gemini fallback error in session_state or clear on live success."""
    if ai_client.last_error:
        st.session_state["last_ai_fallback_error"] = ai_client.last_error
    elif ai_client.live_enabled:
        st.session_state.pop("last_ai_fallback_error", None)


def get_current_user_id() -> int:
    """Return the active signed-in user ID from session_state (defaults to Demo User id=1)."""
    uid = st.session_state.get("auth_user_id")
    return int(uid) if uid is not None else 1


def clear_user_transient_state() -> None:
    """Clear active practice/resume state on logout or account switch so no user data leaks."""
    for key in [
        "mock_state",
        "quick_state",
        "neg_state",
        "resume_data",
        "resume_analysis_result",
        "use_resume_for_mock",
        "last_assessment_result",
        "active_drill",
        "active_drill_eval",
        "last_daily_eval",
        "daily_challenge_offset",
        "dashboard_include_sample",
        "learning_advice_result",
        "api_response_cache",
        "api_usage_stats",
        "last_company_intel",
        "last_ai_fallback_error",
    ]:
        st.session_state.pop(key, None)


def render_ai_fallback_banner() -> None:
    """If Gemini recently failed and fell back to Demo Mode, show a clear notice + switch button."""
    err = st.session_state.get("last_ai_fallback_error")
    if not err:
        return
    with st.container(border=True):
        c1, c2 = st.columns([4, 1])
        with c1:
            st.warning(f"**Automatic Demo Mode Fallback:** {err}", icon="⚠️")
        with c2:
            if st.button("Switch to Offline Demo Mode", key="auto_switch_demo_btn", width="stretch"):
                st.session_state["force_demo_mode"] = True
                st.session_state.pop("last_ai_fallback_error", None)
                st.rerun()
