"""Page 5: Interactive AI Negotiation Simulator (Salary, Offer, Conflict, Deadline, Collaboration, Disagreement)."""

from __future__ import annotations

import streamlit as st

from config import EXPERIENCE_LEVELS, NEGOTIATION_SCENARIOS, RECRUITER_PERSONAS
from database.db import get_user_profile, save_negotiation_session
from modules.negotiation import (
    NEGOTIATION_DISCLAIMER,
    build_batna_zopa_guide,
    compare_compensation_packages,
    evaluate_negotiation,
    is_workplace_scenario,
    respond_to_candidate,
    start_negotiation,
)
from utils.ui_helpers import (
    get_active_ai_client,
    get_current_user_id,
    record_ai_fallback_status,
    render_ai_fallback_banner,
    render_mode_badge,
)
from utils.validators import clean_text, validate_answer, validate_company_and_role, validate_salary_inputs

st.title("💼 AI Negotiation Coach")
render_mode_badge()
st.caption("Practice salary & job offer negotiations plus workplace conflict, project deadlines, team collaboration, and professional disagreements.")
render_ai_fallback_banner()

st.info(NEGOTIATION_DISCLAIMER, icon="ℹ️")

uid = get_current_user_id()
profile = get_user_profile(user_id=uid)
ai_client = get_active_ai_client()

if "neg_state" not in st.session_state:
    st.session_state.neg_state = None

nstate = st.session_state.neg_state

if nstate is None:
    with st.container(border=True):
        st.subheader("Configure Negotiation Scenario")
        scenario_type = st.selectbox("Negotiation Scenario", list(NEGOTIATION_SCENARIOS.keys()))
        s_meta = NEGOTIATION_SCENARIOS[scenario_type]
        workplace = is_workplace_scenario(scenario_type)
        st.caption(f"**Scenario Focus:** {s_meta['description']} (*{s_meta['focus']}*)")

        c1, c2 = st.columns(2)
        with c1:
            company = st.text_input("Company / Team Name", value="Razorpay")
            role = st.text_input("Your Role", value=profile["target_role"])
            exp_idx = EXPERIENCE_LEVELS.index(profile["experience_level"]) if profile["experience_level"] in EXPERIENCE_LEVELS else 0
            experience_level = st.selectbox("Experience Level", EXPERIENCE_LEVELS, index=exp_idx)
        with c2:
            if not workplace:
                current_salary = st.number_input(
                    "Current Salary (LPA — enter 0 if Fresher)",
                    min_value=0.0,
                    max_value=250.0,
                    value=float(profile.get("current_salary_lpa") or 0.0),
                    step=0.5,
                )
                expected_salary = st.number_input(
                    "Expected Salary (LPA)",
                    min_value=1.0,
                    max_value=300.0,
                    value=max(1.0, float(profile.get("expected_salary_lpa") or 6.5)),
                    step=0.5,
                )
            else:
                current_salary = 0.0
                expected_salary = 90.0
                st.info("Workplace alignment mode tracks **Resolution Alignment (%)** and evaluates persuasion, reasoning, listening, and flexibility.")
            persona = st.selectbox("Counterpart Personality", list(RECRUITER_PERSONAS.keys()))

        p_meta = RECRUITER_PERSONAS[persona]
        st.caption(f"**{persona}:** {p_meta['description']} ({p_meta['tone']})")

        if st.button("Start Negotiation Simulation", type="primary", width="stretch"):
            ok_cr, err_cr = validate_company_and_role(company, role)
            ok_sal, err_sal = (True, "") if workplace else validate_salary_inputs(current_salary, expected_salary)
            if not ok_cr:
                st.error(err_cr)
            elif not ok_sal:
                st.error(err_sal)
            else:
                c_clean = clean_text(company, 100)
                r_clean = clean_text(role, 100)
                init_data = start_negotiation(
                    company=c_clean,
                    role=r_clean,
                    experience_level=experience_level,
                    persona=persona,
                    current_salary_lpa=current_salary,
                    expected_salary_lpa=expected_salary,
                    ai_client=ai_client,
                    scenario_type=scenario_type,
                )
                record_ai_fallback_status(ai_client)
                st.session_state.neg_state = {
                    "scenario_type": scenario_type,
                    "is_workplace": init_data["is_workplace"],
                    "company": c_clean,
                    "role": r_clean,
                    "experience_level": experience_level,
                    "persona": persona,
                    "current_salary": current_salary,
                    "expected_salary": expected_salary,
                    "initial_offer": init_data["initial_offer_lpa"],
                    "current_offer": init_data["current_offer_lpa"],
                    "max_stretch": init_data["max_stretch_lpa"],
                    "mode": init_data.get("mode", "Demo Mode (Offline)"),
                    "strategy_detected": "neutral",
                    "transcript": [{"role": "recruiter", "content": init_data["recruiter_message"]}],
                    "tips": init_data["tips"],
                    "suggested": init_data["suggested_responses"],
                    "turns": 0,
                    "completed": False,
                    "evaluation": None,
                    "draft_reply": "",
                }
                st.rerun()

else:
    top_l, top_r = st.columns([4, 1])
    with top_l:
        st.markdown(
            f"**{nstate['scenario_type']}** · {nstate['company']} ({nstate['role']}) · "
            f"*{nstate['persona']}* · `{nstate.get('mode', 'Demo Mode (Offline)')}`"
        )
    with top_r:
        if st.button("New Scenario", width="stretch"):
            st.session_state.neg_state = None
            st.rerun()

    workplace = nstate.get("is_workplace", False)
    m1, m2, m3, m4 = st.columns(4)
    if workplace:
        delta_align = round(nstate["current_offer"] - nstate["initial_offer"], 1)
        m1.metric("Scenario Mode", "Workplace")
        m2.metric("Initial Alignment", f"{nstate['initial_offer']:.0f}%")
        m3.metric("Alignment Progress", f"{nstate['current_offer']:.0f}%", delta=f"+{delta_align:.0f}%" if delta_align > 0 else "0%")
        m4.metric("Target Alignment", "90%+")
    else:
        m1.metric("Current CTC", f"{nstate['current_salary']:.2f} LPA")
        m2.metric("Initial Offer", f"{nstate['initial_offer']:.2f} LPA")
        delta_offer = round(nstate["current_offer"] - nstate["initial_offer"], 2)
        m3.metric("Offer on Table", f"{nstate['current_offer']:.2f} LPA", delta=f"+{delta_offer:.2f} LPA" if delta_offer > 0 else "0.00 LPA")
        m4.metric("Your Target", f"{nstate['expected_salary']:.2f} LPA")

    st.markdown("---")
    chat_col, coach_col = st.columns([3, 2])

    with chat_col:
        st.subheader("Negotiation Dialogue")
        for msg in nstate["transcript"]:
            if msg["role"] == "recruiter":
                with st.chat_message("assistant", avatar="🤝"):
                    st.markdown(msg["content"])
            else:
                with st.chat_message("user", avatar="🧑"):
                    st.markdown(msg["content"])

        if not nstate["completed"]:
            reply_box_key = f"neg_reply_box_{nstate['turns']}"
            if nstate.get("draft_reply") and reply_box_key not in st.session_state:
                st.session_state[reply_box_key] = nstate["draft_reply"]
                nstate["draft_reply"] = ""

            candidate_msg = st.text_area(
                "Your Negotiation Response",
                key=reply_box_key,
                height=120,
                placeholder="Acknowledge the counterpart's constraint, justify with evidence/data, and propose a constructive win-win trade-off.",
            )

            b1, b2 = st.columns([2, 1])
            with b1:
                send_btn = st.button("Send Response", type="primary", width="stretch")
            with b2:
                finish_btn = st.button("Finish & Evaluate", width="stretch", disabled=(nstate["turns"] == 0))

            if send_btn:
                ok, err = validate_answer(candidate_msg, min_words=4)
                if not ok:
                    st.error(err)
                else:
                    with st.spinner("Adapting counterpart response..."):
                        resp = respond_to_candidate(
                            company=nstate["company"],
                            role=nstate["role"],
                            experience_level=nstate["experience_level"],
                            persona=nstate["persona"],
                            current_salary_lpa=nstate["current_salary"],
                            expected_salary_lpa=nstate["expected_salary"],
                            current_offer_lpa=nstate["current_offer"],
                            max_stretch_lpa=nstate["max_stretch"],
                            history=nstate["transcript"],
                            candidate_message=candidate_msg.strip(),
                            turn_number=nstate["turns"] + 1,
                            ai_client=ai_client,
                            scenario_type=nstate["scenario_type"],
                        )
                        nstate["transcript"].append({"role": "candidate", "content": candidate_msg.strip()})
                        nstate["transcript"].append({"role": "recruiter", "content": resp["recruiter_message"]})
                        nstate["current_offer"] = resp["new_offer_lpa"]
                        nstate["mode"] = resp.get("mode", nstate.get("mode", "Demo Mode (Offline)"))
                        nstate["strategy_detected"] = resp.get("strategy_detected", "neutral")
                        nstate["tips"] = resp.get("tips", [])
                        nstate["suggested"] = resp.get("suggested_responses", [])
                        nstate["turns"] += 1
                        record_ai_fallback_status(ai_client)
                        if resp.get("deal_status") == "accepted":
                            finish_btn = True
                        else:
                            st.rerun()

            if finish_btn and nstate["turns"] > 0:
                with st.spinner("Scoring your 6 negotiation dimensions..."):
                    ev = evaluate_negotiation(
                        company=nstate["company"],
                        role=nstate["role"],
                        experience_level=nstate["experience_level"],
                        persona=nstate["persona"],
                        current_salary_lpa=nstate["current_salary"],
                        expected_salary_lpa=nstate["expected_salary"],
                        initial_offer_lpa=nstate["initial_offer"],
                        final_offer_lpa=nstate["current_offer"],
                        transcript=nstate["transcript"],
                        ai_client=ai_client,
                        scenario_type=nstate["scenario_type"],
                    )
                    save_negotiation_session(
                        company=nstate["company"],
                        role=nstate["role"],
                        experience_level=nstate["experience_level"],
                        persona=nstate["persona"],
                        current_salary_lpa=nstate["current_salary"],
                        expected_salary_lpa=nstate["expected_salary"],
                        initial_offer_lpa=nstate["initial_offer"],
                        final_offer_lpa=nstate["current_offer"],
                        scores=ev,
                        feedback_summary=ev["summary"],
                        transcript=nstate["transcript"],
                        scenario_type=nstate["scenario_type"],
                        user_id=uid,
                    )
                    nstate["evaluation"] = ev
                    nstate["completed"] = True
                    record_ai_fallback_status(ai_client)
                    st.rerun()

    with coach_col:
        st.subheader("Live Negotiation Coach")
        if nstate.get("turns", 0) > 0:
            st.caption(f"Detected Strategy: `{nstate.get('strategy_detected', 'neutral').replace('_', ' ').title()}`")
        with st.container(border=True):
            st.markdown("**Tactical Tips**")
            for tip in nstate.get("tips", []):
                st.markdown(f"- {tip}")

        if not nstate["completed"] and nstate.get("suggested"):
            with st.container(border=True):
                st.markdown("**Suggested Responses (Click to Load)**")
                for idx, suggestion in enumerate(nstate["suggested"], start=1):
                    st.write(f"*{idx}. {suggestion}*")
                    if st.button(f"Use Suggestion #{idx}", key=f"use_sug_{nstate['turns']}_{idx}", width="stretch"):
                        nstate["draft_reply"] = suggestion
                        st.rerun()

    if nstate["completed"] and nstate["evaluation"]:
        ev = nstate["evaluation"]
        st.success("Negotiation Simulation Complete & Saved to History!")
        with st.container(border=True):
            st.subheader("Final Negotiation Scorecard")
            st.caption(f"Evaluator Mode: {ev.get('mode', 'Demo Mode (Offline)')}")
            st.metric("Overall Negotiation Score", f"{ev['overall_score']} / 10")
            s1, s2, s3 = st.columns(3)
            s1.metric("Persuasion", f"{ev['persuasion']}/10")
            s2.metric("Reasoning", f"{ev['reasoning']}/10")
            s3.metric("Professionalism", f"{ev['professionalism']}/10")
            s4, s5, s6 = st.columns(3)
            s4.metric("Listening", f"{ev['listening']}/10")
            s5.metric("Flexibility", f"{ev['flexibility']}/10")
            s6.metric("Negotiation Outcome", f"{ev['negotiation_outcome']}/10")

            st.write(ev["summary"])
            if ev.get("communication_feedback"):
                st.info(f"**Communication Analysis:** {ev['communication_feedback']}")
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Strengths**")
                for item in ev["strengths"]:
                    st.markdown(f"- {item}")
            with col_b:
                st.markdown("**Weaknesses & Recommendations**")
                for item in ev.get("weaknesses", []):
                    st.markdown(f"- *Gap:* {item}")
                for item in ev["improvements"]:
                    st.markdown(f"- {item}")
            if ev.get("improved_example_response"):
                with st.expander("View Example Improved Response"):
                    st.write(ev["improved_example_response"])
            if ev.get("next_recommended_challenge"):
                st.info(f"**Next Recommended Challenge:** {ev['next_recommended_challenge']}")
            st.caption(ev["disclaimer"])

st.markdown("---")
with st.expander("🧮 BATNA / ZOPA Planner & Compensation Package Comparison", expanded=False):
    st.caption(NEGOTIATION_DISCLAIMER)
    tab_bz, tab_cmp = st.tabs(["BATNA & ZOPA Worksheet", "Compare Two Offers"])
    with tab_bz:
        bc1, bc2, bc3 = st.columns(3)
        with bc1:
            bz_offer = st.number_input("Current Offer (LPA)", min_value=0.0, max_value=300.0, value=6.0, step=0.5, key="bz_offer")
        with bc2:
            bz_target = st.number_input("Your Target (LPA)", min_value=0.0, max_value=300.0, value=8.0, step=0.5, key="bz_target")
        with bc3:
            bz_walk = st.number_input("Walk-Away Minimum (LPA)", min_value=0.0, max_value=300.0, value=5.5, step=0.5, key="bz_walk")
        bz_batna = st.text_input("Your Best Alternative (BATNA)", value="Continue interviewing while building backend portfolio projects", key="bz_batna")
        bz_res = build_batna_zopa_guide(bz_offer, bz_target, bz_walk, batna_text=bz_batna)
        st.info(bz_res["recommendation"])
        st.caption(f"BATNA: {bz_res['batna_summary']}")
    with tab_cmp:
        oc1, oc2 = st.columns(2)
        with oc1:
            st.markdown("**Offer A**")
            a_base = st.number_input("Base (LPA)", 0.0, 300.0, 6.0, 0.5, key="a_base")
            a_var = st.number_input("Variable / Bonus (LPA)", 0.0, 100.0, 0.5, 0.25, key="a_var")
            a_join = st.number_input("Joining Bonus (LPA)", 0.0, 50.0, 0.5, 0.25, key="a_join")
            a_eq = st.number_input("Annual Equity Est. (LPA)", 0.0, 100.0, 0.0, 0.25, key="a_eq")
        with oc2:
            st.markdown("**Offer B**")
            b_base = st.number_input("Base (LPA)", 0.0, 300.0, 5.5, 0.5, key="b_base")
            b_var = st.number_input("Variable / Bonus (LPA)", 0.0, 100.0, 0.8, 0.25, key="b_var")
            b_join = st.number_input("Joining Bonus (LPA)", 0.0, 50.0, 1.0, 0.25, key="b_join")
            b_eq = st.number_input("Annual Equity Est. (LPA)", 0.0, 100.0, 0.5, 0.25, key="b_eq")
        comp_rows = compare_compensation_packages([
            {"label": "Offer A", "base_lpa": a_base, "variable_lpa": a_var, "joining_bonus_lpa": a_join, "annual_equity_lpa": a_eq},
            {"label": "Offer B", "base_lpa": b_base, "variable_lpa": b_var, "joining_bonus_lpa": b_join, "annual_equity_lpa": b_eq},
        ])
        st.dataframe(comp_rows, width="stretch", hide_index=True)
