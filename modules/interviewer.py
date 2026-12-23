"""Interactive one-question-at-a-time AI interviewer with adaptive difficulty and follow-ups."""

from __future__ import annotations

from typing import Any

from config import DIFFICULTY_LEVELS, INTERVIEWER_PERSONALITIES
from modules.answer_evaluator import evaluate_answer
from modules.question_generator import generate_followup_question, generate_question
from utils.ai_client import AIClient


def adjust_difficulty(current_difficulty: str, last_score: float, quality_flag: str = "adequate") -> tuple[str, str]:
    """Adapt question difficulty dynamically based on the candidate's latest answer score."""
    idx = DIFFICULTY_LEVELS.index(current_difficulty) if current_difficulty in DIFFICULTY_LEVELS else 1
    if quality_flag in {"incomplete", "off_topic"} or last_score < 5.5:
        new_idx = max(0, idx - 1)
    elif last_score >= 8.0 and quality_flag in {"strong", "adequate"}:
        new_idx = min(len(DIFFICULTY_LEVELS) - 1, idx + 1)
    else:
        new_idx = idx

    new_diff = DIFFICULTY_LEVELS[new_idx]
    if new_idx > idx:
        note = f"Difficulty increased to **{new_diff}** after your strong {last_score}/10 answer."
    elif new_idx < idx:
        note = f"Difficulty eased to **{new_diff}** to help reinforce core structure."
    else:
        note = f"Difficulty maintained at **{new_diff}**."
    return new_diff, note


def get_interviewer_intro(
    category: str,
    experience_level: str,
    personality: str,
    company: str,
    role: str,
) -> str:
    """Return a concise opening greeting matching the selected interviewer personality."""
    persona = INTERVIEWER_PERSONALITIES.get(personality, INTERVIEWER_PERSONALITIES["Friendly interviewer"])
    return (
        f"Hello! I will be conducting your **{category}** interview for the **{role}** position "
        f"at **{company}** ({experience_level}). Style: *{personality}* — {persona['short']}."
    )


def next_interview_step(
    category: str,
    experience_level: str,
    personality: str,
    company: str,
    role: str,
    current_question: dict[str, str],
    candidate_answer: str,
    asked_questions: list[str],
    next_question_number: int,
    total_questions: int,
    ai_client: AIClient | None = None,
    previous_qa: list[dict[str, Any]] | None = None,
    adaptive_followup: bool = True,
    current_difficulty: str = "Medium",
    planned_questions: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Evaluate answer, adapt difficulty, react in character, and generate follow-up or next question."""
    client = ai_client or AIClient()
    evaluation = evaluate_answer(
        question=current_question["question"],
        answer=candidate_answer,
        category=category,
        experience_level=experience_level,
        topic=current_question.get("topic", category),
        ideal_points=current_question.get("ideal_points", ""),
        ai_client=client,
    )
    eval_error = client.last_error

    next_difficulty, difficulty_note = adjust_difficulty(
        current_difficulty,
        float(evaluation["overall_score"]),
        str(evaluation.get("response_quality_flag", "adequate")),
    )

    reaction = _generate_interviewer_reaction(
        personality=personality,
        score=evaluation["overall_score"],
        quality_flag=str(evaluation.get("response_quality_flag", "adequate")),
        question=current_question["question"],
        answer=candidate_answer,
        ai_client=client,
    )

    next_q = None
    if next_question_number <= total_questions:
        already_followup = current_question.get("is_followup") == "true"
        q_flag = evaluation.get("response_quality_flag", "adequate")
        should_followup = adaptive_followup and not already_followup and (
            q_flag in {"incomplete", "unclear", "off_topic"}
            or next_question_number % 2 == 0
            or evaluation["overall_score"] < 6.5
        )
        if should_followup:
            next_q = generate_followup_question(
                category=category,
                experience_level=experience_level,
                personality=personality,
                company=company,
                role=role,
                last_question=current_question,
                last_answer=candidate_answer,
                last_evaluation=evaluation,
                asked_questions=asked_questions,
                ai_client=client,
                difficulty=next_difficulty,
            )
        else:
            unused_planned = [
                pq for pq in (planned_questions or [])
                if pq.get("question") not in set(asked_questions)
            ]
            if unused_planned:
                next_q = dict(unused_planned[0])
                next_q["difficulty"] = next_difficulty
            else:
                next_q = generate_question(
                    category=category,
                    experience_level=experience_level,
                    personality=personality,
                    company=company,
                    role=role,
                    asked_questions=asked_questions,
                    question_number=next_question_number,
                    ai_client=client,
                    previous_qa=previous_qa,
                    difficulty=next_difficulty,
                )

    if eval_error and not client.last_error:
        client.last_error = eval_error

    return {
        "evaluation": evaluation,
        "interviewer_reaction": reaction,
        "next_question": next_q,
        "next_difficulty": next_difficulty,
        "difficulty_note": difficulty_note,
    }


def _generate_interviewer_reaction(
    personality: str,
    score: float,
    quality_flag: str,
    question: str,
    answer: str,
    ai_client: AIClient,
) -> str:
    """Generate a brief, realistic 1-2 sentence interviewer response without extra API burst calls."""
    if quality_flag == "incomplete":
        return "That felt a bit cut off — let's give you a chance to complete that thought clearly."
    if quality_flag == "off_topic":
        return "I noticed your response drifted away from the core question; let's refocus directly on the scenario."

    if personality == "Friendly interviewer":
        if score >= 7.5:
            return "That was really well explained — I appreciate the clarity and structure. Let's continue!"
        return "Thanks for walking through your thoughts! Adding a quick concrete example will make it even stronger. Let's explore further."
    if personality == "Strict interviewer":
        if score >= 7.5:
            return "Acceptable and reasonably precise. Let's probe deeper."
        return "Your answer lacked precision and measurable detail. Tighten that up on the next prompt."
    if personality == "Stress interviewer":
        return "Understood. Keep your pace crisp — let's test your reasoning under pressure next."
    if personality == "Technical interviewer":
        if score >= 7.5:
            return "Solid technical reasoning. Let's inspect another layer of this."
        return "Make sure you also think through complexity and edge cases. Let's move forward."
    return "Thank you for sharing that perspective. Let's proceed to the next question."


def summarize_interview_session(
    qa_history: list[dict[str, Any]],
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Aggregate 6-skill + technical scores, weakest areas, improved examples, and next challenge."""
    if not qa_history:
        return {
            "overall_score": 0.0,
            "summary": "No answers recorded.",
            "dimension_averages": {},
            "weakest_dimension": "",
            "top_strengths": [],
            "focus_areas": [],
            "recommendations": [],
            "sample_improved_answer": "",
            "next_recommended_challenge": "Complete a 4-question Mock Interview to benchmark your skills.",
            "mode": "Demo Mode (Offline)",
        }

    def avg_dim(key: str, fallback_key: str = "overall_score") -> float:
        vals = [float(item["evaluation"].get(key, item["evaluation"].get(fallback_key, 0.0))) for item in qa_history]
        return round(sum(vals) / len(vals), 2)

    dim_avgs = {
        "Technical Knowledge": avg_dim("technical_correctness"),
        "Communication Clarity": avg_dim("communication_clarity", "clarity"),
        "Confidence (Text)": avg_dim("confidence_indicators"),
        "Active Listening": avg_dim("active_listening", "relevance"),
        "Persuasion": avg_dim("persuasion", "communication_skills"),
        "Professionalism": avg_dim("professionalism", "communication_skills"),
        "Problem Solving": avg_dim("problem_solving", "relevance"),
    }
    avg_score = avg_dim("overall_score")
    weakest_dim = min(dim_avgs, key=dim_avgs.get)

    strengths: list[str] = []
    weaknesses: list[str] = []
    recs: list[str] = []
    sample_improved = ""
    for item in qa_history:
        ev = item["evaluation"]
        strengths.extend(ev.get("strengths", []))
        weaknesses.extend(ev.get("weaknesses", []))
        recs.extend(ev.get("recommendations", []))
        if not sample_improved and ev.get("improved_sample_answer"):
            sample_improved = str(ev["improved_sample_answer"])

    unique_strengths = list(dict.fromkeys(strengths))[:3]
    unique_weaknesses = list(dict.fromkeys(weaknesses))[:3]
    unique_recs = list(dict.fromkeys(recs))[:4]
    next_challenge = f"Practice a focused drill on {weakest_dim} (currently {dim_avgs[weakest_dim]}/10) to push past 8.0/10."
    summary = (
        f"Completed {len(qa_history)} questions with an average score of {avg_score}/10. "
        f"Lowest dimension: {weakest_dim} ({dim_avgs[weakest_dim]}/10). "
        f"Priority improvement: {unique_weaknesses[0] if unique_weaknesses else 'Add measurable outcomes.'}"
    )
    used_mode = "Demo Mode (Offline)"

    client = ai_client or AIClient()
    if client.live_enabled:
        qa_digest = "\n".join(
            f"- Topic: {(it.get('question') or {}).get('topic', 'General')} | Score: {it['evaluation'].get('overall_score')}/10 | "
            f"Weakness: {(it['evaluation'].get('weaknesses') or [''])[0]}"
            for it in qa_history
        )
        prompt = f"""
Synthesize an end-of-interview coaching summary for a candidate who scored {avg_score}/10 overall.
Dimension averages: {dim_avgs}. Weakest dimension: {weakest_dim}.
Question breakdown:
{qa_digest}

Return valid JSON:
{{
  "summary": "2-3 encouraging, honest sentences summarizing overall performance and weakest dimension",
  "recommendations": ["3 personalized, concrete improvement drills targeting the weakest areas"],
  "next_recommended_challenge": "One specific next practice challenge tailored to the weakest area"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.4)
        if res.used_live_ai and res.data and res.data.get("summary"):
            summary = str(res.data["summary"]).strip()
            if res.data.get("recommendations"):
                unique_recs = [str(r).strip() for r in res.data["recommendations"][:4]]
            if res.data.get("next_recommended_challenge"):
                next_challenge = str(res.data["next_recommended_challenge"]).strip()
            used_mode = res.mode_label

    return {
        "overall_score": avg_score,
        "summary": summary,
        "dimension_averages": dim_avgs,
        "weakest_dimension": weakest_dim,
        "top_strengths": unique_strengths,
        "focus_areas": unique_weaknesses,
        "recommendations": unique_recs,
        "sample_improved_answer": sample_improved,
        "next_recommended_challenge": next_challenge,
        "mode": used_mode,
    }
