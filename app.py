"""Main Streamlit entrypoint for AI Negotiation Coach with user account isolation and Dual AI navigation."""

from __future__ import annotations

from pathlib import Path
import streamlit as st

from config import APP_SUBTITLE, APP_TITLE, EXPERIENCE_LEVELS
from database.db import authenticate_user, get_user_profile, init_db, register_user
from utils.ui_helpers import (
    APP_THEMES,
    clear_user_transient_state,
    get_active_ai_client,
    inject_custom_css,
    render_mode_badge,
)

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.svg"

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🎯",
    layout="wide",
    initial_sidebar_state="auto",
)

# Initialize SQLite database safely (preserving existing data)
init_db(seed_if_empty=True)
inject_custom_css()

# Default to Demo Account (id=1) for zero-friction local demos unless user logged out
if "auth_user_id" not in st.session_state:
    st.session_state["auth_user_id"] = 1

if st.session_state["auth_user_id"] is None:
    st.markdown(
        f"""
        <div class="hero-banner">
            <h2>🎯 {APP_TITLE}</h2>
            <p class="hero-sub">Sign in or create a private local account to keep your interview & negotiation progress isolated.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    tab_login, tab_register = st.tabs(["🔑 Sign In", "🆕 Create Private Account"])
    with tab_login:
        with st.form("login_form"):
            l_user = st.text_input("Username", placeholder="e.g., demo or your_username")
            l_pass = st.text_input("Password", type="password", placeholder="Demo password: demo123")
            c_sub, c_demo = st.columns(2)
            with c_sub:
                do_login = st.form_submit_button("Sign In", type="primary", width="stretch")
            with c_demo:
                do_demo = st.form_submit_button("Continue as Demo User", width="stretch")
        if do_demo:
            clear_user_transient_state()
            st.session_state["auth_user_id"] = 1
            st.rerun()
        if do_login:
            ok, msg, user_obj = authenticate_user(l_user, l_pass)
            if ok and user_obj:
                clear_user_transient_state()
                st.session_state["auth_user_id"] = int(user_obj["id"])
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    with tab_register:
        with st.form("register_form"):
            r_name = st.text_input("Full Name", placeholder="Priya Nair")
            r_user = st.text_input("Choose Username (3-30 chars)", placeholder="priya_dev")
            r_pass = st.text_input("Choose Password (min 6 chars)", type="password")
            r_role = st.text_input("Target Role", value="Software Developer")
            r_exp = st.selectbox("Experience Level", EXPERIENCE_LEVELS)
            do_reg = st.form_submit_button("Create Account & Sign In", type="primary", width="stretch")
        if do_reg:
            ok, msg, new_uid = register_user(r_user, r_pass, r_name, r_role, r_exp)
            if ok and new_uid:
                clear_user_transient_state()
                st.session_state["auth_user_id"] = int(new_uid)
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
    st.stop()

active_uid = int(st.session_state["auth_user_id"])

# Define multipage navigation (all 7 pages preserved)
dashboard_page = st.Page("pages/dashboard.py", title="Home Dashboard", icon="🏠", default=True)
mock_page = st.Page("pages/mock_interview.py", title="AI Mock Interview", icon="🎤")
quick_page = st.Page("pages/quick_interview.py", title="Quick Interview Mode", icon="⚡")
company_page = st.Page("pages/company_intelligence.py", title="Company Intelligence", icon="🏢")
negotiation_page = st.Page("pages/negotiation_simulator.py", title="Salary Negotiation", icon="💼")
analytics_page = st.Page("pages/performance.py", title="Performance Analytics", icon="📊")
settings_page = st.Page("pages/settings.py", title="Settings", icon="⚙️")

pg = st.navigation(
    {
        "Overview": [dashboard_page],
        "Practice Studio": [mock_page, quick_page, negotiation_page],
        "Research & Analytics": [company_page, analytics_page],
        "Configuration": [settings_page],
    }
)

with st.sidebar:
    if LOGO_PATH.exists():
        c_logo, c_title = st.columns([1, 3])
        with c_logo:
            st.image(str(LOGO_PATH), width=52)
        with c_title:
            st.markdown(f"### {APP_TITLE}")
            st.caption(APP_SUBTITLE)
    else:
        st.markdown(f"### 🎯 {APP_TITLE}")
        st.caption(APP_SUBTITLE)
    render_mode_badge(get_active_ai_client())
    theme_options = list(APP_THEMES.keys())
    cur_theme = st.session_state.get("ui_theme", theme_options[0])
    chosen_theme = st.selectbox(
        "🎨 Theme",
        theme_options,
        index=theme_options.index(cur_theme) if cur_theme in theme_options else 0,
        key="sidebar_theme_select",
    )
    if chosen_theme != cur_theme:
        st.session_state["ui_theme"] = chosen_theme
        st.rerun()
    st.divider()
    profile = get_user_profile(user_id=active_uid)
    acct_badge = "Demo Account" if profile.get("is_demo_account") else f"@{profile.get('username', 'user')}"
    st.markdown(f"**Candidate:** {profile['name']} (`{acct_badge}`)")
    st.caption(f"Target: {profile['target_role']} ({profile['experience_level']})")
    active_lang = st.session_state.get("coaching_language", "English")
    if active_lang and active_lang != "English":
        st.caption(f"🌐 Language: **{active_lang}** (AI-assisted)")
    if st.button("Sign Out / Switch Account", width="stretch"):
        clear_user_transient_state()
        st.session_state["auth_user_id"] = None
        st.rerun()
    if not get_active_ai_client().live_enabled:
        st.info(
            "Running in **Offline Demo Mode**. Switch to **Live Gemini AI** in **Settings** once you add an API key.",
            icon="💡",
        )

pg.run()
