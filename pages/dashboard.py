"""Page 1: Home Dashboard with Initial Assessment, AI Memory, Communication Coach, and Scenario Lab."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from database.db import (
    add_interview_qa,
    create_interview_session,
    fetch_all_qa,
    fetch_challenges,
    fetch_daily_challenges,
    fetch_interview_sessions,
    fetch_learning_progress,
    fetch_negotiation_sessions,
    get_user_profile,
    save_daily_challenge_attempt,
    set_learning_module_status,
)
from modules.analytics import (
    build_analytics_summary,
    compute_practice_streak,
    compute_readiness_indicator,
)
from modules.career_intelligence import match_resume_to_jd
from modules.answer_evaluator import evaluate_answer
from modules.coach_engine import (
    ASSESSMENT_PROMPTS,
    build_user_memory_context,
    evaluate_initial_assessment,
    generate_coaching_drill,
    get_adaptive_scenarios,
)
from modules.learning_paths import (
    build_personalized_learning_path,
    evaluate_daily_challenge,
    generate_context_aware_learning_advice,
    get_todays_daily_challenge,
)
from modules.resume_analyzer import (
    SAMPLE_RESUMES,
    analyze_resume,
    extract_resume_sections,
    parse_uploaded_resume,
)
from utils.ai_client import AIClient
from utils.ui_helpers import (
    get_active_ai_client,
    get_current_user_id,
    record_ai_fallback_status,
    render_ai_fallback_banner,
    render_evaluation_card,
    render_mode_badge,
)
from utils.validators import validate_answer

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)
sessions = fetch_interview_sessions(user_id=uid)
qa_rows = fetch_all_qa(user_id=uid)
negotiations = fetch_negotiation_sessions(user_id=uid)
challenges = fetch_challenges(user_id=uid)
has_sample_rows = any(s.get("is_sample") for s in sessions) or any(n.get("is_sample") for n in negotiations)
memory = build_user_memory_context(sessions, qa_rows, negotiations, challenges)
ai_client = get_active_ai_client()

st.markdown(
    f"""
    <div class="hero-banner">
        <h2>Welcome back, {profile['name']} 👋</h2>
        <p class="hero-sub">
            Preparing for <strong>{profile['target_role']}</strong> ({profile['experience_level']}) ·
            Skill Level: <strong>{memory['skill_level']}</strong> ·
            Recommended Difficulty: <strong>{memory['recommended_difficulty']}</strong>
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
render_ai_fallback_banner()

if has_sample_rows:
    t_col, c_col = st.columns([2, 3])
    with t_col:
        include_sample_home = st.checkbox(
            "Include preloaded sample demo sessions",
            value=True,
            key="dashboard_include_sample",
        )
    with c_col:
        real_n = sum(1 for s in sessions if not s.get("is_sample"))
        sample_n = sum(1 for s in sessions if s.get("is_sample"))
        st.caption(f"Saved data breakdown: **{real_n}** your own session(s) · **{sample_n}** preloaded sample session(s).")
else:
    include_sample_home = False

analytics = build_analytics_summary(sessions, qa_rows, negotiations, exclude_sample=not include_sample_home)
daily_logs_home = fetch_daily_challenges(user_id=uid, limit=90)
streak_info = compute_practice_streak(sessions, daily_logs_home, exclude_sample=not include_sample_home)
readiness = compute_readiness_indicator(analytics)

if not has_sample_rows:
    st.caption(f"Showing strictly your genuine saved data (**{analytics['real_session_count']}** completed session(s)).")

# Consented in-app reminders (only shown when user opted in via Settings)
reminders_due: list[str] = []
if profile.get("reminder_daily") and not streak_info["practiced_today"]:
    reminders_due.append("Daily practice reminder: complete a quick challenge or mock question today to keep your streak going!")
if profile.get("reminder_weekly") and analytics["weekly_report"].get("sessions_this_week", 0) == 0:
    reminders_due.append("Weekly reminder: no sessions logged this week yet.")
if profile.get("reminder_goal") and readiness["score"] and readiness["score"] < 8.0:
    reminders_due.append(f"Goal reminder: focus on **{memory['weakest_skill']}** to reach Interview Ready (8.0+/10).")
if reminders_due:
    st.info(" · ".join(reminders_due), icon="🔔")

# Top KPI row
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Interviews & Practice", analytics["total_interviews"])
k2.metric("Average Score", f"{analytics['average_score']} / 10")
k3.metric("Readiness", readiness["label"], help=readiness["note"])
k4.metric("Practice Streak", f"{streak_info['current_streak_days']} day(s)", help=f"Total active days: {streak_info['total_active_days']}")
k5.metric("Negotiation Avg", f"{analytics['negotiation_avg']} / 10" if analytics["negotiation_avg"] else "—")

st.markdown("### Quick Launch")
q1, q2, q3, q4 = st.columns(4)
with q1:
    with st.container(border=True):
        st.markdown("#### 🎤 AI Mock Interview")
        st.caption("Adaptive Technical, HR, Behavioral & Situational interviews.")
        if st.button("Start Mock Interview", width="stretch", type="primary"):
            st.switch_page("pages/mock_interview.py")
with q2:
    with st.container(border=True):
        st.markdown("#### ⚡ Quick Mode (25m)")
        st.caption("Interview in under 1 hour? Run briefing + tech + HR + negotiation + feedback.")
        if st.button("Launch Quick Prep", width="stretch", type="primary"):
            st.switch_page("pages/quick_interview.py")
with q3:
    with st.container(border=True):
        st.markdown("#### 💼 Negotiation Coach")
        st.caption("Practice salary, offer, deadline, conflict & team alignment talks.")
        if st.button("Practice Negotiation", width="stretch"):
            st.switch_page("pages/negotiation_simulator.py")
with q4:
    with st.container(border=True):
        st.markdown("#### 🏢 Company Intel")
        st.caption("Generate role-specific prep questions with transparent source labeling.")
        if st.button("Research Company", width="stretch"):
            st.switch_page("pages/company_intelligence.py")

st.markdown("---")
tab_overview, tab_learn, tab_assess, tab_coach, tab_resume = st.tabs(
    [
        "📈 Overview & AI Memory",
        "📚 Learning Path & Daily Challenge",
        "🧭 Initial Communication Assessment",
        "🎓 Communication Coach & Scenario Lab",
        "📄 Resume Intelligence",
    ]
)

with tab_overview:
    left, right = st.columns([3, 2])
    with left:
        st.markdown("### Score Progress")
        sessions_df = analytics["sessions_df"]
        if not sessions_df.empty:
            fig = px.line(
                sessions_df,
                x="created_dt",
                y="overall_score",
                color="category",
                markers=True,
                labels={"created_dt": "Date", "overall_score": "Score (out of 10)", "category": "Category"},
                title="Recent Session Scores",
            )
            fig.update_yaxes(range=[0, 10.5])
            fig.update_layout(
                height=320,
                margin=dict(l=10, r=10, t=40, b=10),
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(15,23,42,0.45)",
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("No sessions recorded yet. Take the Initial Communication Assessment or start a Mock Interview!")

    with right:
        st.markdown("### AI Memory & Next Focus")
        with st.container(border=True):
            st.markdown(f"**Strongest Skill:** {memory['strongest_skill']}")
            st.markdown(f"**Weakest Skill:** {memory['weakest_skill']}")
            st.markdown(f"**Next Recommended Challenge:** {memory['next_recommended_challenge']}")
            st.markdown("**Recurring Patterns Observed:**")
            for pat in memory["recurring_weaknesses"]:
                st.markdown(f"- {pat}")
        st.markdown("**Actionable Recommendations**")
        for rec in analytics["recommendations"]:
            st.markdown(f"- {rec}")

    st.markdown("### Recent Activity")
    if sessions:
        display_rows = []
        for row in sessions[:8]:
            display_rows.append(
                {
                    "Date": row["created_at"][:16],
                    "Mode": row["session_type"].title(),
                    "AI Source": row.get("ai_mode", "Demo Mode (Offline)"),
                    "Category": row["category"],
                    "Company": row["company"],
                    "Role": row["role"],
                    "Score (/10)": row["overall_score"],
                    "Type": "Sample" if row.get("is_sample") else "Your Practice",
                }
            )
        st.dataframe(display_rows, width="stretch", hide_index=True)
    else:
        st.caption("Your completed interview sessions will appear here.")

with tab_assess:
    st.subheader("🧭 Initial Communication Assessment (6-Skill Baseline)")
    render_mode_badge(ai_client)
    st.caption(
        "Complete these 3 short prompts to diagnose your baseline across Clarity, Confidence, "
        "Active Listening, Persuasion, Professionalism, and Problem Solving. Results save to SQLite to personalize AI Memory."
    )

    with st.form("initial_assessment_form"):
        a1 = st.text_area(f"1. {ASSESSMENT_PROMPTS[0]['topic']}: {ASSESSMENT_PROMPTS[0]['question']}", height=95)
        a2 = st.text_area(f"2. {ASSESSMENT_PROMPTS[1]['topic']}: {ASSESSMENT_PROMPTS[1]['question']}", height=95)
        a3 = st.text_area(f"3. {ASSESSMENT_PROMPTS[2]['topic']}: {ASSESSMENT_PROMPTS[2]['question']}", height=95)
        run_assess = st.form_submit_button("Evaluate & Save My Baseline", type="primary", width="stretch")

    if run_assess:
        checks = [validate_answer(ans, min_words=4) for ans in (a1, a2, a3)]
        bad = [msg for ok, msg in checks if not ok]
        if bad:
            st.error(bad[0])
        else:
            with st.spinner("Evaluating your 6 communication skills..."):
                res = evaluate_initial_assessment([a1, a2, a3], profile["experience_level"], ai_client)
                record_ai_fallback_status(ai_client)
            sid = create_interview_session(
                session_type="assessment",
                category="Assessment",
                company="Baseline Diagnostic",
                role=profile["target_role"],
                experience_level=profile["experience_level"],
                personality="Communication Coach",
                overall_score=res["overall_score"],
                duration_minutes=5,
                summary=f"Skill Level: {res['skill_level']} | Weakest: {res['weakest_skill']}",
                ai_mode=res["mode"],
                user_id=uid,
            )
            for idx, item in enumerate(res["per_question"], start=1):
                add_interview_qa(
                    session_id=sid,
                    question_number=idx,
                    topic=item["prompt"]["topic"],
                    question_text=item["prompt"]["question"],
                    answer_text=item["answer"],
                    evaluation=item["evaluation"],
                )
            st.session_state["last_assessment_result"] = res
            st.rerun()

    assess_res = st.session_state.get("last_assessment_result")
    if assess_res:
        st.success(f"Baseline Saved! Current Skill Level: **{assess_res['skill_level']}** ({assess_res['overall_score']}/10 · {assess_res['mode']})")
        scols = st.columns(3)
        for idx, (s_name, s_val) in enumerate(assess_res["skill_scores"].items()):
            scols[idx % 3].metric(s_name, f"{s_val}/10")
        st.caption(assess_res["confidence_note"])
        c_str, c_wk = st.columns(2)
        with c_str:
            st.markdown("**Identified Strengths:** " + ", ".join(assess_res["strengths"]))
        with c_wk:
            st.markdown("**Priority Weaknesses:** " + ", ".join(assess_res["weaknesses"]))
        st.markdown("**Personalized Recommendations:**")
        for r in assess_res["recommendations"]:
            st.markdown(f"- {r}")

with tab_coach:
    st.subheader("🎓 Personalized Communication Coach & Realistic Scenario Lab")
    skill_options = [
        "Communication Clarity",
        "Confidence (Text)",
        "Active Listening",
        "Persuasion",
        "Professionalism",
        "Problem Solving",
    ]
    default_idx = skill_options.index(memory["weakest_skill"]) if memory["weakest_skill"] in skill_options else 0
    col_sk, col_df = st.columns(2)
    with col_sk:
        coach_skill = st.selectbox("Focus Skill to Improve", skill_options, index=default_idx)
    with col_df:
        coach_diff = st.selectbox("Coach Difficulty Tier", ["Beginner", "Intermediate", "Advanced"], index=0 if "Beginner" in memory["skill_level"] else 1)

    if st.button("Load Coaching Lesson & Examples", type="primary"):
        with st.spinner("Preparing personalized coaching drill..."):
            drill = generate_coaching_drill(
                weak_skill=coach_skill,
                difficulty=coach_diff,
                user_context=f"Role: {profile['target_role']}, Level: {profile['experience_level']}, Recurring: {memory['recurring_weaknesses']}",
                ai_client=ai_client,
            )
            record_ai_fallback_status(ai_client)
            st.session_state["active_drill"] = drill

    drill = st.session_state.get("active_drill")
    if drill:
        with st.container(border=True):
            st.caption(f"Coach Mode: {drill['mode']} · Difficulty: {drill['difficulty']}")
            st.markdown(f"**Problem Identified:** {drill['problem_identified']}")
            st.markdown(f"**Why It Reduces Effectiveness:** {drill['why_ineffective']}")
            ex1, ex2, ex3 = st.columns(3)
            with ex1:
                st.error(f"**Weak Example**\n\n{drill['weak_example']}")
            with ex2:
                st.warning(f"**Improved Example**\n\n{drill['improved_example']}")
            with ex3:
                st.success(f"**Strong Example**\n\n{drill['strong_example']}")
            st.info(f"**Micro-Exercise ({drill['difficulty']}):** {drill['micro_exercise']}")

            drill_ans = st.text_area("Practice Your Response Here", key="coach_drill_ans", height=100)
            if st.button("Evaluate Micro-Exercise", width="stretch"):
                ok, err = validate_answer(drill_ans, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    ev = evaluate_answer(
                        question=drill["micro_exercise"],
                        answer=drill_ans.strip(),
                        category="Behavioral",
                        experience_level=profile["experience_level"],
                        topic=drill["skill"],
                        ai_client=ai_client,
                    )
                    record_ai_fallback_status(ai_client)
                    st.session_state["active_drill_eval"] = ev

        if st.session_state.get("active_drill_eval"):
            render_evaluation_card(st.session_state["active_drill_eval"], title="Micro-Exercise Feedback")

    st.markdown("---")
    st.markdown("### Realistic Scenario Library (Adapted to Your Skill Level)")
    scenarios = get_adaptive_scenarios(memory["skill_level"])
    for sc in scenarios:
        with st.expander(f"[{sc['difficulty']}] {sc['title']} — Focus: {', '.join(sc['focus_skills'])}"):
            st.markdown(f"**Situation:** {sc['situation']}")
            st.markdown(f"**Prompt:** {sc['prompt']}")
            sc_ans = st.text_area("Your Response", key=f"sc_ans_{sc['id']}", height=90)
            if st.button("Evaluate Scenario Response", key=f"sc_btn_{sc['id']}"):
                ok, err = validate_answer(sc_ans, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    ev = evaluate_answer(
                        question=f"{sc['situation']} {sc['prompt']}",
                        answer=sc_ans.strip(),
                        category=sc["category"],
                        experience_level=profile["experience_level"],
                        topic=sc["title"],
                        ideal_points=sc["ideal_points"],
                        ai_client=ai_client,
                    )
                    record_ai_fallback_status(ai_client)
                    st.session_state[f"sc_eval_{sc['id']}"] = ev
            if st.session_state.get(f"sc_eval_{sc['id']}"):
                render_evaluation_card(st.session_state[f"sc_eval_{sc['id']}"], title=f"{sc['title']} Feedback")


with tab_resume:
    st.subheader("📄 Resume/CV Intelligence & Personalized Prep")
    render_mode_badge(ai_client)
    st.info(
        "**Privacy Protection:** Uploaded resumes are processed in-memory only, emails and phone numbers are "
        "automatically redacted before display or AI analysis, and resumes are NOT stored permanently in SQLite.",
        icon="🔒",
    )

    col_up, col_smp = st.columns([3, 2])
    with col_up:
        uploaded_file = st.file_uploader(
            "Upload your Resume/CV (PDF or DOCX, max 5 MB)",
            type=["pdf", "docx"],
            help="Scanned image-only PDFs without selectable text cannot be extracted.",
        )
        if uploaded_file is not None and st.button("Extract Resume Information", type="primary", width="stretch"):
            with st.spinner("Validating and extracting readable text from your resume..."):
                parsed = parse_uploaded_resume(uploaded_file.name, uploaded_file.getvalue())
            if not parsed["ok"]:
                st.error(parsed["error"])
            else:
                st.session_state["resume_data"] = parsed
                st.session_state.pop("resume_analysis_result", None)
                st.success(f"Extracted resume sections from `{parsed['filename']}` (PII redacted).")
                st.rerun()

    with col_smp:
        sample_choice = st.selectbox("Or load a fictional Sample Resume (Offline Demo)", list(SAMPLE_RESUMES.keys()))
        if st.button("Load Sample Resume", width="stretch"):
            sample_obj = SAMPLE_RESUMES[sample_choice]
            sections = extract_resume_sections(sample_obj["text"])
            st.session_state["resume_data"] = {
                "ok": True,
                "error": "",
                "filename": sample_obj["filename"],
                "raw_text": sample_obj["text"],
                "redacted_text": sample_obj["text"],
                "extracted": sections,
            }
            st.session_state.pop("resume_analysis_result", None)
            st.success(f"Loaded `{sample_choice}` into active session.")
            st.rerun()

    rdata = st.session_state.get("resume_data")
    if rdata and rdata.get("ok"):
        st.markdown("---")
        hdr_l, hdr_r = st.columns([4, 1])
        with hdr_l:
            st.markdown(f"### Review Extracted Details — `{rdata['filename']}`")
        with hdr_r:
            if st.button("Clear Resume", width="stretch"):
                st.session_state.pop("resume_data", None)
                st.session_state.pop("resume_analysis_result", None)
                st.session_state.pop("use_resume_for_mock", None)
                st.rerun()

        ext = rdata["extracted"]
        with st.expander("Review & Edit Extracted Sections Before Analysis / Interview", expanded=True):
            c_left, c_right = st.columns(2)
            with c_left:
                skills_edit = st.text_input(
                    "Detected Skills (comma-separated)",
                    value=", ".join(ext.get("skills", [])),
                )
                edu_edit = st.text_area(
                    "Education",
                    value="\n".join(ext.get("education", [])),
                    height=80,
                )
                cert_edit = st.text_area(
                    "Certifications",
                    value="\n".join(ext.get("certifications", [])),
                    height=75,
                )
            with c_right:
                proj_edit = st.text_area(
                    "Projects",
                    value="\n".join(ext.get("projects", [])),
                    height=110,
                )
                exp_edit = st.text_area(
                    "Work Experience",
                    value="\n".join(ext.get("work_experience", [])),
                    height=95,
                )
                ach_edit = st.text_area(
                    "Achievements",
                    value="\n".join(ext.get("achievements", [])),
                    height=75,
                )

            if st.button("Confirm Reviewed Resume Details"):
                ext["skills"] = [s.strip() for s in skills_edit.split(",") if s.strip()]
                ext["education"] = [ln.strip() for ln in edu_edit.splitlines() if ln.strip()]
                ext["certifications"] = [ln.strip() for ln in cert_edit.splitlines() if ln.strip()]
                ext["projects"] = [ln.strip() for ln in proj_edit.splitlines() if ln.strip()]
                ext["work_experience"] = [ln.strip() for ln in exp_edit.splitlines() if ln.strip()]
                ext["achievements"] = [ln.strip() for ln in ach_edit.splitlines() if ln.strip()]
                rdata["extracted"] = ext
                st.success("Updated reviewed resume details for this session.")

            if ext.get("technical_knowledge"):
                st.caption(
                    "Technical Knowledge Domains: "
                    + " | ".join(f"{k}: {', '.join(v)}" for k, v in ext["technical_knowledge"].items())
                )

        # Resume Analysis & Interview Launch Controls
        ac1, ac2, ac3 = st.columns([2, 1, 1])
        with ac1:
            analyze_role = st.text_input("Target Job Role for Resume Evaluation", value=profile["target_role"], key="res_target_role")
        with ac2:
            st.write("")
            st.write("")
            run_res_analysis = st.button("Analyze Resume", type="primary", width="stretch")
        with ac3:
            st.write("")
            st.write("")
            launch_res_interview = st.button("🎤 Resume Mock Interview", width="stretch")

        if run_res_analysis:
            with st.spinner("Evaluating resume clarity, structure, skills, projects, achievements, and role fit..."):
                analysis = analyze_resume(
                    resume_text=rdata["redacted_text"],
                    extracted=rdata["extracted"],
                    target_role=analyze_role.strip() or profile["target_role"],
                    experience_level=profile["experience_level"],
                    ai_client=ai_client,
                )
                record_ai_fallback_status(ai_client)
                st.session_state["resume_analysis_result"] = analysis
                if ai_client.last_error:
                    st.warning(f"**Automatic Demo Mode Fallback:** {ai_client.last_error}", icon="⚠️")

        if launch_res_interview:
            st.session_state["use_resume_for_mock"] = True
            st.switch_page("pages/mock_interview.py")

        res_an = st.session_state.get("resume_analysis_result")
        if res_an:
            with st.container(border=True):
                st.subheader(f"Resume Evaluation — Target: {res_an['target_role']}")
                st.caption(f"Evaluator Mode: {res_an['mode']} | Original resume file is never altered.")
                st.metric("Overall Resume Score", f"{res_an['overall_score']} / 10")
                r_m1 = st.columns(3)
                r_m1[0].metric("Clarity", f"{res_an['clarity']}/10")
                r_m1[1].metric("Structure", f"{res_an['structure']}/10")
                r_m1[2].metric("Skills Presentation", f"{res_an['skills_presentation']}/10")
                r_m2 = st.columns(3)
                r_m2[0].metric("Project Descriptions", f"{res_an['project_descriptions']}/10")
                r_m2[1].metric("Achievement Descriptions", f"{res_an['achievement_descriptions']}/10")
                r_m2[2].metric("Role Relevance", f"{res_an['role_relevance']}/10")

                col_rs, col_rw = st.columns(2)
                with col_rs:
                    st.markdown("**Strengths**")
                    for item in res_an["strengths"]:
                        st.markdown(f"- {item}")
                with col_rw:
                    st.markdown("**Weaknesses & Practical Suggestions**")
                    for item in res_an["weaknesses"]:
                        st.markdown(f"- *Gap:* {item}")
                    for item in res_an["suggestions"]:
                        st.markdown(f"- {item}")

                if res_an.get("improved_descriptions"):
                    st.markdown("**Suggested Improved Bullet Descriptions (Review & Verify Only Real Facts)**")
                    md_export = [f"# Suggested Resume Improvements ({res_an['target_role']})\n"]
                    for item in res_an["improved_descriptions"]:
                        st.info(f"**Focus:** {item['original_focus']}\n\n**Suggestion:** {item['suggested_rewrite']}")
                        md_export.append(f"- **Focus:** {item['original_focus']}\n  - **Suggestion:** {item['suggested_rewrite']}\n")
                    st.download_button(
                        "Download Improved Descriptions (.md)",
                        data="\n".join(md_export),
                        file_name="resume_improved_descriptions.md",
                        mime="text/markdown",
                    )

        # Resume-to-JD Matching & Career Roadmap
        with st.expander("🎯 Job Description (JD) Match, Skill Gap Analysis & Roadmap", expanded=False):
            st.caption("Paste a public Job Description to compare against your loaded resume (never invents qualifications or job openings).")
            jd_match_text = st.text_area("Paste Job Description", height=120, key="jd_match_input", placeholder="Paste required skills and responsibilities...")
            if st.button("Match Resume to JD", width="stretch", key="run_jd_match_btn"):
                if not jd_match_text.strip():
                    st.error("Please paste a Job Description before matching.")
                else:
                    with st.spinner("Comparing resume skills against job requirements..."):
                        jd_res = match_resume_to_jd(
                            resume_text=rdata["redacted_text"],
                            extracted_resume=rdata["extracted"],
                            jd_text=jd_match_text,
                            target_role=analyze_role.strip() or profile["target_role"],
                            experience_level=profile["experience_level"],
                            ai_client=ai_client,
                        )
                        record_ai_fallback_status(ai_client)
                        st.session_state["last_jd_match"] = jd_res
            jd_out = st.session_state.get("last_jd_match")
            if jd_out:
                st.caption(f"Mode: {jd_out['mode']} — {jd_out['notice']}")
                jm1, jm2, jm3 = st.columns(3)
                jm1.metric("Skill Match", f"{jd_out['match_percent']}%")
                jm2.metric("Compatibility", jd_out["compatibility_label"])
                jm3.metric("Missing Skills", len(jd_out["missing_skills"]))
                st.write(jd_out["compatibility_summary"])
                jc1, jc2 = st.columns(2)
                with jc1:
                    st.markdown("**Matched Skills:** " + (", ".join(f"`{s}`" for s in jd_out["matched_skills"]) or "None detected"))
                with jc2:
                    st.markdown("**Skill Gaps to Build:** " + (", ".join(f"`{s}`" for s in jd_out["missing_skills"]) or "None — strong overlap!"))
                if jd_out.get("learning_roadmap"):
                    st.markdown("**Career Learning Roadmap**")
                    for step in jd_out["learning_roadmap"]:
                        st.markdown(f"- **{step.get('phase', 'Next')}:** {step.get('focus', '')}")


with tab_learn:
    st.subheader("📚 Personalized Learning Path & Daily Challenge")
    user_id = int(st.session_state.get("auth_user_id") or 1)
    progress_map = fetch_learning_progress(user_id=user_id)
    lpath = build_personalized_learning_path(memory, progress_map)
    daily_offset = int(st.session_state.get("daily_challenge_offset", 0))
    daily_ch = get_todays_daily_challenge(memory, offset=daily_offset)
    daily_history = fetch_daily_challenges(user_id=user_id, limit=10)

    lp_col, dc_col = st.columns([3, 2])

    with lp_col:
        st.markdown(
            f"**Recommended Track:** `{lpath['recommended_level']}` · "
            f"**Priority Skill:** `{lpath['weakest_skill']}` · "
            f"**Completed:** {lpath['completed_count']}/{lpath['total_modules']} modules"
        )
        st.progress(lpath["completed_count"] / max(1, lpath["total_modules"]))

        with st.container(border=True):
            adv = st.session_state.get("learning_advice_result")
            if adv is None:
                adv = generate_context_aware_learning_advice(
                    memory, lpath, target_role=profile["target_role"], ai_client=AIClient(force_demo=True)
                )
            st.caption(f"Context-Aware Learning Advice · `{adv['mode']}`")
            st.markdown(adv["focus_summary"])
            for act in adv["next_actions"]:
                st.markdown(f"- {act}")
            if ai_client.live_enabled and st.button("✨ Refresh AI Learning Advice (Live Gemini)", key="refresh_ai_learn_adv"):
                with st.spinner("Generating context-aware learning recommendations..."):
                    live_adv = generate_context_aware_learning_advice(
                        memory, lpath, target_role=profile["target_role"], ai_client=ai_client
                    )
                    record_ai_fallback_status(ai_client)
                    st.session_state["learning_advice_result"] = live_adv
                    st.rerun()

        for mod in lpath["modules"]:
            is_done = mod["status"] == "completed"
            priority_tag = " · ⭐ Priority for Weakest Skill" if mod["is_priority_weakness"] and not is_done else ""
            icon = "✅" if is_done else "📘"
            with st.container(border=True):
                st.markdown(f"**{icon} [{mod['level']}] {mod['title']}**{priority_tag}")
                st.caption(f"Pillar: {mod['pillar']} · Target Skill: {mod['target_skill']}")
                st.write(mod["activity"])
                b_l, b_r = st.columns(2)
                with b_l:
                    btn_txt = "Mark Incomplete" if is_done else "Mark Completed"
                    next_st = "not_started" if is_done else "completed"
                    if st.button(btn_txt, key=f"lp_toggle_{mod['module_key']}", width="stretch"):
                        set_learning_module_status(mod["module_key"], next_st, user_id=user_id)
                        st.rerun()
                with b_r:
                    if st.button("Open Practice Tool →", key=f"lp_go_{mod['module_key']}", width="stretch"):
                        st.switch_page(mod["recommended_page"])

    with dc_col:
        st.markdown("### 🔥 Daily Communication Challenge")
        with st.container(border=True):
            st.caption(f"Date: {daily_ch['challenge_date']} · Adaptive Difficulty: **{daily_ch['difficulty']}** · Skill: {daily_ch['topic']}")
            st.markdown(f"#### {daily_ch['title']}")
            st.info(daily_ch["prompt"])

            dc_ans = st.text_area("Your Daily Challenge Response", key=f"dc_ans_{daily_offset}", height=120)
            c_sub, c_sw = st.columns([2, 1])
            with c_sub:
                submit_dc = st.button("Submit Daily Challenge", type="primary", width="stretch")
            with c_sw:
                if st.button("Another Prompt", width="stretch"):
                    st.session_state["daily_challenge_offset"] = daily_offset + 1
                    st.rerun()

            if submit_dc:
                ok, err = validate_answer(dc_ans, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    with st.spinner("Evaluating your daily challenge..."):
                        dc_eval = evaluate_daily_challenge(
                            daily_ch,
                            dc_ans.strip(),
                            experience_level=profile["experience_level"],
                            ai_client=ai_client,
                        )
                        record_ai_fallback_status(ai_client)
                    save_daily_challenge_attempt(
                        challenge_date=daily_ch["challenge_date"],
                        challenge_key=daily_ch["challenge_key"],
                        title=daily_ch["title"],
                        difficulty=daily_ch["difficulty"],
                        prompt=daily_ch["prompt"],
                        response_text=dc_ans.strip(),
                        score=dc_eval["overall_score"],
                        feedback_summary="; ".join(dc_eval.get("recommendations", [])[:2]),
                        mode=dc_eval["mode"],
                        user_id=user_id,
                    )
                    st.session_state["last_daily_eval"] = dc_eval
                    st.rerun()

        if st.session_state.get("last_daily_eval"):
            render_evaluation_card(st.session_state["last_daily_eval"], title="Daily Challenge Feedback")

        with st.expander(f"Recent Daily Challenge History ({len(daily_history)})"):
            if daily_history:
                for dh in daily_history:
                    st.markdown(f"- **{dh['challenge_date']}** · {dh['title']} ({dh['difficulty']}) — `{dh['score']}/10` · `{dh['mode']}`")
            else:
                st.caption("Complete today's challenge to start your history!")
