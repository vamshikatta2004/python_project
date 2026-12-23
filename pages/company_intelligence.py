"""Page 4: Company-Specific Interview Intelligence."""

from __future__ import annotations

import json
import streamlit as st

from config import EXPERIENCE_LEVELS
from database.db import fetch_recent_company_logs, get_user_profile, save_company_research_log
from modules.company_research import TRANSPARENCY_NOTICE, generate_company_intelligence
from utils.ui_helpers import (
    get_active_ai_client,
    get_current_user_id,
    record_ai_fallback_status,
    render_ai_fallback_banner,
    render_mode_badge,
)
from utils.validators import clean_text, validate_company_and_role

st.title("🏢 Company Interview Intelligence")
render_mode_badge()
st.caption("Research role requirements and practice questions with strict separation between verified public links and AI predictions.")
render_ai_fallback_banner()

st.warning(TRANSPARENCY_NOTICE, icon="🛡️")

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)
ai_client = get_active_ai_client()

with st.container(border=True):
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        company = st.text_input("Company Name", value="Infosys")
    with col2:
        role = st.text_input("Job Role", value=profile["target_role"])
    with col3:
        exp_idx = EXPERIENCE_LEVELS.index(profile["experience_level"]) if profile["experience_level"] in EXPERIENCE_LEVELS else 0
        experience_level = st.selectbox("Level", EXPERIENCE_LEVELS, index=exp_idx)

    jd_text = st.text_area(
        "Optional: Paste Public Job Description (helps extract real required skills)",
        height=100,
        placeholder="Paste responsibilities or required skills from a public job posting...",
    )
    attempt_web = st.checkbox(
        "Attempt live public web lookup (Wikipedia company summary & Hacker News public discussions)",
        value=True,
    )

    if st.button("Generate Company Intelligence", type="primary", width="stretch"):
        ok, err = validate_company_and_role(company, role)
        if not ok:
            st.error(err)
        else:
            c_clean = clean_text(company, 100)
            r_clean = clean_text(role, 100)
            with st.spinner(f"Gathering public info & generating predictions for {c_clean}..."):
                result = generate_company_intelligence(
                    company=c_clean,
                    role=r_clean,
                    experience_level=experience_level,
                    jd_text=jd_text,
                    attempt_live_web=attempt_web,
                    ai_client=ai_client,
                )
                record_ai_fallback_status(ai_client)
                save_company_research_log(
                    company=c_clean,
                    role=r_clean,
                    mode=result["prediction_label"],
                    summary=result["role_summary"],
                    sources=result["verified_sources"],
                    questions=result["predicted_questions"],
                    user_id=uid,
                )
                st.session_state["last_company_intel"] = result

result = st.session_state.get("last_company_intel")
if result:
    st.markdown("---")
    st.subheader(f"Intelligence Report: {result['company']} — {result['role']}")

    # Section 1: Verified Public Information
    with st.container(border=True):
        st.markdown('<span class="badge-verified">Section 1 · Verified Public Information</span>', unsafe_allow_html=True)
        st.caption(result["web_status"])

        if result["verified_sources"]:
            for src in result["verified_sources"]:
                st.markdown(f"**[{src['title']}]({src['url']})** · *{src['source_type']}* · Date: `{src['date']}`")
                st.write(src["snippet"])
        else:
            st.info(
                "No live public web sources were retrieved. No external links or candidate experiences have been fabricated. "
                "Tip: If TLS/network access is restricted in your environment, paste a public Job Description above for instant skill extraction."
            )

        if result["jd_skills"]:
            st.markdown("**Skills Extracted from Your Provided Job Description:**")
            st.write(", ".join(f"`{s}`" for s in result["jd_skills"]))

    # Section 2: AI-Generated / Simulated Predictions
    with st.container(border=True):
        st.markdown(f'<span class="badge-predicted">Section 2 · {result["prediction_label"]}</span>', unsafe_allow_html=True)
        st.write(result["role_summary"])
        st.markdown("#### Predicted Practice Questions")
        for idx, q in enumerate(result["predicted_questions"], start=1):
            with st.expander(f"Q{idx} [{q['category']}]: {q['question']}", expanded=(idx <= 2)):
                st.caption(f"Label: {q['label']}")
                st.markdown(f"**Why it's relevant:** {q['why_relevant']}")

logs = fetch_recent_company_logs(user_id=uid, limit=5)
if logs:
    with st.expander("Recent Company Lookups (Saved in SQLite)"):
        for log in logs:
            sources = json.loads(log["sources_json"])
            st.markdown(f"- **{log['company']}** ({log['role']}) · `{log['mode']}` · {len(sources)} public source(s) · {log['created_at'][:16]}")
