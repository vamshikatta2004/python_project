"""Automated tests for AI Negotiation Coach (Phases 1-5 offline Demo Mode & Gemini abstraction)."""

from __future__ import annotations

from pathlib import Path

from config import NEGOTIATION_SCENARIOS, RECRUITER_PERSONAS
from database.db import (
    add_interview_qa,
    clear_sample_data,
    count_sessions,
    create_interview_session,
    fetch_all_qa,
    fetch_challenges,
    fetch_interview_sessions,
    fetch_negotiation_sessions,
    get_user_profile,
    init_db,
    save_negotiation_session,
    save_user_profile,
    set_challenge_status,
)
from modules.analytics import build_analytics_summary, sync_improvement_challenges
from modules.answer_evaluator import CONFIDENCE_DISCLAIMER, analyze_communication, evaluate_answer
from modules.company_research import extract_skills_from_jd, generate_company_intelligence
from modules.interviewer import next_interview_step, summarize_interview_session
from modules.negotiation import (
    NEGOTIATION_DISCLAIMER,
    evaluate_negotiation,
    respond_to_candidate,
    start_negotiation,
)
from modules.question_generator import (
    build_quick_interview_plan,
    generate_followup_question,
    generate_question,
    generate_quick_briefing,
)
from utils.ai_client import AIClient, extract_json_object
from utils.validators import (
    validate_answer,
    validate_company_and_role,
    validate_salary_inputs,
)


def test_validators():
    assert validate_company_and_role("TCS", "Software Engineer")[0] is True
    assert validate_company_and_role("A", "Role")[0] is False
    assert validate_answer("too short", min_words=4)[0] is False
    assert validate_answer("Python lists are mutable whereas tuples are immutable.", min_words=4)[0] is True
    assert validate_salary_inputs(0.0, 6.5)[0] is True
    assert validate_salary_inputs(-1.0, 6.5)[0] is False
    assert validate_salary_inputs(10.0, 0.0)[0] is False


def test_ai_client_offline_labeling():
    demo_client = AIClient(api_key="", force_demo=True)
    assert demo_client.live_enabled is False
    assert "Demo Mode" in demo_client.mode_label
    res = demo_client.generate_json_with_meta("Say hi")
    assert res.ok is False
    assert res.used_live_ai is False
    assert "Demo Mode" in res.mode_label
    connected, msg = demo_client.test_connection()
    assert connected is False
    assert "Demo Mode" in msg


def test_json_extraction():
    raw = '```json\n{"overall_score": 8.2, "strengths": ["Clear"]}\n```'
    parsed = extract_json_object(raw)
    assert parsed is not None
    assert parsed["overall_score"] == 8.2


def test_question_generator_followup_and_quick_plan():
    demo_client = AIClient(api_key="", force_demo=True)
    q1 = generate_question("Technical", "Fresher", "Friendly interviewer", "TCS", "Developer", [], 1, demo_client)
    assert q1["question"]
    assert q1["topic"]
    assert "Demo Mode" in q1["source"]

    fu = generate_followup_question(
        category="Technical",
        experience_level="1–3 years",
        personality="Technical interviewer",
        company="Razorpay",
        role="Backend Engineer",
        last_question={"topic": "REST APIs", "question": "How do you prevent duplicate orders?"},
        last_answer="I would use Redis idempotency keys and database unique constraints.",
        last_evaluation={"overall_score": 8.0, "weaknesses": []},
        asked_questions=[q1["question"]],
        ai_client=demo_client,
    )
    assert fu["is_followup"] == "true"
    assert "Demo Mode" in fu["source"]
    assert "cache" in fu["question"].lower() or "redis" in fu["question"].lower() or "concurrent" in fu["question"].lower()

    for target_mins in [15, 25, 30, 45, 60]:
        plan = build_quick_interview_plan("Infosys", "Systems Engineer", "Fresher", "Technical", target_mins)
        assert len(plan) == 5
        assert sum(p["minutes"] for p in plan) == target_mins
        assert all(p["minutes"] >= 1 for p in plan)

    briefing = generate_quick_briefing("Infosys", "Systems Engineer", "Fresher", "Technical", demo_client)
    assert len(briefing["role_focus"]) >= 2


def test_answer_evaluator_comm_analysis_and_interviewer_loop():
    demo_client = AIClient(api_key="", force_demo=True)
    weak_ans = "I guess maybe join combines tables."
    strong_ans = (
        "An INNER JOIN returns only rows with matching keys in both tables, whereas a LEFT JOIN "
        "returns all rows from the left table and NULL for unmatched right rows. For example, in our "
        "Orders and Customers query of 50,000 rows, switching to LEFT JOIN preserved 120 customers with zero orders."
    )
    comm_weak = analyze_communication(weak_ans)
    comm_strong = analyze_communication(strong_ans)
    assert comm_weak["hedging_count"] >= 1
    assert comm_strong["has_quantified_impact"] is True

    weak_eval = evaluate_answer(
        question="Explain SQL INNER JOIN vs LEFT JOIN.",
        answer=weak_ans,
        category="Technical",
        topic="SQL & Databases",
        ai_client=demo_client,
    )
    strong_eval = evaluate_answer(
        question="Explain SQL INNER JOIN vs LEFT JOIN.",
        answer=strong_ans,
        category="Technical",
        topic="SQL & Databases",
        ideal_points="Matching rows vs preserving unmatched left rows",
        ai_client=demo_client,
    )
    assert 1.0 <= weak_eval["overall_score"] <= 10.0
    assert strong_eval["overall_score"] > weak_eval["overall_score"]
    assert "Demo Mode" in strong_eval["mode"]
    assert "clarity" in strong_eval and "problem_solving" in strong_eval
    assert "does not measure vocal tone" in strong_eval["confidence_note"].lower()
    assert strong_eval["confidence_note"] == CONFIDENCE_DISCLAIMER

    step = next_interview_step(
        category="Technical",
        experience_level="Fresher",
        personality="Strict interviewer",
        company="TCS",
        role="Developer",
        current_question={"topic": "SQL", "question": "What is an index?", "ideal_points": "B-tree lookup", "is_followup": "false"},
        candidate_answer="An index speeds up SELECT lookups using a B-tree at the cost of slower writes.",
        asked_questions=["What is an index?"],
        next_question_number=2,
        total_questions=3,
        ai_client=demo_client,
        adaptive_followup=True,
    )
    assert step["next_question"] is not None
    assert step["next_question"]["is_followup"] == "true"
    assert step["interviewer_reaction"]
    summary = summarize_interview_session([{"evaluation": strong_eval}], ai_client=demo_client)
    assert summary["overall_score"] == strong_eval["overall_score"]
    assert "Communication Clarity" in summary["dimension_averages"]


def test_salary_negotiation_scenarios_and_personas():
    demo_client = AIClient(api_key="", force_demo=True)
    for scenario in NEGOTIATION_SCENARIOS:
        init_data = start_negotiation(
            company="Razorpay",
            role="Backend Engineer",
            experience_level="1–3 years",
            persona="Startup Founder / Hiring Manager",
            current_salary_lpa=8.0,
            expected_salary_lpa=12.0,
            ai_client=demo_client,
            scenario_type=scenario,
        )
        assert init_data["scenario_type"] == scenario
        assert "Demo Mode" in init_data["mode"]
        assert 3.0 <= init_data["initial_offer_lpa"] <= init_data["max_stretch_lpa"]

    assert "Startup Founder / Hiring Manager" in RECRUITER_PERSONAS

    init_data = start_negotiation(
        company="Razorpay",
        role="Backend Engineer",
        experience_level="1–3 years",
        persona="Budget-Conscious Recruiter",
        current_salary_lpa=8.0,
        expected_salary_lpa=12.0,
        ai_client=demo_client,
        scenario_type="Competing Offer Discussion",
    )
    turn = respond_to_candidate(
        company="Razorpay",
        role="Backend Engineer",
        experience_level="1–3 years",
        persona="Budget-Conscious Recruiter",
        current_salary_lpa=8.0,
        expected_salary_lpa=12.0,
        current_offer_lpa=init_data["current_offer_lpa"],
        max_stretch_lpa=init_data["max_stretch_lpa"],
        history=[{"role": "recruiter", "content": init_data["recruiter_message"]}],
        candidate_message="Razorpay is my first preference, and based on my API scaling impact and a competing offer benchmark, I am targeting 12.0 LPA.",
        turn_number=1,
        ai_client=demo_client,
        scenario_type="Competing Offer Discussion",
    )
    assert turn["new_offer_lpa"] >= init_data["current_offer_lpa"]
    assert "Demo Mode" in turn["mode"]

    final_eval = evaluate_negotiation(
        company="Razorpay",
        role="Backend Engineer",
        experience_level="1–3 years",
        persona="Budget-Conscious Recruiter",
        current_salary_lpa=8.0,
        expected_salary_lpa=12.0,
        initial_offer_lpa=init_data["initial_offer_lpa"],
        final_offer_lpa=turn["new_offer_lpa"],
        transcript=[
            {"role": "recruiter", "content": init_data["recruiter_message"]},
            {"role": "candidate", "content": "Thank you! Based on my impact and market benchmarks, I target 12 LPA."},
        ],
        ai_client=demo_client,
        scenario_type="Competing Offer Discussion",
    )
    assert 1.0 <= final_eval["overall_score"] <= 10.0
    assert "Demo Mode" in final_eval["mode"]
    assert final_eval["disclaimer"] == NEGOTIATION_DISCLAIMER


def test_company_intelligence_offline_honesty():
    demo_client = AIClient(api_key="", force_demo=True)
    jd = "Looking for a Python developer with FastAPI, PostgreSQL, Docker, and REST API skills."
    skills = extract_skills_from_jd(jd)
    assert "Python" in skills and "Docker" in skills

    intel = generate_company_intelligence(
        company="Zoho",
        role="Software Developer",
        experience_level="Fresher",
        jd_text=jd,
        attempt_live_web=False,
        ai_client=demo_client,
    )
    assert intel["verified_sources"] == []
    assert len(intel["predicted_questions"]) >= 4
    assert all("Prediction" in q["label"] for q in intel["predicted_questions"])


def test_sqlite_challenges_weekly_reports_and_analytics_roundtrip(tmp_path: Path):
    db_file = tmp_path / "test_coach.db"
    init_db(db_path=db_file, seed_if_empty=True)
    assert count_sessions(db_path=db_file) >= 5

    save_user_profile("Priya", "Data Engineer", "1–3 years", 6.0, 10.0, db_path=db_file)
    prof = get_user_profile(db_path=db_file)
    assert prof["name"] == "Priya"

    clear_sample_data(db_path=db_file)
    assert count_sessions(db_path=db_file) == 0

    sid = create_interview_session("mock", "Technical", "TCS", "Developer", "Fresher", "Friendly interviewer", 8.2, 15, "Great job", db_path=db_file)
    add_interview_qa(
        sid,
        1,
        "Python",
        "Explain decorators",
        "Functions wrapping functions.",
        {
            "overall_score": 8.2,
            "technical_correctness": 8.5,
            "communication_skills": 8.2,
            "clarity": 8.0,
            "answer_structure": 8.0,
            "problem_solving": 8.1,
            "relevance": 8.5,
            "confidence_indicators": 8.0,
            "mode": "Demo Mode (Offline Heuristic)",
            "strengths": ["Clear"],
            "weaknesses": ["Add example"],
            "improved_sample_answer": "Sample",
            "recommendations": ["Practice"],
        },
        db_path=db_file,
    )
    save_negotiation_session(
        company="TCS",
        role="Developer",
        experience_level="Fresher",
        persona="Collaborative HR Partner",
        current_salary_lpa=0.0,
        expected_salary_lpa=6.0,
        initial_offer_lpa=4.8,
        final_offer_lpa=5.4,
        scores={
            "confidence": 7.5,
            "communication": 8.0,
            "strategy": 7.5,
            "justification": 7.0,
            "counteroffer_handling": 7.5,
            "overall_score": 7.5,
            "mode": "Demo Mode (Offline Heuristic)",
        },
        feedback_summary="Good anchor.",
        transcript=[],
        scenario_type="New Job Offer Negotiation",
        db_path=db_file,
    )

    sessions = fetch_interview_sessions(db_path=db_file)
    qa_rows = fetch_all_qa(db_path=db_file)
    negs = fetch_negotiation_sessions(db_path=db_file)
    summary = build_analytics_summary(sessions, qa_rows, negs, exclude_sample=True)

    assert summary["total_interviews"] == 2
    assert summary["technical_avg"] == 8.2
    assert summary["negotiation_avg"] == 7.5
    assert summary["communication_avg"] == 8.2
    assert not summary["weekly_df"].empty
    assert not summary["monthly_df"].empty
    assert not summary["skill_trend_df"].empty
    assert "Weekly Performance Report" in summary["weekly_report"]["markdown"]

    challenges = sync_improvement_challenges(summary, db_path=db_file)
    assert len(challenges) >= 3
    first_id = challenges[0]["id"]
    set_challenge_status(first_id, "completed", db_path=db_file)
    updated = [c for c in fetch_challenges(db_path=db_file) if c["id"] == first_id][0]
    assert updated["status"] == "completed"


class _FakeGenAIResponse:
    def __init__(self, text: str) -> None:
        self.text = text


def test_live_gemini_mode_end_to_end_pipeline(monkeypatch):
    """Verify full Live Gemini Mode pipeline using a mocked google.genai SDK client."""
    import json
    import utils.ai_client as ai_mod

    class _FakeModels:
        def generate_content(self, model, contents, config=None):
            txt = contents.lower()
            if "reply with exactly: ok" in txt:
                return _FakeGenAIResponse("OK")
            if "evaluate the following candidate interview answer" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "technical_correctness": 8.6,
                            "communication_skills": 8.4,
                            "clarity": 8.5,
                            "answer_structure": 8.3,
                            "problem_solving": 8.7,
                            "relevance": 8.8,
                            "confidence_indicators": 8.2,
                            "overall_score": 8.5,
                            "strengths": ["Clear trade-offs", "Strong caching depth"],
                            "weaknesses": ["Mention TTL jitter"],
                            "communication_insight": "Concise, structured explanation with confident phrasing.",
                            "improved_sample_answer": "Use cache-aside with jittered TTL and singleflight locks.",
                            "recommendations": ["Explain stampede mitigation explicitly."],
                        }
                    )
                )
            if "response quality diagnosis:" in txt or "ask one sharp" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "topic": "Caching (Follow-up)",
                            "question": "How would your Redis cache handle stampedes under burst traffic?",
                            "ideal_points": "Singleflight lock, jittered TTL",
                        }
                    )
                )
            if "generate interview question" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "topic": "Distributed Caching",
                            "question": "How do you design a read-through cache with Redis?",
                            "ideal_points": "Cache-aside, eviction policy, TTL",
                        }
                    )
                )
            if "synthesize an end-of-interview coaching summary" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "summary": "Strong Live Gemini synthesized summary across technical and communication.",
                            "recommendations": ["Practice failure-mode drills for caching."],
                        }
                    )
                )
            if "setting up the negotiation tension" in txt or "opening the conversation" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "recruiter_message": "Welcome! We are offering 10.20 LPA to start.",
                            "tips": ["Anchor with market data."],
                            "suggested_responses": ["Thank you — I am targeting 12 LPA."],
                        }
                    )
                )
            if "recent conversation" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "recruiter_message": "We can revise to 11.40 LPA based on your impact.",
                            "new_offer_lpa": 11.4,
                            "deal_status": "ongoing",
                            "tips": ["Confirm joining bonus."],
                            "suggested_responses": ["That sounds great!"],
                        }
                    )
                )
            if "evaluate this candidate's negotiation practice session" in txt:
                return _FakeGenAIResponse(
                    json.dumps(
                        {
                            "confidence": 8.4,
                            "communication": 8.7,
                            "strategy": 8.5,
                            "justification": 8.3,
                            "counteroffer_handling": 8.6,
                            "overall_score": 8.5,
                            "strengths": ["Calm value anchoring"],
                            "improvements": ["Ask for an early 6-month review"],
                            "communication_feedback": "Polite, persuasive, and data-backed tone.",
                            "summary": "Effective negotiation increasing the offer smoothly.",
                        }
                    )
                )
            return _FakeGenAIResponse("Live response.")

    class _FakeGenAIClient:
        def __init__(self, api_key: str) -> None:
            self.api_key = api_key
            self.models = _FakeModels()

    class _FakeGenAIModule:
        Client = _FakeGenAIClient

    monkeypatch.setattr(ai_mod, "genai", _FakeGenAIModule)
    live_client = AIClient(api_key="AIzaFakeTestKeyForUnitTestOnly", model_name="gemini-4-hydrogen", force_demo=False)
    assert live_client.live_enabled is True

    connected, conn_msg = live_client.test_connection()
    assert connected is True
    assert "Connected" in conn_msg

    q1 = generate_question("Technical", "1–3 years", "Technical interviewer", "Razorpay", "Backend", [], 1, live_client)
    assert q1["source"] == "Live Gemini AI"

    step = next_interview_step(
        category="Technical",
        experience_level="1–3 years",
        personality="Technical interviewer",
        company="Razorpay",
        role="Backend",
        current_question=q1,
        candidate_answer="I would use cache-aside in Redis with TTL and fallback to Postgres.",
        asked_questions=[q1["question"]],
        next_question_number=2,
        total_questions=3,
        ai_client=live_client,
        adaptive_followup=True,
    )
    assert "Live Gemini AI" in step["evaluation"]["mode"]
    assert "Concise, structured explanation" in step["evaluation"]["communication_analysis"]["ai_communication_insight"]
    assert step["next_question"]["source"] == "Live Gemini AI"
    assert step["next_question"]["is_followup"] == "true"

    summary = summarize_interview_session([{"question": q1, "answer": "Cache-aside", "evaluation": step["evaluation"]}], ai_client=live_client)
    assert "Live Gemini AI" in summary["mode"]
    assert "Strong Live Gemini synthesized summary" in summary["summary"]

    neg_start = start_negotiation("Razorpay", "Backend", "1–3 years", "Collaborative HR Partner", 8.0, 12.0, live_client)
    assert "Live Gemini AI" in neg_start["mode"]
    neg_turn = respond_to_candidate(
        "Razorpay", "Backend", "1–3 years", "Collaborative HR Partner", 8.0, 12.0,
        neg_start["current_offer_lpa"], neg_start["max_stretch_lpa"],
        [{"role": "recruiter", "content": neg_start["recruiter_message"]}],
        "I appreciate the offer and target 12 LPA based on impact.", 1, live_client
    )
    assert "Live Gemini AI" in neg_turn["mode"]
    assert neg_turn["new_offer_lpa"] >= neg_start["current_offer_lpa"]
    neg_eval = evaluate_negotiation(
        "Razorpay", "Backend", "1–3 years", "Collaborative HR Partner", 8.0, 12.0,
        neg_start["initial_offer_lpa"], neg_turn["new_offer_lpa"],
        [{"role": "candidate", "content": "I appreciate the offer and target 12 LPA."}], live_client
    )
    assert "Live Gemini AI" in neg_eval["mode"]
    assert "Polite, persuasive" in neg_eval["communication_feedback"]


def test_live_gemini_error_redacts_key_and_falls_back_to_demo(monkeypatch):
    """Ensure API errors never leak the API key and seamlessly fall back to Demo Mode."""
    import utils.ai_client as ai_mod

    secret_key = "AIzaSuperSecretDummyKey999"

    class _FailingModels:
        def generate_content(self, model, contents, config=None):
            raise RuntimeError(f"429 RESOURCE_EXHAUSTED for key={secret_key}")

    class _FailingGenAIClient:
        def __init__(self, api_key: str) -> None:
            self.models = _FailingModels()

    class _FailingGenAIModule:
        Client = _FailingGenAIClient

    monkeypatch.setattr(ai_mod, "genai", _FailingGenAIModule)
    client = AIClient(api_key=secret_key, model_name="gemini-4-hydrogen", force_demo=False)

    connected, err_msg = client.test_connection()
    assert connected is False
    assert secret_key not in err_msg
    assert "rate limit" in err_msg.lower() or "quota" in err_msg.lower()

    # Question & evaluation must still succeed via automatic Demo Mode fallback
    q = generate_question("Technical", "Fresher", "Friendly interviewer", "TCS", "Developer", [], 1, client)
    assert "Demo Mode" in q["source"]
    ev = evaluate_answer("What is Python?", "Python is an interpreted high-level language with dynamic typing.", ai_client=client)
    assert "Demo Mode" in ev["mode"]
    assert secret_key not in (client.last_error or "")


def test_dual_ai_mode_config_and_progress_preservation(tmp_path: Path, monkeypatch):
    """Verify Dual AI mode switching, missing-key auto-fallback, and SQLite ai_mode tracking."""
    import config as cfg

    fake_env = tmp_path / ".env"
    monkeypatch.setattr(cfg, "ENV_PATH", fake_env)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.delenv("DEMO_MODE", raising=False)

    # Selecting Live Gemini AI without a key must report Live configured, yet is_demo_mode auto-falls back to True
    cfg.save_env_settings(api_key="", model_name="gemini-4-hydrogen", ai_mode="Live Gemini AI")
    assert cfg.get_configured_mode() == "Live Gemini AI"
    assert cfg.is_demo_mode() is True

    # Selecting Offline Demo Mode explicitly forces Demo Mode even if a key is provided
    cfg.save_env_settings(api_key="AIzaDummyPresentKey", model_name="gemini-4-hydrogen", ai_mode="Offline Demo Mode")
    assert cfg.get_configured_mode() == "Offline Demo Mode"
    assert cfg.is_demo_mode() is True

    # Switching back to Live Gemini AI with key enables Live Mode
    cfg.save_env_settings(api_key="AIzaDummyPresentKey", model_name="gemini-4-hydrogen", ai_mode="Live Gemini AI")
    assert cfg.get_configured_mode() == "Live Gemini AI"
    assert cfg.is_demo_mode() is False

    # SQLite preserves both Demo Mode and Live Gemini AI sessions side-by-side with clear ai_mode labels
    db_file = tmp_path / "dual_mode.db"
    init_db(db_path=db_file, seed_if_empty=False)
    create_interview_session("mock", "Technical", "TCS", "Dev", "Fresher", "Friendly interviewer", 7.4, 15, "Offline run", ai_mode="Demo Mode (Offline)", db_path=db_file)
    create_interview_session("mock", "Technical", "Razorpay", "Backend", "1–3 years", "Strict interviewer", 8.8, 15, "Live run", ai_mode="Live Gemini AI (gemini-4-hydrogen)", db_path=db_file)
    rows = fetch_interview_sessions(db_path=db_file)
    modes = {r["ai_mode"] for r in rows}
    assert "Demo Mode (Offline)" in modes
    assert "Live Gemini AI (gemini-4-hydrogen)" in modes


def test_six_communication_skills_beginner_scaffold_and_progress_comparisons(tmp_path: Path):
    """Verify all 6 communication skills, beginner scaffolding, and real-data progress comparisons."""
    demo_client = AIClient(api_key="", force_demo=True)

    # Beginner / Fresher with weak phrasing should receive beginner coaching template & all 6 skills
    ev_beginner = evaluate_answer(
        question="Explain SQL indexing.",
        answer="I guess maybe indexes make queries faster.",
        category="Technical",
        experience_level="Fresher",
        topic="SQL & Databases",
        ideal_points="B-tree lookup vs write overhead",
        ai_client=demo_client,
    )
    for key in [
        "communication_clarity",
        "confidence_indicators",
        "active_listening",
        "persuasion",
        "professionalism",
        "problem_solving",
    ]:
        assert 1.0 <= ev_beginner[key] <= 10.0
    assert ev_beginner["beginner_coaching_tip"]

    # Follow-up must reference a snippet from the candidate's answer
    fu = generate_followup_question(
        category="Technical",
        experience_level="Fresher",
        personality="Strict interviewer",
        company="TCS",
        role="Developer",
        last_question={"topic": "SQL", "question": "Explain SQL indexing."},
        last_answer="Indexes speed up SELECT queries on large SQL tables.",
        last_evaluation=ev_beginner,
        asked_questions=[],
        ai_client=demo_client,
    )
    assert "indexes speed up" in fu["question"].lower()

    # Analytics progress comparisons with 0 real sessions must not fabricate deltas
    db_file = tmp_path / "analytics_real.db"
    init_db(db_path=db_file, seed_if_empty=True)
    empty_real = build_analytics_summary(
        fetch_interview_sessions(db_path=db_file),
        fetch_all_qa(db_path=db_file),
        fetch_negotiation_sessions(db_path=db_file),
        exclude_sample=True,
    )
    assert empty_real["total_interviews"] == 0
    assert empty_real["progress_comparison"]["week_delta"] is None
    assert empty_real["skill_profile"] == {}

    # Sample-inclusive summary must compute all 6 skill averages
    full_summary = build_analytics_summary(
        fetch_interview_sessions(db_path=db_file),
        fetch_all_qa(db_path=db_file),
        fetch_negotiation_sessions(db_path=db_file),
        exclude_sample=False,
    )
    assert len(full_summary["skill_profile"]) == 6
    assert full_summary["progress_comparison"]["week_delta"] is not None
    assert full_summary["progress_comparison"]["recent_vs_earlier"] is not None


def test_phase3_assessment_memory_coach_and_scenarios(tmp_path: Path):
    """Verify Initial Assessment, AI Memory, Communication Coach drills, and Scenario Engine."""
    from modules.coach_engine import (
        ASSESSMENT_PROMPTS,
        SCENARIO_LIBRARY,
        build_user_memory_context,
        evaluate_initial_assessment,
        generate_coaching_drill,
        get_adaptive_scenarios,
    )

    demo_client = AIClient(api_key="", force_demo=True)
    assert len(ASSESSMENT_PROMPTS) == 3
    assert len(SCENARIO_LIBRARY) >= 7

    assess = evaluate_initial_assessment(
        [
            "I am a Python backend fresher who built a FastAPI order tracker cutting query latency by 40%.",
            "First I acknowledge my teammate's release urgency, inspect the slow query logs, and prepare a fast rollback or index fix.",
            "I understand the launch deadline pressure; let's add 3 critical smoke tests in 30 minutes to prevent checkout regressions.",
        ],
        experience_level="Fresher",
        ai_client=demo_client,
    )
    assert len(assess["skill_scores"]) == 6
    assert assess["skill_level"]
    assert "Demo Mode" in assess["mode"]

    # Persist assessment into SQLite and confirm AI Memory reads it back
    db_file = tmp_path / "phase3_mem.db"
    init_db(db_path=db_file, seed_if_empty=False)
    sid = create_interview_session("assessment", "Assessment", "Baseline", "Software Developer", "Fresher", "Coach", assess["overall_score"], 5, "Baseline", ai_mode=assess["mode"], db_path=db_file)
    for idx, item in enumerate(assess["per_question"], start=1):
        add_interview_qa(sid, idx, item["prompt"]["topic"], item["prompt"]["question"], item["answer"], item["evaluation"], db_path=db_file)

    mem = build_user_memory_context(
        fetch_interview_sessions(db_path=db_file),
        fetch_all_qa(db_path=db_file),
        fetch_negotiation_sessions(db_path=db_file),
        fetch_challenges(db_path=db_file),
    )
    assert mem["total_sessions"] == 1
    assert len(mem["asked_questions_history"]) == 3
    assert mem["recommended_difficulty"] in {"Easy", "Medium", "Hard"}

    drill = generate_coaching_drill(mem["weakest_skill"], difficulty="Beginner", ai_client=demo_client)
    assert drill["weak_example"] and drill["improved_example"] and drill["strong_example"]
    assert drill["micro_exercise"]
    assert "Demo Mode" in drill["mode"]

    beginner_scenarios = get_adaptive_scenarios("Beginner / Foundation")
    assert beginner_scenarios[0]["difficulty"] == "Beginner"
    advanced_scenarios = get_adaptive_scenarios("Advanced")
    assert advanced_scenarios[0]["difficulty"] == "Advanced"


def test_phase3_adaptive_difficulty_incomplete_offtopic_and_situational():
    """Verify Situational category, incomplete/off-topic detection, and adaptive difficulty."""
    from modules.interviewer import adjust_difficulty

    demo_client = AIClient(api_key="", force_demo=True)
    q_sit = generate_question("Situational", "Fresher", "Friendly interviewer", "Zoho", "Developer", [], 1, demo_client, difficulty="Medium")
    assert q_sit["question"]
    assert q_sit["difficulty"] == "Medium"

    # Incomplete response detection & easing difficulty
    ev_inc = evaluate_answer(
        question="How would you optimize a slow SQL query on 10 million rows?",
        answer="Use index maybe...",
        category="Technical",
        topic="SQL & Databases",
        ideal_points="EXPLAIN ANALYZE composite index",
        ai_client=demo_client,
    )
    assert ev_inc["response_quality_flag"] == "incomplete"
    new_d_down, _ = adjust_difficulty("Medium", ev_inc["overall_score"], ev_inc["response_quality_flag"])
    assert new_d_down == "Easy"

    # Off-topic / irrelevant response detection
    ev_off = evaluate_answer(
        question="How would you design an idempotent payment API using Redis?",
        answer="I really enjoy playing cricket on weekends with my college friends and watching movies together.",
        category="Technical",
        topic="REST APIs",
        ideal_points="Idempotency key header, Redis lock, unique DB constraint",
        ai_client=demo_client,
    )
    assert ev_off["response_quality_flag"] == "off_topic"

    fu_off = generate_followup_question(
        category="Technical",
        experience_level="Fresher",
        personality="Strict interviewer",
        company="Razorpay",
        role="Backend",
        last_question={"topic": "REST APIs", "question": "How would you design an idempotent payment API?"},
        last_answer="I enjoy playing cricket on weekends with friends.",
        last_evaluation=ev_off,
        asked_questions=[],
        ai_client=demo_client,
        difficulty=new_d_down,
    )
    assert "back specifically" in fu_off["question"].lower() or "address" in fu_off["question"].lower()

    # High score should raise difficulty from Medium -> Hard
    new_d_up, _ = adjust_difficulty("Medium", 8.6, "strong")
    assert new_d_up == "Hard"


def test_phase3_workplace_negotiation_scenarios_and_strategy_adaptation():
    """Verify workplace conflict, deadline, collaboration, disagreement scenarios and 6-dimension eval."""
    demo_client = AIClient(api_key="", force_demo=True)
    for wp_scenario in [
        "Workplace Conflict Resolution",
        "Project Deadline Negotiation",
        "Team Collaboration & Ownership",
        "Professional Disagreement Resolution",
    ]:
        init_wp = start_negotiation("Zoho", "Backend Developer", "1–3 years", "Experienced senior interviewer", 0.0, 90.0, demo_client, scenario_type=wp_scenario)
        assert init_wp["is_workplace"] is True
        assert init_wp["metric_unit"] == "% Alignment"

        # Rigid/defensive message should NOT advance alignment
        rigid_turn = respond_to_candidate(
            "Zoho", "Backend Developer", "1–3 years", "Collaborative HR Partner",
            0.0, 90.0, init_wp["current_offer_lpa"], init_wp["max_stretch_lpa"],
            [{"role": "recruiter", "content": init_wp["recruiter_message"]}],
            "That is completely ridiculous and your fault, impossible!", 1, demo_client, scenario_type=wp_scenario
        )
        assert rigid_turn["strategy_detected"] == "defensive_or_rigid"
        assert rigid_turn["new_offer_lpa"] == init_wp["current_offer_lpa"]

        # Flexible collaborative message should increase alignment
        flex_turn = respond_to_candidate(
            "Zoho", "Backend Developer", "1–3 years", "Collaborative HR Partner",
            0.0, 90.0, init_wp["current_offer_lpa"], init_wp["max_stretch_lpa"],
            [{"role": "recruiter", "content": init_wp["recruiter_message"]}],
            "I understand the urgency; let's split into Phase 1 core delivery Friday and add a quick checklist to protect quality.",
            2, demo_client, scenario_type=wp_scenario
        )
        assert flex_turn["strategy_detected"] == "creative_flexible"
        assert flex_turn["new_offer_lpa"] > init_wp["current_offer_lpa"]

        ev_wp = evaluate_negotiation(
            "Zoho", "Backend Developer", "1–3 years", "Collaborative HR Partner",
            0.0, 90.0, init_wp["initial_offer_lpa"], flex_turn["new_offer_lpa"],
            [
                {"role": "recruiter", "content": init_wp["recruiter_message"]},
                {"role": "candidate", "content": "I understand the urgency; let's split into Phase 1 core delivery Friday with a checklist."},
            ],
            demo_client, scenario_type=wp_scenario
        )
        for dim in ["persuasion", "reasoning", "professionalism", "listening", "flexibility", "negotiation_outcome"]:
            assert 1.0 <= ev_wp[dim] <= 10.0
        assert ev_wp["next_recommended_challenge"]
        assert ev_wp["improved_example_response"]


def _build_fictional_docx_bytes(paragraphs: list[str]) -> bytes:
    """Create a real in-memory DOCX document using python-docx for testing."""
    import io
    from docx import Document

    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_fictional_pdf_bytes(lines: list[str]) -> bytes:
    """Create a real text-selectable PDF in memory using fpdf2 for testing pypdf extraction."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.cell(0, 8, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    return bytes(pdf.output())


def test_phase4_resume_pdf_docx_validation_pii_and_analysis():
    """Verify PDF/DOCX uploads, invalid/scanned file handling, PII redaction, analysis, and resume questions."""
    from modules.resume_analyzer import (
        SAMPLE_RESUMES,
        analyze_resume,
        extract_resume_sections,
        generate_resume_questions,
        parse_uploaded_resume,
    )

    demo_client = AIClient(api_key="", force_demo=True)

    # 1. Invalid file types & oversized / empty checks
    bad_ext = parse_uploaded_resume("resume.exe", b"MZ...")
    assert bad_ext["ok"] is False and "Unsupported file format" in bad_ext["error"]
    empty_pdf = parse_uploaded_resume("empty.pdf", b"")
    assert empty_pdf["ok"] is False and "empty" in empty_pdf["error"].lower()
    too_big = parse_uploaded_resume("big.pdf", b"a" * (5 * 1024 * 1024 + 10))
    assert too_big["ok"] is False and "5 MB" in too_big["error"]

    # 2. Scanned / unreadable PDF handling (blank PDF with no selectable text)
    blank_pdf = _build_fictional_pdf_bytes([""])
    scanned = parse_uploaded_resume("scanned.pdf", blank_pdf)
    assert scanned["ok"] is False and "scanned" in scanned["error"].lower()

    # 3. Fictional PDF upload + PII redaction + extraction
    fictional_lines = [
        "Rohan Verma",
        "Email: rohan.verma@example.com | Phone: +91 98765 43210",
        "Education",
        "B.Tech Computer Science, NIT Warangal (2022-2026) CGPA 8.6",
        "Technical Skills",
        "Python, FastAPI, PostgreSQL, Redis, Docker, Git, Unit Testing",
        "Projects",
        "Smart Inventory Tracker - Built REST APIs with FastAPI and PostgreSQL cutting query latency by 45 percent.",
        "Achievements",
        "Winner, Campus Cloud Hackathon 2025",
        "Certifications",
        "AWS Certified Cloud Practitioner",
    ]
    pdf_bytes = _build_fictional_pdf_bytes(fictional_lines)
    parsed_pdf = parse_uploaded_resume("fictional_rohan.pdf", pdf_bytes)
    assert parsed_pdf["ok"] is True
    assert "rohan.verma@example.com" not in parsed_pdf["redacted_text"]
    assert "[EMAIL_REDACTED]" in parsed_pdf["redacted_text"]
    assert "[PHONE_REDACTED]" in parsed_pdf["redacted_text"]
    assert "Python" in parsed_pdf["extracted"]["skills"]
    assert len(parsed_pdf["extracted"]["projects"]) >= 1

    # 4. Fictional DOCX upload
    docx_bytes = _build_fictional_docx_bytes(fictional_lines)
    parsed_docx = parse_uploaded_resume("fictional_rohan.docx", docx_bytes)
    assert parsed_docx["ok"] is True
    assert "FastAPI" in parsed_docx["extracted"]["skills"]
    assert len(parsed_docx["extracted"]["certifications"]) >= 1

    # 5. Resume analysis & resume-based mock questions (Offline Demo Mode)
    analysis = analyze_resume(
        parsed_docx["redacted_text"],
        parsed_docx["extracted"],
        target_role="Backend Python Developer",
        experience_level="Fresher",
        ai_client=demo_client,
    )
    assert "Demo Mode" in analysis["mode"]
    for k in ["clarity", "structure", "skills_presentation", "project_descriptions", "achievement_descriptions", "role_relevance", "overall_score"]:
        assert 1.0 <= analysis[k] <= 10.0
    assert len(analysis["improved_descriptions"]) >= 1

    res_qs = generate_resume_questions(
        parsed_docx["extracted"],
        target_role="Backend Python Developer",
        experience_level="Fresher",
        num_questions=5,
        difficulty="Medium",
        ai_client=demo_client,
    )
    assert len(res_qs) == 5
    assert all("Demo Mode" in q["source"] for q in res_qs)
    assert any("contribution" in q["question"].lower() for q in res_qs)

    # 6. Built-in sample resumes work offline
    for _, sample in SAMPLE_RESUMES.items():
        sec = extract_resume_sections(sample["text"])
        assert len(sec["skills"]) >= 5


def test_phase4_weekly_pdf_export_and_monthly_analytics(tmp_path: Path):
    """Verify Weekly PDF export (populated & empty states) and Monthly Performance Report."""
    from pypdf import PdfReader
    import io
    from modules.report_generator import generate_weekly_report_pdf

    db_file = tmp_path / "phase4_reports.db"
    init_db(db_path=db_file, seed_if_empty=True)
    prof = get_user_profile(db_path=db_file)
    sessions = fetch_interview_sessions(db_path=db_file)
    qa_rows = fetch_all_qa(db_path=db_file)
    negs = fetch_negotiation_sessions(db_path=db_file)

    # Populated analytics & PDF
    summary = build_analytics_summary(sessions, qa_rows, negs, exclude_sample=False)
    challenges = sync_improvement_challenges(summary, db_path=db_file)
    m_rep = summary["monthly_report"]
    assert m_rep["latest_month"] != "N/A"
    assert m_rep["sessions_this_month"] >= 1
    assert isinstance(m_rep["monthly_skills"], dict)

    pdf_bytes = generate_weekly_report_pdf(prof, summary, challenges, qa_rows, include_sample=True)
    assert pdf_bytes.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(pdf_bytes))
    extracted_pdf_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "Weekly Performance Summary" in extracted_pdf_text
    assert "Communication Skill Scores" in extracted_pdf_text

    # Empty real-only state handles insufficient history gracefully without fabricating stats
    empty_summary = build_analytics_summary(sessions, qa_rows, negs, exclude_sample=True)
    assert empty_summary["monthly_report"]["latest_month"] == "N/A"
    empty_pdf = generate_weekly_report_pdf(prof, empty_summary, [], [], include_sample=False)
    assert empty_pdf.startswith(b"%PDF")
    empty_text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(empty_pdf)).pages)
    assert "Insufficient Session History" in empty_text


def test_phase5_learning_paths_and_daily_challenges(tmp_path: Path):
    """Verify Personalized Learning Paths, Daily Challenges, adaptive difficulty, and SQLite tracking."""
    from database.db import (
        fetch_daily_challenges,
        fetch_learning_progress,
        save_daily_challenge_attempt,
        set_learning_module_status,
    )
    from modules.learning_paths import (
        build_personalized_learning_path,
        determine_adaptive_tier,
        evaluate_daily_challenge,
        get_todays_daily_challenge,
    )

    demo_client = AIClient(api_key="", force_demo=True)
    db_file = tmp_path / "phase5_learn.db"
    init_db(db_path=db_file, seed_if_empty=False)

    # Low score / unassessed memory -> Beginner / Easy
    mem_low = {"average_score": 5.4, "total_sessions": 2, "weakest_skill": "Persuasion", "recurring_weaknesses": ["Missing metrics"]}
    assert determine_adaptive_tier(mem_low) == ("Beginner", "Easy")

    # High score memory -> Advanced / Hard
    mem_high = {"average_score": 8.6, "total_sessions": 6, "weakest_skill": "Problem Solving", "recurring_weaknesses": []}
    assert determine_adaptive_tier(mem_high) == ("Advanced", "Hard")

    set_learning_module_status("comm_clarity_basics", "completed", user_id=1, db_path=db_file)
    pmap = fetch_learning_progress(user_id=1, db_path=db_file)
    assert pmap["comm_clarity_basics"] == "completed"

    lpath = build_personalized_learning_path(mem_low, pmap)
    assert lpath["completed_count"] == 1
    assert lpath["recommended_level"] == "Beginner"
    assert lpath["modules"][0]["status"] != "completed"  # Incomplete priority modules appear first

    ch_easy = get_todays_daily_challenge(mem_low, offset=0, date_str="2026-12-13")
    ch_hard = get_todays_daily_challenge(mem_high, offset=0, date_str="2026-12-13")
    assert ch_easy["difficulty"] == "Easy"
    assert ch_hard["difficulty"] == "Hard"
    assert ch_easy["prompt"] != ch_hard["prompt"]

    dc_eval = evaluate_daily_challenge(ch_easy, "An API is like a restaurant waiter carrying orders between your phone and the kitchen database.", "Fresher", demo_client)
    assert "Demo Mode" in dc_eval["mode"]
    save_daily_challenge_attempt(
        ch_easy["challenge_date"], ch_easy["challenge_key"], ch_easy["title"],
        ch_easy["difficulty"], ch_easy["prompt"], "Analogy response",
        dc_eval["overall_score"], "Add example", dc_eval["mode"], user_id=1, db_path=db_file
    )
    history = fetch_daily_challenges(user_id=1, db_path=db_file)
    assert len(history) == 1
    assert history[0]["title"] == ch_easy["title"]


def test_phase6_user_accounts_isolation_backup_and_integrity(tmp_path: Path):
    """Verify user registration, PBKDF2 auth, strict cross-user data isolation, JSON/CSV backup, and DB integrity."""
    from database.db import (
        authenticate_user,
        check_db_integrity,
        delete_user_account,
        export_user_backup_json,
        export_user_sessions_csv,
        import_user_backup_json,
        register_user,
    )

    db_file = tmp_path / "phase6_accounts.db"
    init_db(db_path=db_file, seed_if_empty=True)

    # 1. Register two private users
    ok1, _, uid_alice = register_user("alice_dev", "secret123", "Alice", "Backend Dev", "1–3 years", db_path=db_file)
    ok2, _, uid_bob = register_user("bob_fresher", "secret456", "Bob", "Data Analyst", "Fresher", db_path=db_file)
    assert ok1 and uid_alice is not None
    assert ok2 and uid_bob is not None

    # Duplicate username rejected
    ok_dup, dup_msg, _ = register_user("alice_dev", "another123", "Alice 2", db_path=db_file)
    assert ok_dup is False and "taken" in dup_msg.lower()

    # Auth succeeds with valid password, fails with wrong password, and never returns password hash/salt
    auth_ok, _, user_obj = authenticate_user("alice_dev", "secret123", db_path=db_file)
    assert auth_ok is True and user_obj is not None
    assert "password_hash" not in user_obj and "salt" not in user_obj
    auth_bad, _, _ = authenticate_user("alice_dev", "wrongpass", db_path=db_file)
    assert auth_bad is False

    # 2. Strict data isolation between Demo (1), Alice, and Bob
    create_interview_session("mock", "Technical", "Google", "Backend Dev", "1–3 years", "Strict interviewer", 8.7, 20, "Alice private session", user_id=uid_alice, db_path=db_file)
    create_interview_session("mock", "HR", "TCS", "Data Analyst", "Fresher", "HR interviewer", 7.1, 15, "Bob private session", user_id=uid_bob, db_path=db_file)

    alice_sessions = fetch_interview_sessions(user_id=uid_alice, db_path=db_file)
    bob_sessions = fetch_interview_sessions(user_id=uid_bob, db_path=db_file)
    demo_sessions = fetch_interview_sessions(user_id=1, db_path=db_file)

    assert len(alice_sessions) == 1 and alice_sessions[0]["company"] == "Google"
    assert len(bob_sessions) == 1 and bob_sessions[0]["company"] == "TCS"
    assert all(s["company"] not in {"Google"} for s in bob_sessions)
    assert len(demo_sessions) >= 5  # Demo sample data untouched

    # 3. Backup export/restore & CSV export
    alice_backup = export_user_backup_json(user_id=uid_alice, db_path=db_file)
    assert "password_hash" not in alice_backup
    assert "Google" in alice_backup
    assert "TCS" not in alice_backup  # Never leaks Bob's data

    csv_out = export_user_sessions_csv(user_id=uid_alice, db_path=db_file)
    assert "Google" in csv_out and "TCS" not in csv_out

    # Wipe Alice's data, then restore from JSON backup
    from database.db import reset_all_data

    reset_all_data(user_id=uid_alice, db_path=db_file)
    assert len(fetch_interview_sessions(user_id=uid_alice, db_path=db_file)) == 0
    ok_res, _ = import_user_backup_json(alice_backup, user_id=uid_alice, db_path=db_file)
    assert ok_res is True
    assert len(fetch_interview_sessions(user_id=uid_alice, db_path=db_file)) == 1

    # 4. Integrity check & custom account deletion
    diag = check_db_integrity(db_path=db_file)
    assert diag["ok"] is True
    assert diag["foreign_key_violations"] == 0

    del_ok, _ = delete_user_account(uid_bob, db_path=db_file)
    assert del_ok is True
    assert len(fetch_interview_sessions(user_id=uid_alice, db_path=db_file)) == 1  # Alice untouched
    demo_del_ok, _ = delete_user_account(1, db_path=db_file)
    assert demo_del_ok is False  # Default demo account protected


def test_phase7_security_performance_and_config_hardening(tmp_path: Path):
    """Verify Phase 7 SQLite WAL/indexes, parameterized SQL safety, config hardening, and deployment docs."""
    import sqlite3
    from database.db import check_db_integrity, register_user, authenticate_user

    db_file = tmp_path / "phase7_sec.db"
    init_db(db_path=db_file, seed_if_empty=True)

    # 1. SQLite WAL mode and composite performance indexes exist
    with sqlite3.connect(str(db_file)) as conn:
        jmode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(jmode).lower() == "wal"
        idx_names = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
        }
        for expected_idx in [
            "idx_sessions_user_created",
            "idx_qa_session",
            "idx_neg_user_created",
            "idx_daily_user_created",
        ]:
            assert expected_idx in idx_names

    # 2. Validation blocks malformed SQL-like usernames and reserved accounts; parameterized queries remain safe
    bad_reg, _, _ = register_user("bad'; DROP TABLE users;--", "secret123", "Tester", db_path=db_file)
    assert bad_reg is False
    res_reg, _, _ = register_user("admin", "secret123", "Admin", db_path=db_file)
    assert res_reg is False
    auth_inj, _, _ = authenticate_user("' OR '1'='1", "anything", db_path=db_file)
    assert auth_inj is False
    sid = create_interview_session(
        "mock",
        "Technical",
        "Acme'; DROP TABLE interview_sessions;--",
        "Backend Dev",
        "Fresher",
        "Friendly interviewer",
        7.5,
        15,
        "Injection payload stored safely as plain text",
        user_id=1,
        db_path=db_file,
    )
    assert sid > 0
    diag = check_db_integrity(db_path=db_file)
    assert diag["ok"] is True

    # 3. Deployment & repository security files exist with expected protections
    base = Path(__file__).resolve().parent.parent
    gitignore_text = (base / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore_text
    assert "data/" in gitignore_text

    toml_text = (base / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "gatherUsageStats = false" in toml_text
    assert "maxUploadSize = 5" in toml_text
    assert "enableXsrfProtection = true" in toml_text

    deploy_doc = (base / "DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY" in deploy_doc
    assert "PRAGMA integrity_check" in deploy_doc


def test_phase9_full_backup_restore_ssl_diagnostics_and_evaluator_polish(tmp_path: Path):
    """Verify full negotiation+daily backup roundtrip, SSL diagnostic messaging, and repetitive answer guard."""
    import requests
    from database.db import (
        export_user_backup_json,
        fetch_daily_challenges,
        import_user_backup_json,
        register_user,
        reset_all_data,
        save_daily_challenge_attempt,
    )
    from modules.company_research import _classify_request_error

    # 1. Backup export + restore preserves negotiations and daily challenges alongside interviews
    db_file = tmp_path / "phase9_backup.db"
    init_db(db_path=db_file, seed_if_empty=False)
    ok_u, _, uid = register_user("phase9_user", "securepass99", "Phase Nine", db_path=db_file)
    assert ok_u and uid is not None

    create_interview_session("mock", "Technical", "Zoho", "Developer", "Fresher", "Friendly interviewer", 8.2, 20, "Great session", user_id=uid, db_path=db_file)
    save_negotiation_session(
        company="Zoho", role="Developer", experience_level="Fresher", persona="Collaborative HR Partner",
        current_salary_lpa=0.0, expected_salary_lpa=7.0, initial_offer_lpa=5.5, final_offer_lpa=6.4,
        scores={"confidence": 8.0, "communication": 8.2, "strategy": 7.9, "justification": 7.8, "counteroffer_handling": 8.1, "overall_score": 8.0},
        feedback_summary="Constructive anchor", transcript=[{"role": "candidate", "content": "Looking for 7.0 LPA"}],
        user_id=uid, db_path=db_file,
    )
    save_daily_challenge_attempt(
        "2026-12-13", "clear_explain", "Explain Idea Clearly", "Easy", "Explain REST", "REST uses HTTP verbs cleanly.",
        8.1, "Good analogy", "Demo Mode (Offline Heuristic)", user_id=uid, db_path=db_file,
    )

    backup_str = export_user_backup_json(user_id=uid, db_path=db_file)
    reset_all_data(user_id=uid, db_path=db_file)
    assert len(fetch_interview_sessions(user_id=uid, db_path=db_file)) == 0
    assert len(fetch_negotiation_sessions(user_id=uid, db_path=db_file)) == 0
    assert len(fetch_daily_challenges(user_id=uid, db_path=db_file)) == 0

    ok_imp, imp_msg = import_user_backup_json(backup_str, user_id=uid, db_path=db_file)
    assert ok_imp is True
    assert "2 interview session(s)" in imp_msg and "1 negotiation(s)" in imp_msg and "1 daily challenge(s)" in imp_msg
    assert len(fetch_interview_sessions(user_id=uid, db_path=db_file)) == 2  # No duplicate mirrored row!
    assert len(fetch_negotiation_sessions(user_id=uid, db_path=db_file)) == 1
    assert len(fetch_daily_challenges(user_id=uid, db_path=db_file)) == 1

    # 2. Company research SSL/Timeout diagnostic messaging
    ssl_msg = _classify_request_error("Wikipedia lookup", requests.exceptions.SSLError("cert verify failed"), 5)
    assert "TLS/SSL certificate error" in ssl_msg
    timeout_msg = _classify_request_error("Public discussion lookup", requests.exceptions.Timeout("timed out"), 5)
    assert "timed out after 5s" in timeout_msg

    # 3. Repetitive low-substance answer guard & Situational sample answer
    demo_client = AIClient(api_key="", force_demo=True)
    rep_eval = evaluate_answer(
        "How do you handle a sudden production deadline conflict?",
        "test test test test test test test test test test test test",
        category="Situational",
        topic="Deadline Conflict",
        ai_client=demo_client,
    )
    assert rep_eval["response_quality_flag"] == "unclear"
    assert rep_eval["clarity"] <= 4.0
    assert "Assess" in rep_eval["improved_sample_answer"]


def test_stage4_api_reliability_caching_limits_and_learning_advice():
    """Verify prompt validation, response caching, session request limits, transient-only retry, token tracking, and learning advice."""
    from types import SimpleNamespace
    from modules.learning_paths import build_personalized_learning_path, generate_context_aware_learning_advice

    # 1. Empty prompt rejection
    demo_client = AIClient(api_key="", force_demo=True)
    empty_res = demo_client.generate_text_with_meta("   ")
    assert empty_res.ok is False and "empty" in (empty_res.error or "").lower()

    # 2. Caching + token usage tracking + max_calls safeguard on mocked live client
    shared_usage: dict[str, int] = {"calls_made": 0, "cache_hits": 0, "calls_blocked_limit": 0, "prompt_tokens": 0, "response_tokens": 0, "total_tokens": 0}
    shared_cache: dict = {}
    call_counter = {"n": 0}

    class FakeModels:
        def generate_content(self, model, contents, config=None):
            call_counter["n"] += 1
            return SimpleNamespace(
                text='{"focus_summary": "Sharpen metrics", "next_actions": ["Act 1", "Act 2", "Act 3"]}',
                usage_metadata=SimpleNamespace(prompt_token_count=40, candidates_token_count=20, total_token_count=60),
            )

    live = AIClient(
        api_key="AIzaFakeLimitTestKey",
        model_name="gemini-4-hydrogen",
        force_demo=False,
        max_calls=2,
        usage_tracker=shared_usage,
        response_cache=shared_cache,
    )
    live._get_client = lambda: SimpleNamespace(models=FakeModels())

    r1 = live.generate_json_with_meta("Same deterministic prompt", temperature=0.3)
    r2 = live.generate_json_with_meta("Same deterministic prompt", temperature=0.3)
    assert r1.ok is True and r1.cached is False
    assert r2.ok is True and r2.cached is True
    assert call_counter["n"] == 1
    assert shared_usage["cache_hits"] == 1
    assert shared_usage["total_tokens"] == 60

    # Second distinct live call reaches max_calls=2, third live call is blocked without hitting API
    r3 = live.generate_text_with_meta("Uncached prompt 2", temperature=0.7, use_cache=False)
    assert r3.ok is True
    r4 = live.generate_text_with_meta("Blocked prompt 3", temperature=0.7, use_cache=False)
    assert r4.ok is False and r4.used_live_ai is False
    assert shared_usage["calls_blocked_limit"] == 1
    assert "Session API call limit reached" in (r4.error or "")

    # 3. Retry once on transient Timeout, zero retries on 401 invalid key
    transient_attempts = {"n": 0}

    class TransientModels:
        def generate_content(self, model, contents, config=None):
            transient_attempts["n"] += 1
            if transient_attempts["n"] == 1:
                raise TimeoutError("503 temporary timeout")
            return SimpleNamespace(text="Recovered after retry", usage_metadata=None)

    retry_client = AIClient(api_key="AIzaRetryTest", force_demo=False, max_calls=5)
    retry_client._get_client = lambda: SimpleNamespace(models=TransientModels())
    recovered = retry_client.generate_text_with_meta("Try once", temperature=0.7, use_cache=False)
    assert recovered.ok is True and transient_attempts["n"] == 2

    auth_attempts = {"n": 0}

    class InvalidKeyModels:
        def generate_content(self, model, contents, config=None):
            auth_attempts["n"] += 1
            raise RuntimeError("401 API_KEY_INVALID for AIzaSecretNeverLeak")

    bad_client = AIClient(api_key="AIzaSecretNeverLeak", force_demo=False, max_calls=5)
    bad_client._get_client = lambda: SimpleNamespace(models=InvalidKeyModels())
    bad_res = bad_client.generate_text_with_meta("Will fail auth", temperature=0.7, use_cache=False)
    assert bad_res.ok is False and auth_attempts["n"] == 1
    assert "AIzaSecretNeverLeak" not in (bad_res.error or "")

    # 4. Context-aware learning recommendations in Offline Demo Mode & Mocked Live Mode
    mem = {"average_score": 6.1, "total_sessions": 3, "weakest_skill": "Persuasion", "recurring_weaknesses": ["Missing metrics"]}
    lpath = build_personalized_learning_path(mem, {})
    off_adv = generate_context_aware_learning_advice(mem, lpath, "Backend Developer", ai_client=demo_client)
    assert "Demo Mode" in off_adv["mode"] and len(off_adv["next_actions"]) == 3

    adv_client = AIClient(api_key="AIzaFakeAdviceKey", force_demo=False, max_calls=5)
    adv_client._get_client = lambda: SimpleNamespace(models=FakeModels())
    live_adv = generate_context_aware_learning_advice(mem, lpath, "Backend Developer", ai_client=adv_client)
    assert "Live Gemini AI" in live_adv["mode"] and live_adv["focus_summary"] == "Sharpen metrics"


def test_gemini4_model_normalization_and_graceful_error_modes():
    """Verify deprecated model upgrading and graceful handling of invalid keys, quota, timeouts, and DNS/network failures."""
    from types import SimpleNamespace
    import config as cfg
    from modules.coach_engine import generate_coaching_drill
    from modules.resume_analyzer import analyze_resume, extract_resume_sections, generate_resume_questions

    assert cfg.normalize_gemini_model("gemini-2.5-flash") == "gemini-3.5-flash-lite"
    assert cfg.normalize_gemini_model("gemini-2.0-flash") == "gemini-3.5-flash-lite"
    assert cfg.normalize_gemini_model("gemini-1.5-pro") == "gemini-4-hydrogen"
    assert cfg.normalize_gemini_model("gemini-3.5-flash-lite") == "gemini-3.5-flash-lite"

    class ConnectError(Exception):
        pass

    def make_err_client(exc: Exception, key: str = "AIzaSecretMaskCheck9876"):
        attempts = {"n": 0}

        class ErrModels:
            def generate_content(self, model, contents, config=None):
                attempts["n"] += 1
                raise exc

        c = AIClient(api_key=key, model_name="gemini-2.5-flash", force_demo=False, max_calls=5)
        assert c.model_name == "gemini-3.5-flash-lite"
        c._get_client = lambda: SimpleNamespace(models=ErrModels())
        return c, attempts

    # 1. Invalid key (400 INVALID_ARGUMENT) -> zero retries, key redacted
    c_inv, att_inv = make_err_client(RuntimeError("400 INVALID_ARGUMENT: API key not valid for AIzaSecretMaskCheck9876"))
    res_inv = c_inv.generate_text_with_meta("hello", use_cache=False)
    assert res_inv.ok is False and att_inv["n"] == 1
    assert "Invalid or unauthorized" in (res_inv.error or "")
    assert "AIzaSecretMaskCheck9876" not in (res_inv.error or "")

    # 2. Quota exceeded (429 RESOURCE_EXHAUSTED) -> zero retries
    c_q, att_q = make_err_client(RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded"))
    res_q = c_q.generate_text_with_meta("hello", use_cache=False)
    assert res_q.ok is False and att_q["n"] == 1
    assert "quota" in (res_q.error or "").lower()

    # 3. Network DNS / ConnectError -> retries once, reports network failure cleanly, falls back to Demo Mode
    c_net, att_net = make_err_client(ConnectError("[Errno 11001] getaddrinfo failed"))
    res_net = c_net.generate_text_with_meta("hello", use_cache=False)
    assert res_net.ok is False and att_net["n"] == 2
    assert "network unavailable or timed out" in (res_net.error or "").lower()

    # 4. Resume analysis, resume questions, and coaching drill fall back cleanly on error
    sample_text = "Technical Skills\nPython, FastAPI, SQL\nProjects\nBuilt FastAPI service cutting latency by 30%."
    ext = extract_resume_sections(sample_text)
    an = analyze_resume(sample_text, ext, "Backend Developer", "Fresher", ai_client=c_net)
    assert "Demo Mode" in an["mode"]
    rqs = generate_resume_questions(ext, "Backend Developer", "Fresher", 3, "Medium", ai_client=c_net)
    assert len(rqs) == 3 and all("Demo Mode" in q["source"] for q in rqs)
    drill = generate_coaching_drill("Persuasion", "Beginner", ai_client=c_net)
    assert "Demo Mode" in drill["mode"]


def test_usage_limit_counts_only_successful_calls_and_resets_on_signout():
    """Verify failed/retried calls do not burn the session cap and sign-out resets telemetry."""
    from types import SimpleNamespace
    import config as cfg
    import streamlit as st
    from utils.ui_helpers import clear_user_transient_state

    assert cfg.get_max_api_calls() == 60

    state = {"n": 0}

    class FlakyThenOkModels:
        def generate_content(self, model, contents, config=None):
            state["n"] += 1
            if state["n"] == 1:
                raise TimeoutError("temporary timeout")
            return SimpleNamespace(text="OK", usage_metadata=None)

    usage = {
        "calls_made": 0,
        "calls_attempted": 0,
        "calls_failed": 0,
        "cache_hits": 0,
        "calls_blocked_limit": 0,
        "prompt_tokens": 0,
        "response_tokens": 0,
        "total_tokens": 0,
    }
    client = AIClient(api_key="AIzaUsageCapTest", force_demo=False, max_calls=1, usage_tracker=usage)
    client._get_client = lambda: SimpleNamespace(models=FlakyThenOkModels())

    res = client.generate_text_with_meta("ping", use_cache=False)
    assert res.ok is True
    assert usage["calls_attempted"] == 2
    assert usage["calls_failed"] == 1
    assert usage["calls_made"] == 1  # Only the successful call counts against max_calls=1

    # Next call is now blocked by max_calls=1
    blocked = client.generate_text_with_meta("ping2", use_cache=False)
    assert blocked.ok is False and usage["calls_blocked_limit"] == 1

    # Sign-out clears api_usage_stats
    st.session_state["api_usage_stats"] = usage
    clear_user_transient_state()
    assert "api_usage_stats" not in st.session_state


def test_master_upgrades_career_voice_batna_multilingual_streak_and_rbac(tmp_path: Path):
    """Verify JD matching, voice privacy/pace, BATNA/ZOPA, offer compare, multilingual prompt, streaks, reminders & RBAC."""
    from types import SimpleNamespace
    from database.db import fetch_cohort_summary, register_user, save_reminder_preferences, set_user_role
    from modules.analytics import compute_practice_streak, compute_readiness_indicator
    from modules.career_intelligence import extract_jd_skills, generate_jd_questions, match_resume_to_jd
    from modules.negotiation import build_batna_zopa_guide, compare_compensation_packages
    from utils.voice_helper import analyze_transcript_pacing, transcribe_audio_bytes

    demo_client = AIClient(api_key="", force_demo=True)

    # 1. Career Intelligence: JD skill extraction, matching, roadmap, and JD-based questions
    jd = "Hiring Python Backend Engineer with FastAPI, PostgreSQL, Redis, and Docker."
    skills = extract_jd_skills(jd)
    assert "FastAPI" in skills and "Docker" in skills
    match = match_resume_to_jd(
        resume_text="Python, FastAPI, SQL, Git",
        extracted_resume={"skills": ["Python", "FastAPI", "SQL", "Git"]},
        jd_text=jd,
        target_role="Backend Engineer",
        ai_client=demo_client,
    )
    assert 0.0 <= match["match_percent"] <= 100.0
    assert "FastAPI" in match["matched_skills"] and "Docker" in match["missing_skills"]
    assert len(match["learning_roadmap"]) >= 2
    assert "Demo Mode" in match["mode"]

    jd_qs = generate_jd_questions(jd, "Backend Engineer", "Fresher", 4, "Medium", ai_client=demo_client)
    assert len(jd_qs) == 4 and all("Demo Mode" in q["source"] for q in jd_qs)

    # 2. Voice Helper: offline honesty + measurable pacing
    tx_off = transcribe_audio_bytes(b"RIFFfakewavbytes", "audio/wav", ai_client=demo_client)
    assert tx_off["ok"] is False and "Live Gemini AI" in tx_off["error"]
    pace = analyze_transcript_pacing("Um I basically built a FastAPI backend service reducing latency by 40 percent.", duration_seconds=6.0)
    assert pace["word_count"] >= 10 and pace["filler_count"] >= 2 and pace["wpm"] is not None

    # 3. BATNA / ZOPA & Compensation Package Comparison
    bz = build_batna_zopa_guide(current_offer_lpa=6.0, target_lpa=8.0, walk_away_lpa=5.5, batna_text="Other interview loop")
    assert bz["zopa_exists"] is True and bz["zopa_range"] is not None
    cmp_rows = compare_compensation_packages([
        {"label": "A", "base_lpa": 6.0, "variable_lpa": 0.5, "joining_bonus_lpa": 0.5, "annual_equity_lpa": 0.0},
        {"label": "B", "base_lpa": 5.5, "variable_lpa": 0.8, "joining_bonus_lpa": 1.0, "annual_equity_lpa": 0.5},
    ])
    assert cmp_rows[0]["Year-1 Cash (LPA)"] == 7.0
    assert cmp_rows[1]["Year-1 Total (LPA)"] == 7.8

    # 4. Multilingual AIClient passes language instruction cleanly
    captured = {"sys": ""}

    class CaptureModels:
        def generate_content(self, model, contents, config=None):
            captured["sys"] = getattr(config, "system_instruction", "") or ""
            return SimpleNamespace(text="హలో", usage_metadata=None)

    te_client = AIClient(api_key="AIzaLangTest", force_demo=False, max_calls=5, language="Telugu (తెలుగు)")
    te_client._get_client = lambda: SimpleNamespace(models=CaptureModels())
    res_te = te_client.generate_text_with_meta("Say hello", use_cache=False)
    assert res_te.ok is True and "Telugu" in captured["sys"]

    # 5. Practice streak & readiness indicator strictly from saved data
    from datetime import datetime, timedelta
    today = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    yest = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    streak = compute_practice_streak(
        [{"created_at": today, "is_sample": 0}, {"created_at": yest, "is_sample": 0}],
        exclude_sample=True,
    )
    assert streak["current_streak_days"] == 2 and streak["practiced_today"] is True
    assert compute_readiness_indicator({"total_interviews": 0, "average_score": 0.0})["label"] == "Not Yet Measured"
    assert compute_readiness_indicator({"total_interviews": 5, "average_score": 8.3})["label"] == "Interview Ready"

    # 6. Opt-in reminders & strict RBAC for institute cohort monitor
    db_file = tmp_path / "rbac_test.db"
    init_db(db_path=db_file, seed_if_empty=False)
    _, _, uid_stu = register_user("stu_one", "pass1234", "Student One", db_path=db_file)
    _, _, uid_ins = register_user("inst_one", "pass1234", "Instructor One", db_path=db_file)
    assert uid_stu and uid_ins

    save_reminder_preferences(uid_stu, reminder_daily=True, reminder_weekly=False, reminder_goal=True, db_path=db_file)
    stu_prof = get_user_profile(uid_stu, db_path=db_file)
    assert stu_prof["reminder_daily"] == 1 and stu_prof["reminder_goal"] == 1

    # Student MUST be denied access to cohort view
    denied = fetch_cohort_summary(uid_stu, db_path=db_file)
    assert denied["authorized"] is False

    # Promote instructor -> authorized, sees students only without passwords
    ok_role, _ = set_user_role(uid_ins, "instructor", db_path=db_file)
    assert ok_role is True
    allowed = fetch_cohort_summary(uid_ins, db_path=db_file)
    assert allowed["authorized"] is True
    assert allowed["student_count"] >= 1
    assert all("password_hash" not in s and "salt" not in s for s in allowed["students"])



