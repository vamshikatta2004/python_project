"""Page 3: Quick Interview Mode (for interviews within 1 hour)."""

from __future__ import annotations

import time
import streamlit as st

from config import EXPERIENCE_LEVELS
from database.db import (
    add_interview_qa,
    create_interview_session,
    get_user_profile,
    save_negotiation_session,
    update_interview_session_score,
)
from modules.answer_evaluator import evaluate_answer
from modules.negotiation import evaluate_negotiation, respond_to_candidate, start_negotiation
from modules.question_generator import (
    build_quick_interview_plan,
    generate_question,
    generate_quick_briefing,
)
from utils.ui_helpers import (
    get_active_ai_client,
    get_current_user_id,
    record_ai_fallback_status,
    render_ai_fallback_banner,
    render_evaluation_card,
    render_mode_badge,
)
from utils.validators import clean_text, validate_answer, validate_company_and_role

st.title("⚡ Quick Interview Mode")
render_mode_badge()
st.caption("Have an interview in under an hour? Run a timed, high-impact sprint scaled to your available minutes.")
render_ai_fallback_banner()

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)
ai_client = get_active_ai_client()

if "quick_state" not in st.session_state:
    st.session_state.quick_state = None

qstate = st.session_state.quick_state

if qstate is None:
    with st.container(border=True):
        st.subheader("1-Hour Emergency Interview Prep Setup")
        c1, c2 = st.columns(2)
        with c1:
            company = st.text_input("Company Name", value="Infosys")
            role = st.text_input("Job Role", value=profile["target_role"])
            interview_type = st.selectbox("Primary Interview Type", ["Full Mix (Tech + HR)", "Technical", "HR", "Behavioral"])
        with c2:
            exp_idx = EXPERIENCE_LEVELS.index(profile["experience_level"]) if profile["experience_level"] in EXPERIENCE_LEVELS else 0
            experience_level = st.selectbox("Experience Level", EXPERIENCE_LEVELS, index=exp_idx)
            prep_minutes = st.select_slider(
                "Available Preparation Time (minutes)",
                options=[15, 20, 25, 30, 45, 60],
                value=25,
            )

        preview_plan = build_quick_interview_plan(company or "Company", role or "Role", experience_level, interview_type, prep_minutes)
        st.markdown("**Your Scaled Session Breakdown:**")
        cols = st.columns(5)
        for col, phase in zip(cols, preview_plan):
            with col:
                st.markdown(
                    f'<div class="phase-pill"><strong>{phase["minutes"]} min</strong><br>{phase["label"]}</div>',
                    unsafe_allow_html=True,
                )

        if st.button("Start Quick Interview Sprint", type="primary", width="stretch"):
            ok, err = validate_company_and_role(company, role)
            if not ok:
                st.error(err)
            else:
                clean_comp = clean_text(company, 100)
                clean_role = clean_text(role, 100)
                plan = build_quick_interview_plan(clean_comp, clean_role, experience_level, interview_type, prep_minutes)
                briefing = generate_quick_briefing(clean_comp, clean_role, experience_level, interview_type, ai_client)
                record_ai_fallback_status(ai_client)

                cur_lpa = float(profile.get("current_salary_lpa") or 0.0)
                exp_lpa = float(profile.get("expected_salary_lpa") or 6.5)

                session_id = create_interview_session(
                    session_type="quick",
                    category="Mixed",
                    company=clean_comp,
                    role=clean_role,
                    experience_level=experience_level,
                    personality=f"Quick Mode ({prep_minutes}m)",
                    duration_minutes=prep_minutes,
                    ai_mode=briefing.get("mode", "Demo Mode (Offline)"),
                    user_id=uid,
                )

                st.session_state.quick_state = {
                    "session_id": session_id,
                    "company": clean_comp,
                    "role": clean_role,
                    "experience_level": experience_level,
                    "interview_type": interview_type,
                    "prep_minutes": prep_minutes,
                    "plan": plan,
                    "phase_idx": 0,  # 0=briefing, 1=tech, 2=hr, 3=negotiation, 4=feedback
                    "started_ts": time.time(),
                    "briefing": briefing,
                    "tech_questions": [],
                    "tech_idx": 0,
                    "hr_questions": [],
                    "hr_idx": 0,
                    "qa_results": [],
                    "neg_init": None,
                    "neg_current_offer": 0.0,
                    "neg_transcript": [],
                    "neg_turns": 0,
                    "neg_eval": None,
                    "current_lpa": cur_lpa,
                    "expected_lpa": exp_lpa,
                    "saved_final": False,
                }
                st.rerun()

else:
    # Active Quick Interview Sprint
    top_l, top_m, top_r = st.columns([3, 2, 1])
    elapsed_min = int((time.time() - qstate["started_ts"]) // 60)
    remaining_min = max(0, qstate["prep_minutes"] - elapsed_min)
    with top_l:
        st.markdown(f"**{qstate['company']}** · {qstate['role']} ({qstate['experience_level']})")
    with top_m:
        st.caption(f"⏱️ Elapsed: {elapsed_min}m | Target Budget: {qstate['prep_minutes']}m ({remaining_min}m left)")
    with top_r:
        if st.button("Restart Sprint", width="stretch"):
            st.session_state.quick_state = None
            st.rerun()

    # Phase timeline pills
    pcols = st.columns(5)
    for idx, (col, phase) in enumerate(zip(pcols, qstate["plan"])):
        cls = "phase-pill"
        if idx < qstate["phase_idx"]:
            cls += " phase-pill-done"
        elif idx == qstate["phase_idx"]:
            cls += " phase-pill-active"
        with col:
            st.markdown(
                f'<div class="{cls}"><strong>{phase["minutes"]}m</strong> · {phase["label"]}</div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")
    phase_idx = qstate["phase_idx"]

    def _render_quick_qa_stage(
        stage_label: str,
        stage_minutes: int,
        questions_key: str,
        index_key: str,
        eval_category: str,
        next_phase: int,
    ) -> None:
        q_idx = qstate[index_key]
        q_list = qstate[questions_key]
        with st.container(border=True):
            st.subheader(f"{stage_label} ({stage_minutes} min): Question {q_idx + 1}/{len(q_list)}")
            cur_q = q_list[q_idx]
            st.caption(f"Topic: {cur_q['topic']} · Source: {cur_q.get('source', 'Demo Mode (Offline)')}")
            st.markdown(f"#### {cur_q['question']}")
            ans = st.text_area(f"Your {eval_category} Answer", key=f"quick_{index_key}_{q_idx}", height=140)
            if st.button(f"Submit {eval_category} Answer", type="primary", width="stretch"):
                ok, err = validate_answer(ans, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    with st.spinner("Evaluating your response..."):
                        ev = evaluate_answer(
                            cur_q["question"],
                            ans.strip(),
                            eval_category,
                            qstate["experience_level"],
                            cur_q["topic"],
                            cur_q.get("ideal_points", ""),
                            ai_client,
                        )
                        record_ai_fallback_status(ai_client)
                    add_interview_qa(
                        qstate["session_id"],
                        len(qstate["qa_results"]) + 1,
                        cur_q["topic"],
                        cur_q["question"],
                        ans.strip(),
                        ev,
                    )
                    qstate["qa_results"].append(
                        {"stage": eval_category, "question": cur_q, "answer": ans.strip(), "evaluation": ev}
                    )
                    if q_idx + 1 < len(q_list):
                        qstate[index_key] += 1
                    else:
                        qstate["phase_idx"] = next_phase
                    st.rerun()

    # Phase 0: Company & Role Briefing
    if phase_idx == 0:
        b = qstate["briefing"]
        with st.container(border=True):
            st.subheader(f"Stage 1 ({qstate['plan'][0]['minutes']} min): Company & Role Briefing")
            st.caption(f"Briefing Mode: {b.get('mode', 'Demo Mode (Offline)')}")
            st.markdown("**Likely Role Assessment Focus:**")
            for item in b.get("role_focus", []):
                st.markdown(f"- {item}")
            st.markdown("**Pre-Call Rapid Checklist:**")
            for item in b.get("top_checklist", []):
                st.markdown(f"- {item}")
            st.info(f"**60-Second Intro Template:** {b.get('opening_pitch_tip', '')}")
            if st.button("Proceed to Technical Questions →", type="primary"):
                qstate["phase_idx"] = 1
                st.rerun()

    # Phase 1: Technical Questions (lazy-loaded on stage entry)
    elif phase_idx == 1:
        if not qstate["tech_questions"]:
            with st.spinner("Generating technical questions for this stage..."):
                tq1 = generate_question("Technical", qstate["experience_level"], "Technical interviewer", qstate["company"], qstate["role"], [], 1, ai_client)
                tq2 = generate_question("Technical", qstate["experience_level"], "Experienced senior interviewer", qstate["company"], qstate["role"], [tq1["question"]], 2, ai_client)
                qstate["tech_questions"] = [tq1, tq2]
                record_ai_fallback_status(ai_client)
        _render_quick_qa_stage("Stage 2", qstate["plan"][1]["minutes"], "tech_questions", "tech_idx", "Technical", 2)

    # Phase 2: HR & Behavioral Questions (lazy-loaded on stage entry)
    elif phase_idx == 2:
        if not qstate["hr_questions"]:
            with st.spinner("Generating HR & behavioral questions for this stage..."):
                hr_cat = "Behavioral" if qstate["interview_type"] == "Behavioral" else "HR"
                hq1 = generate_question(hr_cat, qstate["experience_level"], "HR interviewer", qstate["company"], qstate["role"], [], 1, ai_client)
                hq2 = generate_question("Behavioral", qstate["experience_level"], "Friendly interviewer", qstate["company"], qstate["role"], [hq1["question"]], 2, ai_client)
                qstate["hr_questions"] = [hq1, hq2]
                record_ai_fallback_status(ai_client)
        _render_quick_qa_stage("Stage 3", qstate["plan"][2]["minutes"], "hr_questions", "hr_idx", "Behavioral", 3)

    # Phase 3: Quick Salary Negotiation Simulation (lazy-loaded on stage entry)
    elif phase_idx == 3:
        if qstate["neg_init"] is None:
            with st.spinner("Preparing rapid salary negotiation scenario..."):
                neg_init = start_negotiation(
                    qstate["company"],
                    qstate["role"],
                    qstate["experience_level"],
                    "Collaborative HR Partner",
                    qstate["current_lpa"],
                    qstate["expected_lpa"],
                    ai_client,
                )
                qstate["neg_init"] = neg_init
                qstate["neg_current_offer"] = neg_init["initial_offer_lpa"]
                qstate["neg_transcript"] = [{"role": "recruiter", "content": neg_init["recruiter_message"]}]
                record_ai_fallback_status(ai_client)
        with st.container(border=True):
            st.subheader(f"Stage 4 ({qstate['plan'][3]['minutes']} min): Rapid Salary Negotiation")
            c1, c2, c3 = st.columns(3)
            c1.metric("Current CTC", f"{qstate['current_lpa']:.1f} LPA")
            c2.metric("Offer on Table", f"{qstate['neg_current_offer']:.2f} LPA")
            c3.metric("Your Target", f"{qstate['expected_lpa']:.1f} LPA")

            for msg in qstate["neg_transcript"]:
                with st.chat_message("assistant" if msg["role"] == "recruiter" else "user"):
                    st.write(msg["content"])

            if qstate["neg_turns"] == 0 and qstate["neg_init"].get("tips"):
                st.info("**Quick Tip:** " + qstate["neg_init"]["tips"][0])

            reply = st.text_area("Your Counteroffer / Response to HR", key=f"qneg_{qstate['neg_turns']}", height=110)
            col_send, col_finish = st.columns([2, 1])
            with col_send:
                if st.button("Send Counteroffer", type="primary", width="stretch"):
                    ok, err = validate_answer(reply, min_words=4)
                    if not ok:
                        st.error(err)
                    else:
                        qstate["neg_transcript"].append({"role": "candidate", "content": reply.strip()})
                        with st.spinner("Evaluating your counteroffer..."):
                            resp = respond_to_candidate(
                                company=qstate["company"],
                                role=qstate["role"],
                                experience_level=qstate["experience_level"],
                                persona="Collaborative HR Partner",
                                current_salary_lpa=qstate["current_lpa"],
                                expected_salary_lpa=qstate["expected_lpa"],
                                current_offer_lpa=qstate["neg_current_offer"],
                                max_stretch_lpa=qstate["neg_init"]["max_stretch_lpa"],
                                history=qstate["neg_transcript"],
                                candidate_message=reply.strip(),
                                turn_number=qstate["neg_turns"] + 1,
                                ai_client=ai_client,
                            )
                            record_ai_fallback_status(ai_client)
                        qstate["neg_current_offer"] = resp["new_offer_lpa"]
                        qstate["neg_transcript"].append({"role": "recruiter", "content": resp["recruiter_message"]})
                        qstate["neg_turns"] += 1
                        if qstate["neg_turns"] >= 2 or resp.get("deal_status") == "accepted":
                            qstate["phase_idx"] = 4
                        st.rerun()
            with col_finish:
                if st.button("Move to Final Feedback →", width="stretch", disabled=(qstate["neg_turns"] == 0)):
                    qstate["phase_idx"] = 4
                    st.rerun()

    # Phase 4: Final Feedback & Persistence
    else:
        if qstate["neg_eval"] is None:
            with st.spinner("Generating final sprint feedback..."):
                qstate["neg_eval"] = evaluate_negotiation(
                    company=qstate["company"],
                    role=qstate["role"],
                    experience_level=qstate["experience_level"],
                    persona="Collaborative HR Partner",
                    current_salary_lpa=qstate["current_lpa"],
                    expected_salary_lpa=qstate["expected_lpa"],
                    initial_offer_lpa=qstate["neg_init"]["initial_offer_lpa"],
                    final_offer_lpa=qstate["neg_current_offer"],
                    transcript=qstate["neg_transcript"],
                    ai_client=ai_client,
                )
                record_ai_fallback_status(ai_client)

        qa_scores = [item["evaluation"]["overall_score"] for item in qstate["qa_results"]]
        neg_score = float(qstate["neg_eval"]["overall_score"])
        all_scores = qa_scores + [neg_score]
        overall_sprint = round(sum(all_scores) / max(1, len(all_scores)), 2)

        if not qstate["saved_final"]:
            summary_txt = f"Quick Interview Sprint ({qstate['prep_minutes']}m) for {qstate['role']} at {qstate['company']}: avg {overall_sprint}/10."
            sprint_mode = qstate["qa_results"][0]["evaluation"].get("mode", "Demo Mode (Offline)") if qstate["qa_results"] else "Demo Mode (Offline)"
            update_interview_session_score(qstate["session_id"], overall_sprint, summary_txt, ai_mode=sprint_mode, user_id=uid)
            save_negotiation_session(
                company=qstate["company"],
                role=qstate["role"],
                experience_level=qstate["experience_level"],
                persona="Collaborative HR Partner (Quick Mode)",
                current_salary_lpa=qstate["current_lpa"],
                expected_salary_lpa=qstate["expected_lpa"],
                initial_offer_lpa=qstate["neg_init"]["initial_offer_lpa"],
                final_offer_lpa=qstate["neg_current_offer"],
                scores=qstate["neg_eval"],
                feedback_summary=qstate["neg_eval"]["summary"],
                transcript=qstate["neg_transcript"],
                user_id=uid,
            )
            qstate["saved_final"] = True

        st.success(f"Stage 5 ({qstate['plan'][4]['minutes']} min): Quick Interview Sprint Complete & Saved!")
        m1, m2, m3 = st.columns(3)
        m1.metric("Overall Readiness Score", f"{overall_sprint} / 10")
        m2.metric("Q&A Average", f"{round(sum(qa_scores)/max(1,len(qa_scores)), 1)} / 10")
        m3.metric("Negotiation Score", f"{neg_score} / 10")

        st.markdown("### Answer Evaluations")
        for idx, item in enumerate(qstate["qa_results"], start=1):
            with st.expander(f"{item['stage']} Q{idx}: {item['question']['topic']} ({item['evaluation']['overall_score']}/10)"):
                st.write(f"**Q:** {item['question']['question']}")
                st.write(f"**Your Answer:** {item['answer']}")
                render_evaluation_card(item["evaluation"], title=f"{item['stage']} Feedback")

        with st.container(border=True):
            st.subheader("Negotiation Mini-Round Feedback")
            st.caption(f"Evaluator Mode: {qstate['neg_eval'].get('mode', 'Demo Mode (Offline)')}")
            st.write(qstate["neg_eval"]["summary"])
            st.caption(qstate["neg_eval"]["disclaimer"])
