"""Intelligent Coach Engine: Initial Assessment, AI Memory, Scenario Library, and Coaching Drills."""

from __future__ import annotations

from collections import Counter
from typing import Any

from modules.analytics import build_analytics_summary
from modules.answer_evaluator import CONFIDENCE_DISCLAIMER, evaluate_answer
from utils.ai_client import AIClient

ASSESSMENT_PROMPTS: list[dict[str, str]] = [
    {
        "topic": "Communication Clarity & Confidence",
        "category": "HR",
        "question": "Introduce yourself in 3–5 sentences for your target software role, highlighting one concrete project outcome.",
        "ideal_points": "Role fit, core stack, 1 measurable project deliverable, concise flow without hedging.",
    },
    {
        "topic": "Active Listening & Problem Solving",
        "category": "Situational",
        "question": "A teammate says your API change slowed down their dashboard by 2 seconds right before a Friday release. What exact steps do you take first?",
        "ideal_points": "Acknowledge teammate's urgency, verify metrics/logs, isolate root cause, communicate rollback/fix timeline.",
    },
    {
        "topic": "Persuasion & Professionalism",
        "category": "Behavioral",
        "question": "Your manager wants to skip automated tests to ship faster. Persuade them to keep a minimal test safety net without sounding confrontational.",
        "ideal_points": "Acknowledge deadline pressure, quantify production risk, propose fast smoke-test compromise.",
    },
]

SCENARIO_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "hiring_manager_intro",
        "title": "Speaking to a Hiring Manager",
        "difficulty": "Beginner",
        "category": "HR",
        "focus_skills": ["Communication Clarity", "Confidence", "Professionalism"],
        "situation": "You are meeting the Engineering Manager for the first 5 minutes of a final-round call.",
        "prompt": "Walk me through why you are interested in this role and one project where you owned the outcome end-to-end.",
        "ideal_points": "Clear 60-second pitch, personal ownership ('I' vs 'we'), measurable impact.",
    },
    {
        "id": "difficult_project",
        "title": "Explaining a Difficult Project",
        "difficulty": "Intermediate",
        "category": "Technical",
        "focus_skills": ["Problem Solving", "Communication Clarity", "Active Listening"],
        "situation": "The interviewer asks you to explain a complex technical bug or architecture bottleneck without getting lost in jargon.",
        "prompt": "Describe the hardest technical problem you solved recently: what failed, which trade-offs you weighed, and how you proved the fix worked.",
        "ideal_points": "Root cause isolation, alternatives compared, before/after metrics.",
    },
    {
        "id": "responding_to_criticism",
        "title": "Responding to Criticism",
        "difficulty": "Intermediate",
        "category": "Behavioral",
        "focus_skills": ["Professionalism", "Active Listening", "Confidence"],
        "situation": "During a code review or sprint retro, a senior engineer calls your module overly complicated and hard to maintain.",
        "prompt": "Respond constructively to their feedback, ask a clarifying question, and propose a path forward.",
        "ideal_points": "Stay calm without defensiveness, validate maintainability goal, ask for concrete simplification criteria.",
    },
    {
        "id": "salary_increase_ask",
        "title": "Asking for a Salary Increase",
        "difficulty": "Intermediate",
        "category": "Negotiation",
        "focus_skills": ["Persuasion", "Confidence", "Professionalism"],
        "situation": "You have taken on backend ownership over the past year and want to request a compensation revision during your review.",
        "prompt": "Make a structured, respectful case to your manager for raising your package by 20–25%.",
        "ideal_points": "Quantified deliverables, expanded scope, market benchmark framing, collaborative tone.",
    },
    {
        "id": "workplace_misunderstanding",
        "title": "Resolving Workplace Misunderstandings",
        "difficulty": "Beginner",
        "category": "Situational",
        "focus_skills": ["Active Listening", "Professionalism", "Communication Clarity"],
        "situation": "A QA engineer thought your API task was complete, while you expected them to test only the staging mock.",
        "prompt": "Send a message to align expectations, own your share of the gap, and confirm the next milestone.",
        "ideal_points": "No blame, clarify exact scope, confirm timeline and handoff check.",
    },
    {
        "id": "idea_to_management",
        "title": "Presenting an Idea to Management",
        "difficulty": "Advanced",
        "category": "Situational",
        "focus_skills": ["Persuasion", "Problem Solving", "Communication Clarity"],
        "situation": "Leadership is hesitant to invest 2 weeks refactoring a slow legacy billing script.",
        "prompt": "Pitch a phased 2-week plan showing business ROI, risk mitigation, and measurable success metrics.",
        "ideal_points": "Business impact (support tickets/latency/revenue risk), incremental milestone at week 1, rollback safety.",
    },
    {
        "id": "difficult_professional_questions",
        "title": "Handling Difficult Professional Questions",
        "difficulty": "Advanced",
        "category": "Behavioral",
        "focus_skills": ["Confidence", "Professionalism", "Active Listening"],
        "situation": "An interviewer probes directly about a missed deadline, short job stint, or weakness.",
        "prompt": "You missed a major release target on your last project — why should we trust you with critical deadlines here?",
        "ideal_points": "Honest ownership, specific process change implemented since, zero blame-shifting.",
    },
]

COACHING_EXAMPLES: dict[str, dict[str, str]] = {
    "Communication Clarity": {
        "problem": "Answers are either too long/unstructured or too brief without a clear takeaway.",
        "why": "Interviewers decide within 15 seconds whether your thought process is structured; rambling or one-line answers obscure your technical skill.",
        "weak": "Yeah so basically I worked on Python APIs and it was slow so we fixed the database and stuff.",
        "improved": "In our order service, API latency reached 1.8s. I profiled the SQL query, added a composite index, and cut latency below 250ms.",
        "strong": "Situation: Order checkout p95 latency spiked to 1.8s. Action: Using EXPLAIN ANALYZE, I identified a sequential scan on 4M rows and added a composite index on (user_id, created_at). Result: Latency dropped by 86% to 240ms with zero downtime.",
    },
    "Confidence (Text)": {
        "problem": "Frequent hedging ('maybe', 'I guess', 'sort of') weakens otherwise accurate answers.",
        "why": "Tentative wording makes interviewers doubt whether you actually led the work or understand the concept reliably.",
        "weak": "I guess maybe we could use Redis here, I'm not really sure if it helps.",
        "improved": "We should use Redis cache-aside here to reduce repeated database reads.",
        "strong": "I recommend Redis cache-aside with a 5-minute TTL for hot read paths, backed by Postgres as the source of truth to prevent stale writes.",
    },
    "Active Listening": {
        "problem": "Giving a memorized generic answer instead of addressing the exact constraint asked.",
        "why": "Ignoring constraints (scale, deadline, teammate concern) signals poor real-world collaboration.",
        "weak": "Unit tests are very important in software engineering and everyone should write 100% coverage.",
        "improved": "I understand Friday's deadline is tight; instead of full coverage today, let's add 3 critical smoke tests in 45 minutes.",
        "strong": "I hear the urgency for Friday's launch. To protect checkout without delaying release, I'll write 3 automated smoke tests covering payment and auth in 45 minutes and defer edge-case suites to Monday.",
    },
    "Persuasion": {
        "problem": "Stating opinions or salary requests without evidence, ROI, or benchmarks.",
        "why": "Managers and recruiters need concrete business or market justification to approve budget or scope changes.",
        "weak": "I want 12 LPA because my friend makes that much.",
        "improved": "Based on my backend ownership and market ranges for 2-year Python developers, I am targeting 12 LPA.",
        "strong": "Thank you for the 10.2 LPA offer. Given my 2 years scaling Python APIs (cutting p95 latency by 45%) and market benchmarks of 11.5–13 LPA for this scope, could we bridge toward 12 LPA via base or a joining bonus?",
    },
    "Professionalism": {
        "problem": "Defensive, blunt, or blame-shifting phrasing under disagreement or pressure.",
        "why": "Teams hire collaborators who stay respectful and solution-oriented during conflict.",
        "weak": "That idea makes no sense and QA always misses bugs anyway.",
        "improved": "I see a risk with that approach; let's review the staging edge cases together.",
        "strong": "I appreciate the goal of shipping quickly. My concern is potential data drift under retries — could we run a quick 10-minute staging check before finalizing?",
    },
    "Problem Solving": {
        "problem": "Jumping to one tool/solution without discussing trade-offs, edge cases, or failure modes.",
        "why": "Senior and product interviews evaluate *how* you reason when constraints change.",
        "weak": "I will just use microservices and Kubernetes for this app.",
        "improved": "I would start with a modular monolith for speed, then split high-load modules if traffic requires it.",
        "strong": "For 1,000 RPM, a modular monolith with Postgres minimizes network hops and ops overhead. If billing spikes independently, we can extract it behind an async queue while preserving idempotency.",
    },
}


def build_user_memory_context(
    sessions: list[dict[str, Any]],
    qa_rows: list[dict[str, Any]],
    negotiations: list[dict[str, Any]],
    challenges: list[dict[str, Any]] | None = None,
    exclude_sample: bool = False,
) -> dict[str, Any]:
    """Summarize prior SQLite sessions into adaptive AI Memory (avoiding repetition & tracking weak patterns)."""
    analytics = build_analytics_summary(sessions, qa_rows, negotiations, exclude_sample=exclude_sample)
    scoped_qa = [q for q in qa_rows if not (exclude_sample and q.get("is_sample"))]

    asked_questions = [str(q.get("question_text", "")).strip() for q in scoped_qa if q.get("question_text")]
    weakness_counter: Counter[str] = Counter()
    for q in scoped_qa:
        raw_w = str(q.get("weaknesses", "")).lower()
        if "hedg" in raw_w:
            weakness_counter["Hedging phrases lowering confidence"] += 1
        if "metric" in raw_w or "persuasion" in raw_w or "measurable" in raw_w:
            weakness_counter["Missing metrics / persuasion evidence"] += 1
        if "brief" in raw_w or "detail" in raw_w:
            weakness_counter["Brief or incomplete explanations"] += 1
        if "listening" in raw_w or "missed key" in raw_w:
            weakness_counter["Missing key prompt constraints (Active Listening)"] += 1
        if "structure" in raw_w or "star" in raw_w:
            weakness_counter["Unstructured delivery (needs STAR / 3-part flow)"] += 1

    skill_profile = analytics.get("skill_profile") or {}
    avg_score = float(analytics.get("average_score") or 0.0)
    if not sessions or avg_score == 0.0:
        skill_level = "Unassessed (Start Assessment)"
        rec_diff = "Easy"
    elif avg_score < 6.0:
        skill_level = "Beginner / Foundation"
        rec_diff = "Easy"
    elif avg_score < 7.5:
        skill_level = "Developing"
        rec_diff = "Medium"
    elif avg_score < 8.5:
        skill_level = "Proficient"
        rec_diff = "Medium"
    else:
        skill_level = "Advanced"
        rec_diff = "Hard"

    weakest_skill = min(skill_profile, key=skill_profile.get) if skill_profile else "Communication Clarity"
    strongest_skill = max(skill_profile, key=skill_profile.get) if skill_profile else "Professionalism"

    active_challenges = [c for c in (challenges or []) if c.get("status") == "active"]
    next_challenge = (
        active_challenges[0]["title"]
        if active_challenges
        else f"Practice a {rec_diff}-level scenario focusing on {weakest_skill}"
    )

    recurring = [label for label, _ in weakness_counter.most_common(3)]
    if not recurring and skill_profile:
        recurring = [f"Improve {weakest_skill} (currently {skill_profile[weakest_skill]}/10)"]

    return {
        "total_sessions": analytics["total_interviews"],
        "real_session_count": analytics["real_session_count"],
        "average_score": avg_score,
        "skill_level": skill_level,
        "recommended_difficulty": rec_diff,
        "asked_questions_history": asked_questions[:30],
        "recurring_weaknesses": recurring,
        "strongest_skill": strongest_skill,
        "weakest_skill": weakest_skill,
        "skill_profile": skill_profile,
        "next_recommended_challenge": next_challenge,
    }


def evaluate_initial_assessment(
    answers: list[str],
    experience_level: str = "Fresher",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Score the 3-prompt Initial Communication Assessment across all 6 skills."""
    client = ai_client or AIClient()
    per_question: list[dict[str, Any]] = []

    for prompt_meta, ans in zip(ASSESSMENT_PROMPTS, answers):
        ev = evaluate_answer(
            question=prompt_meta["question"],
            answer=ans.strip(),
            category=prompt_meta["category"],
            experience_level=experience_level,
            topic=prompt_meta["topic"],
            ideal_points=prompt_meta["ideal_points"],
            ai_client=client,
        )
        per_question.append({"prompt": prompt_meta, "answer": ans.strip(), "evaluation": ev})

    def mean_key(key: str, fallback: str = "overall_score") -> float:
        vals = [float(x["evaluation"].get(key, x["evaluation"].get(fallback, 6.0))) for x in per_question]
        return round(sum(vals) / max(1, len(vals)), 1)

    skill_scores = {
        "Communication Clarity": mean_key("communication_clarity", "clarity"),
        "Confidence (Text)": mean_key("confidence_indicators"),
        "Active Listening": mean_key("active_listening", "relevance"),
        "Persuasion": mean_key("persuasion"),
        "Professionalism": mean_key("professionalism"),
        "Problem Solving": mean_key("problem_solving"),
    }
    overall = round(sum(skill_scores.values()) / len(skill_scores), 1)
    if overall < 6.0:
        level = "Beginner / Foundation"
    elif overall < 7.5:
        level = "Developing"
    elif overall < 8.5:
        level = "Proficient"
    else:
        level = "Advanced"

    sorted_skills = sorted(skill_scores.items(), key=lambda kv: kv[1])
    weaknesses = [f"{name} ({score}/10)" for name, score in sorted_skills[:2]]
    strengths = [f"{name} ({score}/10)" for name, score in sorted_skills[-2:][::-1]]
    weakest_name = sorted_skills[0][0]

    recs = []
    for x in per_question:
        recs.extend(x["evaluation"].get("recommendations", []))
    unique_recs = list(dict.fromkeys(recs))[:4]
    mode_used = per_question[0]["evaluation"].get("mode", "Demo Mode (Offline Heuristic)") if per_question else "Demo Mode (Offline)"

    return {
        "overall_score": overall,
        "skill_level": level,
        "skill_scores": skill_scores,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "weakest_skill": weakest_name,
        "recommendations": unique_recs,
        "per_question": per_question,
        "confidence_note": CONFIDENCE_DISCLAIMER,
        "mode": mode_used,
    }


def get_adaptive_scenarios(skill_level: str = "Beginner / Foundation") -> list[dict[str, Any]]:
    """Order realistic scenarios to match the user's current skill level first."""
    if "Beginner" in skill_level or "Unassessed" in skill_level:
        order = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}
    elif "Developing" in skill_level:
        order = {"Intermediate": 0, "Beginner": 1, "Advanced": 2}
    else:
        order = {"Advanced": 0, "Intermediate": 1, "Beginner": 2}
    return sorted(SCENARIO_LIBRARY, key=lambda item: order.get(item["difficulty"], 1))


def generate_coaching_drill(
    weak_skill: str,
    difficulty: str = "Beginner",
    user_context: str = "",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Provide constructive coaching: problem, why ineffective, weak->improved->strong examples, and micro-exercise."""
    client = ai_client or AIClient()
    base = COACHING_EXAMPLES.get(weak_skill, COACHING_EXAMPLES["Communication Clarity"])

    if client.live_enabled:
        prompt = f"""
You are a supportive, constructive communication coach helping a candidate improve "{weak_skill}" at "{difficulty}" difficulty.
Candidate context: {user_context or 'Software engineering interview and negotiation preparation.'}

Return ONLY valid JSON:
{{
  "problem_identified": "Specific issue holding back {weak_skill}",
  "why_ineffective": "Constructive explanation of why this reduces impact",
  "weak_example": "A realistic weak response",
  "improved_example": "A clearer mid-tier improvement",
  "strong_example": "A strong, structured, confident response",
  "micro_exercise": "One short 2-3 sentence practice prompt at {difficulty} difficulty for the user to try right now"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.55)
        if res.used_live_ai and res.data and res.data.get("micro_exercise"):
            return {
                "skill": weak_skill,
                "difficulty": difficulty,
                "problem_identified": str(res.data.get("problem_identified", base["problem"])),
                "why_ineffective": str(res.data.get("why_ineffective", base["why"])),
                "weak_example": str(res.data.get("weak_example", base["weak"])),
                "improved_example": str(res.data.get("improved_example", base["improved"])),
                "strong_example": str(res.data.get("strong_example", base["strong"])),
                "micro_exercise": str(res.data["micro_exercise"]).strip(),
                "mode": res.mode_label,
            }

    if difficulty == "Beginner":
        exercise = f"Write 3 clear sentences practicing {weak_skill}: 1) state your main point directly, 2) give one concrete reason, 3) end with one measurable result."
    elif difficulty == "Intermediate":
        exercise = f"In 60–80 words, respond to a skeptical teammate or manager while demonstrating {weak_skill} and zero hedging phrases."
    else:
        exercise = f"Handle high-stakes executive pushback on a tight deadline or compensation cap in 4–5 crisp sentences showcasing {weak_skill}."

    return {
        "skill": weak_skill,
        "difficulty": difficulty,
        "problem_identified": base["problem"],
        "why_ineffective": base["why"],
        "weak_example": base["weak"],
        "improved_example": base["improved"],
        "strong_example": base["strong"],
        "micro_exercise": exercise,
        "mode": "Demo Mode (Offline)",
    }
