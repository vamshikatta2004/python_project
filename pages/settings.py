"""Page 7: Candidate Profile, Accounts, Dual AI Mode Selector, and Data Backup/Integrity Settings."""

from __future__ import annotations

import streamlit as st

from config import (
    AI_MODES,
    DEFAULT_GEMINI_MODEL,
    EXPERIENCE_LEVELS,
    SUPPORTED_GEMINI_MODELS,
    SUPPORTED_LANGUAGES,
    get_api_key,
    get_configured_mode,
    get_max_api_calls,
    normalize_gemini_model,
    save_env_settings,
)
from database.db import (
    check_db_integrity,
    clear_sample_data,
    delete_user_account,
    export_user_backup_json,
    export_user_sessions_csv,
    fetch_cohort_summary,
    get_user_profile,
    import_user_backup_json,
    reset_all_data,
    save_reminder_preferences,
    save_user_profile,
    seed_sample_data,
)
from utils.ai_client import AIClient
from utils.ui_helpers import clear_user_transient_state, get_current_user_id, render_mode_badge
from utils.validators import clean_text, validate_salary_inputs

st.title("⚙️ Settings")
render_mode_badge()
st.caption("Manage your account profile, Dual AI mode, Gemini API key, and private SQLite data backup/recovery.")

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)

# 1. Candidate Profile
with st.container(border=True):
    st.subheader("1. Account & Candidate Profile")
    acct_label = "Demo Account (`demo`)" if profile.get("is_demo_account") else f"Private Account (`@{profile.get('username')}`)"
    st.caption(f"Signed in as: {acct_label} — All interviews, negotiations, and analytics are isolated to this account.")
    with st.form("profile_form"):
        c1, c2 = st.columns(2)
        with c1:
            name = st.text_input("Full Name", value=profile["name"])
            target_role = st.text_input("Target Job Role", value=profile["target_role"])
            exp_idx = EXPERIENCE_LEVELS.index(profile["experience_level"]) if profile["experience_level"] in EXPERIENCE_LEVELS else 0
            experience_level = st.selectbox("Experience Level", EXPERIENCE_LEVELS, index=exp_idx)
        with c2:
            current_lpa = st.number_input("Current Salary (LPA)", min_value=0.0, max_value=250.0, value=float(profile["current_salary_lpa"]), step=0.5)
            expected_lpa = st.number_input("Expected Salary (LPA)", min_value=1.0, max_value=300.0, value=max(1.0, float(profile["expected_salary_lpa"])), step=0.5)

        if st.form_submit_button("Save Profile", type="primary"):
            ok, err = validate_salary_inputs(current_lpa, expected_lpa)
            if not ok:
                st.error(err)
            else:
                save_user_profile(
                    name=clean_text(name, 80) or "Candidate",
                    target_role=clean_text(target_role, 100) or "Software Developer",
                    experience_level=experience_level,
                    current_salary_lpa=current_lpa,
                    expected_salary_lpa=expected_lpa,
                    user_id=uid,
                )
                st.success("Candidate profile saved to SQLite!")
                st.rerun()

# 2. Dual AI Architecture & Gemini Configuration
with st.container(border=True):
    st.subheader("2. Dual AI Mode & Gemini API Configuration")
    st.caption("Secrets are stored locally in `.env` (never hardcoded in Python source code). Without a key or internet, Offline Demo Mode stays fully functional.")

    current_key = st.session_state.get("api_key_override")
    if current_key is None:
        current_key = get_api_key()
    masked_hint = f"Configured (ends in ...{current_key[-4:]})" if len(current_key) >= 4 else "Not configured (using Offline Demo Mode)"
    st.write(f"**Current API Key Status:** `{masked_hint}`")

    configured_mode = get_configured_mode(current_key, st.session_state.get("force_demo_mode"))
    mode_idx = AI_MODES.index(configured_mode) if configured_mode in AI_MODES else 0
    selected_mode = st.radio(
        "Select AI Mode",
        AI_MODES,
        index=mode_idx,
        horizontal=True,
        help="Offline Demo Mode works without internet or API keys. Live Gemini AI uses your Gemini API key with automatic fallback.",
    )

    if selected_mode == "Live Gemini AI" and not current_key:
        st.warning(
            "Live Gemini AI requires a Gemini API key below. Until a valid key is provided, the app automatically falls back to Offline Demo Mode.",
            icon="⚠️",
        )

    new_key = st.text_input("Gemini API Key (leave blank to keep current or use Offline Demo Mode)", value="", type="password", placeholder="AIza...")
    models = list(SUPPORTED_GEMINI_MODELS)
    cur_model = normalize_gemini_model(st.session_state.get("model_override") or DEFAULT_GEMINI_MODEL)
    m_idx = models.index(cur_model) if cur_model in models else 0
    s_col1, s_col2 = st.columns([2, 1])
    with s_col1:
        selected_model = st.selectbox("Gemini Model", models, index=m_idx)
    with s_col2:
        cur_cap = get_max_api_calls(st.session_state.get("max_api_calls_override"))
        selected_cap = st.number_input(
            "Max Live API Calls / Session",
            min_value=5,
            max_value=200,
            value=cur_cap,
            step=5,
            help="Safeguard limit to prevent excessive API usage or unexpected billing.",
        )

    usage = st.session_state.get("api_usage_stats") or {}
    st.caption(
        f"Session API Telemetry — Successful live calls: **{usage.get('calls_made', 0)}/{int(selected_cap)}** · "
        f"Failed/retried attempts: **{usage.get('calls_failed', 0)}** (not counted against cap) · "
        f"Cached responses reused: **{usage.get('cache_hits', 0)}** · "
        f"Tokens tracked: **{usage.get('total_tokens', 0)}**. "
        "Note: Usage limits protect against repeated calls; external API quotas/billing are governed by Google AI Studio."
    )

    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("Save AI Settings", type="primary", width="stretch"):
            key_to_save = new_key.strip() if new_key.strip() else current_key
            is_demo_selected = selected_mode == "Offline Demo Mode"
            st.session_state["api_key_override"] = key_to_save
            st.session_state["model_override"] = selected_model
            st.session_state["force_demo_mode"] = is_demo_selected
            st.session_state["max_api_calls_override"] = int(selected_cap)
            st.session_state.pop("last_ai_fallback_error", None)
            save_env_settings(
                api_key=key_to_save,
                model_name=selected_model,
                demo_mode=is_demo_selected,
                ai_mode=selected_mode,
                max_api_calls=int(selected_cap),
            )
            st.success(f"Saved! Active mode preference: {selected_mode}.")
            st.rerun()
    with b2:
        if st.button("Test Gemini Connection", width="stretch"):
            test_key = new_key.strip() if new_key.strip() else current_key
            test_client = AIClient(api_key=test_key, model_name=selected_model, force_demo=False)
            with st.spinner("Testing Gemini API..."):
                connected, status_msg = test_client.test_connection()
            if connected:
                st.session_state.pop("last_ai_fallback_error", None)
                st.success(f"{status_msg} Select **Live Gemini AI** and click **Save AI Settings** to activate.")
            elif not test_client.live_enabled:
                st.warning(status_msg)
            else:
                st.error(status_msg)
                st.info("Offline Demo Mode remains available automatically — your progress is always preserved.")
    with b3:
        if st.button("Clear Saved API Key", width="stretch"):
            st.session_state["api_key_override"] = ""
            st.session_state["force_demo_mode"] = True
            st.session_state.pop("last_ai_fallback_error", None)
            save_env_settings(api_key="", model_name=selected_model, demo_mode=True, ai_mode="Offline Demo Mode")
            st.info("API key cleared. Switched to Offline Demo Mode.")
            st.rerun()

# 3. Data Backup, Export, Integrity & Account Deletion
with st.container(border=True):
    st.subheader("3. Data Management, Backup & Integrity")
    st.caption("Export your private history, restore from JSON backup, verify SQLite integrity, or manage your saved data.")

    e1, e2, e3 = st.columns(3)
    with e1:
        backup_json = export_user_backup_json(user_id=uid)
        st.download_button(
            "💾 Export JSON Backup",
            data=backup_json,
            file_name=f"coach_backup_{profile.get('username', 'user')}.json",
            mime="application/json",
            width="stretch",
        )
    with e2:
        csv_text = export_user_sessions_csv(user_id=uid)
        st.download_button(
            "📊 Export History (CSV)",
            data=csv_text,
            file_name=f"coach_history_{profile.get('username', 'user')}.csv",
            mime="text/csv",
            width="stretch",
        )
    with e3:
        if st.button("🩺 Run DB Integrity Check", width="stretch"):
            diag = check_db_integrity()
            if diag["ok"]:
                st.success(f"Database healthy (`{diag['integrity_check']}` · FK violations: {diag['foreign_key_violations']}). Counts: {diag['table_counts']}")
            else:
                st.error(f"Integrity issue detected: {diag}")

    restore_file = st.file_uploader("Restore from JSON Backup", type=["json"], key="restore_backup_uploader")
    if restore_file is not None and st.button("Restore Backup Into My Account", width="stretch"):
        ok_r, msg_r = import_user_backup_json(restore_file.getvalue().decode("utf-8", errors="ignore"), user_id=uid)
        if ok_r:
            st.success(msg_r)
            st.rerun()
        else:
            st.error(msg_r)

    st.markdown("---")
    d1, d2, d3 = st.columns(3)
    with d1:
        if st.button("Load Sample Demo Data", width="stretch", disabled=(uid != 1)):
            seed_sample_data()
            st.success("Added sample interview & negotiation records!")
    with d2:
        if st.button("Remove Sample Data Only", width="stretch"):
            clear_sample_data(user_id=uid)
            st.success("Removed sample records while keeping your own practice history.")
    with d3:
        if st.button("Clear My Saved History", width="stretch"):
            reset_all_data(user_id=uid, reseed_sample=False)
            st.warning("Your interview, negotiation, learning, and company logs have been cleared.")

    if uid != 1:
        st.markdown("---")
        if st.button("🗑️ Delete My Account Permanently", width="stretch"):
            ok_d, msg_d = delete_user_account(user_id=uid)
            if ok_d:
                clear_user_transient_state()
                st.session_state["auth_user_id"] = None
                st.rerun()
            else:
                st.error(msg_d)

# 4. Multilingual AI Coaching & Opt-in Reminders
with st.container(border=True):
    st.subheader("4. Language & Opt-In Practice Reminders")
    cur_lang = st.session_state.get("coaching_language", "English")
    l_idx = SUPPORTED_LANGUAGES.index(cur_lang) if cur_lang in SUPPORTED_LANGUAGES else 0
    selected_lang = st.selectbox(
        "Coaching Language (Live Gemini AI)",
        SUPPORTED_LANGUAGES,
        index=l_idx,
        help="When using Live Gemini AI, questions, coaching, and feedback are generated in your selected language (AI translations are not guaranteed perfect).",
    )
    if selected_lang != cur_lang:
        st.session_state["coaching_language"] = selected_lang
        st.success(f"Coaching language set to **{selected_lang}** for this session.")

    r_daily = st.checkbox("Show in-app daily practice reminder", value=bool(profile.get("reminder_daily", 0)))
    r_weekly = st.checkbox("Show in-app weekly progress reminder", value=bool(profile.get("reminder_weekly", 0)))
    r_goal = st.checkbox("Show in-app skill goal reminder", value=bool(profile.get("reminder_goal", 0)))
    if st.button("Save Reminder Preferences"):
        save_reminder_preferences(uid, reminder_daily=r_daily, reminder_weekly=r_weekly, reminder_goal=r_goal)
        st.success("Reminder preferences saved! (No unsolicited background emails are sent.)")

# 5. Optional Institute Cohort Monitor (Strictly Role-Gated)
user_role = str(profile.get("role", "student")).lower()
if user_role in {"instructor", "admin"}:
    with st.container(border=True):
        st.subheader("5. Institute Cohort Monitor (Authorized View)")
        st.caption(f"Signed in with role: `{user_role}`. Shows authorized student progress summaries without exposing passwords or API keys.")
        cohort = fetch_cohort_summary(uid)
        if cohort.get("authorized"):
            cm1, cm2 = st.columns(2)
            cm1.metric("Registered Students", cohort["student_count"])
            cm2.metric("Total Group Sessions", cohort["total_group_sessions"])
            if cohort["students"]:
                st.dataframe(cohort["students"], width="stretch", hide_index=True)
            else:
                st.info("No student accounts registered yet.")
