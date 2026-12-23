"""Page 2: Adaptive AI Mock Interview with dynamic difficulty, memory, and 6-skill feedback."""

from __future__ import annotations

import streamlit as st

from config import (
    DIFFICULTY_LEVELS,
    EXPERIENCE_LEVELS,
    INTERVIEW_CATEGORIES,
    INTERVIEWER_PERSONALITIES,
)
from database.db import (
    add_interview_qa,
    create_interview_session,
    fetch_all_qa,
    fetch_challenges,
    fetch_interview_sessions,
    fetch_negotiation_sessions,
    get_user_profile,
    update_interview_session_score,
)
from modules.coach_engine import build_user_memory_context
from modules.interviewer import (
    get_interviewer_intro,
    next_interview_step,
    summarize_interview_session,
)
from modules.question_generator import generate_question
from modules.career_intelligence import generate_jd_questions
from modules.resume_analyzer import generate_resume_questions
from utils.voice_helper import (
    VOICE_PRIVACY_NOTICE,
    analyze_transcript_pacing,
    transcribe_audio_bytes,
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

st.title("🎤 AI Mock Interview")
render_mode_badge()
st.caption("Practice Technical, HR, Behavioral, or Situational interviews with adaptive difficulty, cross-session memory, and follow-up probing.")
render_ai_fallback_banner()

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)
ai_client = get_active_ai_client()
memory = build_user_memory_context(
    fetch_interview_sessions(user_id=uid),
    fetch_all_qa(user_id=uid),
    fetch_negotiation_sessions(user_id=uid),
    fetch_challenges(user_id=uid),
)

if "mock_state" not in st.session_state:
    st.session_state.mock_state = None

state = st.session_state.mock_state

if state is None:
    with st.container(border=True):
        st.subheader("Configure Your Mock Interview")
        st.info(
            f"**AI Memory Active:** Current Skill Level: **{memory['skill_level']}** · "
            f"Recommended Difficulty: **{memory['recommended_difficulty']}** · "
            f"Priority Focus: **{memory['weakest_skill']}** (avoiding {len(memory['asked_questions_history'])} previously asked questions)."
        )
        col1, col2 = st.columns(2)
        with col1:
            company = st.text_input("Target Company", value="TCS / Product Startup")
            role = st.text_input("Target Job Role", value=profile["target_role"])
            category = st.selectbox("Interview Category", INTERVIEW_CATEGORIES)
        with col2:
            exp_idx = EXPERIENCE_LEVELS.index(profile["experience_level"]) if profile["experience_level"] in EXPERIENCE_LEVELS else 0
            experience_level = st.selectbox("Experience Level", EXPERIENCE_LEVELS, index=exp_idx)
            personality = st.selectbox("Interviewer Personality", list(INTERVIEWER_PERSONALITIES.keys()))
            num_questions = st.slider("Number of Questions", min_value=3, max_value=8, value=4)

        c_d, c_f = st.columns(2)
        with c_d:
            diff_idx = DIFFICULTY_LEVELS.index(memory["recommended_difficulty"]) if memory["recommended_difficulty"] in DIFFICULTY_LEVELS else 1
            starting_difficulty = st.selectbox("Starting Difficulty (auto-adapts during interview)", DIFFICULTY_LEVELS, index=diff_idx)
        with c_f:
            adaptive_followup = st.checkbox(
                "Enable context-aware follow-up questions & incomplete/off-topic probing",
                value=True,
            )

        resume_data = st.session_state.get("resume_data")
        use_resume = False
        if resume_data and resume_data.get("ok"):
            default_res_chk = bool(st.session_state.get("use_resume_for_mock", False))
            use_resume = st.checkbox(
                f"Personalize questions from loaded resume (`{resume_data['filename']}`)",
                value=default_res_chk,
            )
            if use_resume:
                ext_skills = ", ".join(resume_data["extracted"].get("skills", [])[:6]) or "general skills"
                st.success(f"Resume-personalized mode active — focusing on projects, contributions, and skills ({ext_skills}).")

        jd_for_mock = st.text_area(
            "Optional: Paste Job Description for JD-Based Interview Questions",
            height=80,
            key="mock_jd_input",
            placeholder="Paste required skills/responsibilities to tailor interview questions directly to a target role...",
        )

        persona_detail = INTERVIEWER_PERSONALITIES[personality]
        st.caption(f"**{personality}:** {persona_detail['tone']} — {persona_detail['style']}")

        if st.button("Start Interview Session", type="primary", width="stretch"):
            ok, msg = validate_company_and_role(company, role)
            if not ok:
                st.error(msg)
            else:
                clean_company = clean_text(company, 100)
                clean_role = clean_text(role, 100)
                prior_asked = list(memory["asked_questions_history"])
                planned_qs: list[dict[str, str]] = []
                session_kind = "mock"
                if jd_for_mock and jd_for_mock.strip():
                    planned_qs = generate_jd_questions(
                        jd_text=jd_for_mock.strip(),
                        target_role=clean_role,
                        experience_level=experience_level,
                        num_questions=num_questions,
                        difficulty=starting_difficulty,
                        ai_client=ai_client,
                    )
                    first_q = planned_qs[0]
                    session_kind = "jd_mock"
                elif use_resume and resume_data and resume_data.get("ok"):
                    planned_qs = generate_resume_questions(
                        extracted=resume_data["extracted"],
                        target_role=clean_role,
                        experience_level=experience_level,
                        num_questions=num_questions,
                        difficulty=starting_difficulty,
                        ai_client=ai_client,
                    )
                    first_q = planned_qs[0]
                    session_kind = "resume_mock"
                else:
                    first_q = generate_question(
                        category=category,
                        experience_level=experience_level,
                        personality=personality,
                        company=clean_company,
                        role=clean_role,
                        asked_questions=prior_asked,
                        question_number=1,
                        ai_client=ai_client,
                        difficulty=starting_difficulty,
                    )
                record_ai_fallback_status(ai_client)
                session_id = create_interview_session(
                    session_type=session_kind,
                    category=category,
                    company=clean_company,
                    role=clean_role,
                    experience_level=experience_level,
                    personality=personality,
                    duration_minutes=num_questions * 4,
                    ai_mode=first_q.get("source", "Demo Mode (Offline)"),
                    user_id=uid,
                )
                st.session_state.mock_state = {
                    "session_id": session_id,
                    "company": clean_company,
                    "role": clean_role,
                    "category": category,
                    "experience_level": experience_level,
                    "personality": personality,
                    "total_questions": num_questions,
                    "adaptive_followup": adaptive_followup,
                    "difficulty": starting_difficulty,
                    "difficulty_note": "",
                    "planned_questions": planned_qs[1:] if len(planned_qs) > 1 else [],
                    "current_number": 1,
                    "intro": get_interviewer_intro(category, experience_level, personality, clean_company, clean_role),
                    "current_question": first_q,
                    "asked_questions": prior_asked + [first_q["question"]],
                    "history": [],
                    "completed": False,
                }
                st.rerun()

else:
    top_l, top_r = st.columns([4, 1])
    with top_l:
        st.markdown(
            f"**{state['company']}** · {state['role']} · *{state['category']}* · "
            f"{state['personality']} · Difficulty: **{state.get('difficulty', 'Medium')}**"
        )
    with top_r:
        if st.button("New Interview", width="stretch"):
            st.session_state.mock_state = None
            st.rerun()

    progress_val = min(1.0, len(state["history"]) / max(1, state["total_questions"]))
    st.progress(progress_val, text=f"Progress: {len(state['history'])} / {state['total_questions']} questions answered")

    st.info(state["intro"])
    if state.get("difficulty_note"):
        st.caption(f"Adaptive Difficulty Update: {state['difficulty_note']}")

    for idx, item in enumerate(state["history"], start=1):
        with st.expander(f"Q{idx}: {item['question']['topic']} — Score {item['evaluation']['overall_score']}/10", expanded=(idx == len(state["history"]) and not state["completed"])):
            st.markdown(f"**Question:** {item['question']['question']}")
            st.markdown(f"**Your Answer:** {item['answer']}")
            if item.get("reaction"):
                st.caption(f"Interviewer: \"{item['reaction']}\"")
            render_evaluation_card(item["evaluation"], title=f"Question {idx} Feedback")

    if not state["completed"] and state["current_question"]:
        cur_q = state["current_question"]
        with st.container(border=True):
            is_fu = cur_q.get("is_followup") == "true"
            badge_txt = " · Context-Aware Follow-up" if is_fu else ""
            st.markdown(f"### Question {state['current_number']} of {state['total_questions']}{badge_txt}")
            st.caption(
                f"Topic: {cur_q['topic']} · Difficulty: {cur_q.get('difficulty', state.get('difficulty', 'Medium'))} · "
                f"Source: {cur_q.get('source', 'Demo Mode (Offline)')}"
            )
            st.markdown(f"#### {cur_q['question']}")

            answer_key = f"mock_answer_{state['session_id']}_{state['current_number']}"
            with st.expander("🎙️ Voice Answer Input (Optional Speech-to-Text)", expanded=False):
                st.caption(VOICE_PRIVACY_NOTICE)
                consent_ok = st.checkbox(
                    "I consent to temporary in-memory audio transcription (raw audio is never stored).",
                    key=f"voice_consent_{state['session_id']}_{state['current_number']}",
                )
                if consent_ok and hasattr(st, "audio_input"):
                    rec = st.audio_input("Record your answer", key=f"audio_{state['session_id']}_{state['current_number']}")
                    dur_sec = st.number_input("Optional speaking duration (seconds, for WPM pace)", min_value=0.0, max_value=600.0, value=0.0, step=5.0, key=f"dur_{state['session_id']}_{state['current_number']}")
                    vc1, vc2 = st.columns(2)
                    with vc1:
                        if rec is not None and st.button("Transcribe Into Answer Box", key=f"tx_btn_{state['session_id']}_{state['current_number']}", width="stretch"):
                            with st.spinner("Transcribing audio in-memory..."):
                                tx = transcribe_audio_bytes(
                                    rec.getvalue(),
                                    mime_type=getattr(rec, "type", "audio/wav") or "audio/wav",
                                    ai_client=ai_client,
                                    language=str(st.session_state.get("coaching_language", "English")),
                                )
                            if tx["ok"]:
                                st.session_state[answer_key] = tx["text"]
                                pace = analyze_transcript_pacing(tx["text"], dur_sec if dur_sec > 0 else None)
                                st.success(f"Transcribed ({tx['mode']}) · {pace['word_count']} words · Fillers: {pace['filler_count']}" + (f" · {pace['wpm']} WPM" if pace['wpm'] else ""))
                                st.caption(pace["pace_note"])
                            else:
                                st.warning(tx["error"])
                    with vc2:
                        if st.button("Clear Transcript", key=f"tx_clr_{state['session_id']}_{state['current_number']}", width="stretch"):
                            st.session_state[answer_key] = ""
                            st.info("Transcript cleared from session.")
                elif consent_ok:
                    st.info("Your Streamlit build does not expose `st.audio_input`; please use the text input below.")

            answer_text = st.text_area(
                "Your Answer",
                key=answer_key,
                height=150,
                placeholder="Write your answer clearly. For behavioral/situational questions, use Situation → Task → Action → Result.",
            )

            col_sub, col_end = st.columns([3, 1])
            with col_sub:
                submit_clicked = st.button("Submit Answer & Evaluate", type="primary", width="stretch")
            with col_end:
                end_early = st.button("Finish Session Now", width="stretch", disabled=(len(state["history"]) == 0))

            if submit_clicked:
                ok, err = validate_answer(answer_text, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    with st.spinner("Evaluating your answer and adapting difficulty..."):
                        next_num = state["current_number"] + 1
                        step = next_interview_step(
                            category=state["category"],
                            experience_level=state["experience_level"],
                            personality=state["personality"],
                            company=state["company"],
                            role=state["role"],
                            current_question=cur_q,
                            candidate_answer=answer_text.strip(),
                            asked_questions=state["asked_questions"],
                            next_question_number=next_num,
                            total_questions=state["total_questions"],
                            ai_client=ai_client,
                            previous_qa=state["history"],
                            adaptive_followup=state.get("adaptive_followup", True),
                            current_difficulty=state.get("difficulty", "Medium"),
                            planned_questions=state.get("planned_questions"),
                        )
                        add_interview_qa(
                            session_id=state["session_id"],
                            question_number=state["current_number"],
                            topic=cur_q["topic"],
                            question_text=cur_q["question"],
                            answer_text=answer_text.strip(),
                            evaluation=step["evaluation"],
                        )
                        state["history"].append(
                            {
                                "question": cur_q,
                                "answer": answer_text.strip(),
                                "evaluation": step["evaluation"],
                                "reaction": step["interviewer_reaction"],
                            }
                        )
                        state["difficulty"] = step.get("next_difficulty", state.get("difficulty", "Medium"))
                        state["difficulty_note"] = step.get("difficulty_note", "")
                        if step["next_question"]:
                            state["current_number"] = next_num
                            state["current_question"] = step["next_question"]
                            state["asked_questions"].append(step["next_question"]["question"])
                        else:
                            summary = summarize_interview_session(state["history"], ai_client=ai_client)
                            update_interview_session_score(
                                state["session_id"],
                                summary["overall_score"],
                                summary["summary"],
                                ai_mode=summary.get("mode"),
                                user_id=uid,
                            )
                            state["summary"] = summary
                            state["completed"] = True
                            state["current_question"] = None
                        record_ai_fallback_status(ai_client)
                        st.rerun()

            if end_early and state["history"]:
                summary = summarize_interview_session(state["history"], ai_client=ai_client)
                update_interview_session_score(
                    state["session_id"],
                    summary["overall_score"],
                    summary["summary"],
                    ai_mode=summary.get("mode"),
                    user_id=uid,
                )
                state["summary"] = summary
                state["completed"] = True
                state["current_question"] = None
                record_ai_fallback_status(ai_client)
                st.rerun()

    if state["completed"]:
        summary = state.get("summary") or summarize_interview_session(state["history"], ai_client=ai_client)
        st.success("Interview Session Completed & Saved to SQLite Performance History!")
        with st.container(border=True):
            st.subheader("Final Session Summary")
            st.caption(f"Summary Mode: {summary.get('mode', 'Demo Mode (Offline)')}")
            st.metric("Session Average Score", f"{summary['overall_score']} / 10")
            dims = summary.get("dimension_averages") or {}
            if dims:
                items = list(dims.items())
                row1 = st.columns(4)
                for idx, (d_name, d_val) in enumerate(items[:4]):
                    row1[idx].metric(d_name, f"{d_val}/10")
                if len(items) > 4:
                    row2 = st.columns(len(items) - 4)
                    for idx, (d_name, d_val) in enumerate(items[4:]):
                        row2[idx].metric(d_name, f"{d_val}/10")

            st.write(summary["summary"])
            c_a, c_b = st.columns(2)
            with c_a:
                st.markdown("**Top Strengths**")
                for s in summary.get("top_strengths", []):
                    st.markdown(f"- {s}")
            with c_b:
                st.markdown("**Priority Focus Areas**")
                for w in summary.get("focus_areas", []):
                    st.markdown(f"- {w}")

            if summary.get("recommendations"):
                st.markdown("**Personalized Recommendations for Weaker Areas**")
                for r in summary["recommendations"]:
                    st.markdown(f"- {r}")

            if summary.get("sample_improved_answer"):
                with st.expander("Example Improved Answer from Session"):
                    st.write(summary["sample_improved_answer"])

            if summary.get("next_recommended_challenge"):
                st.info(f"**Next Recommended Challenge:** {summary['next_recommended_challenge']}")

        if st.button("View Performance Analytics", type="primary"):
            st.switch_page("pages/performance.py")
