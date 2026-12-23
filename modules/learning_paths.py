"""Phase 5: Personalized Learning Paths, Daily Communication Challenges, and Adaptive Difficulty."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from modules.answer_evaluator import evaluate_answer
from utils.ai_client import AIClient

LEARNING_CURRICULUM: list[dict[str, Any]] = [
    {
        "module_key": "comm_clarity_basics",
        "title": "Structured 3-Part Answers & Zero Hedging",
        "pillar": "Communication Development",
        "level": "Beginner",
        "target_skill": "Communication Clarity",
        "activity": "Answer 1 HR or Behavioral prompt using: Direct Answer -> Reasoning -> Measurable Example.",
        "recommended_page": "pages/mock_interview.py",
    },
    {
        "module_key": "interview_star_foundation",
        "title": "STAR Storytelling & Resume Project Ownership",
        "pillar": "Interview Preparation",
        "level": "Beginner",
        "target_skill": "Active Listening",
        "activity": "Complete a 4-question Mock Interview explaining your personal contribution in a project.",
        "recommended_page": "pages/mock_interview.py",
    },
    {
        "module_key": "negotiation_anchoring_101",
        "title": "Salary Anchoring Without Apologizing",
        "pillar": "Salary Negotiation",
        "level": "Beginner",
        "target_skill": "Confidence (Text)",
        "activity": "Practice a New Job Offer Negotiation with Collaborative HR Partner using market range framing.",
        "recommended_page": "pages/negotiation_simulator.py",
    },
    {
        "module_key": "persuasion_evidence_speaking",
        "title": "Evidence-Backed Persuasion & Executive Pitching",
        "pillar": "Persuasion & Professional Speaking",
        "level": "Intermediate",
        "target_skill": "Persuasion",
        "activity": "Pitch a technical or salary case backed by latency, revenue, or delivery metrics.",
        "recommended_page": "pages/negotiation_simulator.py",
    },
    {
        "module_key": "conflict_deadline_tradeoffs",
        "title": "Constructive Disagreement & Deadline Trade-offs",
        "pillar": "Problem-Solving & Conflict Resolution",
        "level": "Intermediate",
        "target_skill": "Professionalism",
        "activity": "Run Project Deadline Negotiation or Workplace Conflict Resolution in Negotiation Coach.",
        "recommended_page": "pages/negotiation_simulator.py",
    },
    {
        "module_key": "interview_quick_sprint",
        "title": "25-Minute High-Pressure Full Interview Sprint",
        "pillar": "Interview Preparation",
        "level": "Intermediate",
        "target_skill": "Problem Solving",
        "activity": "Complete all 5 stages of Quick Interview Mode under timed budget.",
        "recommended_page": "pages/quick_interview.py",
    },
    {
        "module_key": "advanced_stress_and_scale",
        "title": "Stress Interviewer & High-Scale Architecture Defense",
        "pillar": "Interview Preparation",
        "level": "Advanced",
        "target_skill": "Problem Solving",
        "activity": "Complete a Hard-difficulty Technical/Situational interview with Stress interviewer.",
        "recommended_page": "pages/mock_interview.py",
    },
    {
        "module_key": "advanced_tough_comp_lead",
        "title": "Multi-Lever Negotiation vs Tough Compensation Lead",
        "pillar": "Salary Negotiation",
        "level": "Advanced",
        "target_skill": "Persuasion",
        "activity": "Negotiate base + joining bonus + 6-month review with Tough Compensation Lead scoring 8.0+.",
        "recommended_page": "pages/negotiation_simulator.py",
    },
]

DAILY_CHALLENGE_POOL: list[dict[str, Any]] = [
    {
        "challenge_key": "daily_difficult_idea",
        "title": "Explain a Difficult Idea Clearly",
        "category": "Technical",
        "topic": "Communication Clarity",
        "prompts": {
            "Easy": "Explain what an API or database index is to a non-technical friend in 3–4 simple sentences with an everyday analogy.",
            "Medium": "Explain how caching with Redis speeds up an application, plus one risk (stale data) you must manage, in 4 clear sentences.",
            "Hard": "Explain eventual consistency vs strong consistency to a product manager deciding checkout design, keeping jargon minimal and risk crystal clear.",
        },
        "ideal_points": "Plain analogy, core trade-off, clear direct summary without jargon overload.",
    },
    {
        "challenge_key": "daily_criticism",
        "title": "Respond to Professional Criticism",
        "category": "Behavioral",
        "topic": "Professionalism",
        "prompts": {
            "Easy": "A mentor tells you your presentation slides had too much text and felt rushed. Write a calm, constructive 3-sentence response.",
            "Medium": "During code review, a senior engineer says your module is hard to follow and lacks tests. Respond professionally and propose a concrete fix.",
            "Hard": "In front of stakeholders, a lead blames your service for a staging delay even though the root cause was a shared config issue. De-escalate and align on next steps.",
        },
        "ideal_points": "No defensiveness, acknowledge valid concern, concrete next action.",
    },
    {
        "challenge_key": "daily_persuade",
        "title": "Present an Idea Persuasively",
        "category": "Situational",
        "topic": "Persuasion",
        "prompts": {
            "Easy": "Convince your project team to spend 1 hour setting up automated code formatting and Git checks before final submission.",
            "Medium": "Persuade your manager to invest 2 days adding automated smoke tests on payment endpoints before next week's release.",
            "Hard": "Pitch a 2-week phased refactor of a slow legacy job to an executive who wants zero new engineering work this quarter.",
        },
        "ideal_points": "Acknowledge priority/budget, quantify ROI or risk reduced, propose low-risk milestone.",
    },
    {
        "challenge_key": "daily_disagreement",
        "title": "Handle a Disagreement",
        "category": "Situational",
        "topic": "Active Listening",
        "prompts": {
            "Easy": "A teammate wants to skip documentation to finish early. Disagree respectfully and suggest a 15-minute compromise.",
            "Medium": "Your teammate insists on NoSQL for highly relational order/payment data. Disagree using clear technical reasoning without sounding dismissive.",
            "Hard": "A product lead wants to expose an unauthenticated internal endpoint for a partner demo tomorrow. Push back firmly with a safe alternative.",
        },
        "ideal_points": "Validate teammate's goal, objective reasoning, concrete safe compromise.",
    },
    {
        "challenge_key": "daily_unexpected_question",
        "title": "Answer an Unexpected Interview Question",
        "category": "HR",
        "topic": "Confidence (Text)",
        "prompts": {
            "Easy": "Interviewer asks: 'Your resume shows no prior industry experience — why should we hire you over someone with 1 year of experience?'",
            "Medium": "Interviewer asks: 'Tell me about a time you failed or missed a goal, and what concretely changed in how you work afterward?'",
            "Hard": "Interviewer asks: 'If you join us and realize in month 2 that the role differs from what you expected, what would you do?'",
        },
        "ideal_points": "Calm composure, honest ownership, concrete proof/adaptability without hedging.",
    },
]


def determine_adaptive_tier(memory: dict[str, Any]) -> tuple[str, str]:
    """Map real historical average score to Learning Level and Daily Challenge Difficulty."""
    avg = float(memory.get("average_score") or 0.0)
    total = int(memory.get("total_sessions") or 0)
    if total == 0 or avg < 6.5:
        return "Beginner", "Easy"
    if avg < 8.0:
        return "Intermediate", "Medium"
    return "Advanced", "Hard"


def build_personalized_learning_path(
    memory: dict[str, Any],
    progress_map: dict[str, str],
) -> dict[str, Any]:
    """Build an ordered learning path prioritized by weakest skill and current proficiency."""
    rec_level, rec_diff = determine_adaptive_tier(memory)
    weakest_skill = memory.get("weakest_skill", "Communication Clarity")
    recurring = memory.get("recurring_weaknesses") or []

    level_priority = {
        "Beginner": {"Beginner": 0, "Intermediate": 1, "Advanced": 2},
        "Intermediate": {"Intermediate": 0, "Beginner": 1, "Advanced": 2},
        "Advanced": {"Advanced": 0, "Intermediate": 1, "Beginner": 2},
    }[rec_level]

    enriched: list[dict[str, Any]] = []
    for mod in LEARNING_CURRICULUM:
        status = progress_map.get(mod["module_key"], "not_started")
        skill_match = 0 if mod["target_skill"] == weakest_skill else 1
        lvl_rank = level_priority.get(mod["level"], 1)
        done_rank = 1 if status == "completed" else 0
        enriched.append(
            {
                **mod,
                "status": status,
                "is_priority_weakness": skill_match == 0,
                "_sort_key": (done_rank, skill_match, lvl_rank),
            }
        )

    enriched.sort(key=lambda m: m["_sort_key"])
    completed_count = sum(1 for m in enriched if m["status"] == "completed")
    return {
        "recommended_level": rec_level,
        "recommended_difficulty": rec_diff,
        "weakest_skill": weakest_skill,
        "recurring_weaknesses": recurring,
        "completed_count": completed_count,
        "total_modules": len(enriched),
        "modules": enriched,
    }


def get_todays_daily_challenge(
    memory: dict[str, Any],
    offset: int = 0,
    date_str: str | None = None,
) -> dict[str, Any]:
    """Select today's adaptive Daily Communication Challenge."""
    today = date_str or datetime.now().strftime("%Y-%m-%d")
    day_seed = datetime.strptime(today, "%Y-%m-%d").timetuple().tm_yday
    idx = (day_seed + offset) % len(DAILY_CHALLENGE_POOL)
    item = DAILY_CHALLENGE_POOL[idx]
    _, difficulty = determine_adaptive_tier(memory)
    return {
        "challenge_date": today,
        "challenge_key": item["challenge_key"],
        "title": item["title"],
        "category": item["category"],
        "topic": item["topic"],
        "difficulty": difficulty,
        "prompt": item["prompts"][difficulty],
        "ideal_points": item["ideal_points"],
    }


def evaluate_daily_challenge(
    challenge: dict[str, Any],
    response_text: str,
    experience_level: str = "Fresher",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Evaluate a Daily Challenge response using Live Gemini AI or Offline Rule-Based Demo Mode."""
    return evaluate_answer(
        question=challenge["prompt"],
        answer=response_text,
        category=challenge["category"],
        experience_level=experience_level,
        topic=challenge["topic"],
        ideal_points=challenge["ideal_points"],
        ai_client=ai_client,
    )


def generate_context_aware_learning_advice(
    memory: dict[str, Any],
    lpath: dict[str, Any],
    target_role: str = "Software Developer",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Generate context-aware learning recommendations via Live Gemini AI or Offline rules."""
    client = ai_client or AIClient()
    weakest = lpath.get("weakest_skill", "Communication Clarity")
    rec_level = lpath.get("recommended_level", "Beginner")
    next_mod = next((m for m in lpath.get("modules", []) if m.get("status") != "completed"), None)
    next_title = next_mod["title"] if next_mod else "All modules completed!"
    recurring = memory.get("recurring_weaknesses") or []

    if client.live_enabled:
        prompt = f"""
Create a concise 3-step personalized study recommendation for a candidate preparing for "{target_role}".
Profile summary:
- Learning level: {rec_level}
- Completed sessions: {memory.get('total_sessions', 0)} (avg {memory.get('average_score', 0)}/10)
- Weakest skill: {weakest}
- Recurring weaknesses: {', '.join(recurring) if recurring else 'None flagged yet'}
- Next unfinished curriculum module: {next_title}

Return ONLY valid JSON:
{{
  "focus_summary": "1-2 sentence encouragement & priority focus",
  "next_actions": ["Action 1", "Action 2", "Action 3"]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.35)
        if res.used_live_ai and res.data and isinstance(res.data.get("next_actions"), list):
            return {
                "focus_summary": str(res.data.get("focus_summary") or f"Focus on {weakest} at {rec_level} level."),
                "next_actions": [str(x) for x in res.data["next_actions"][:3]],
                "mode": res.mode_label,
            }

    actions = [
        f"Complete the next priority module: '{next_title}' targeting {weakest}.",
        f"Practice today's {lpath.get('recommended_difficulty', 'Easy')}-difficulty Daily Challenge without hedging words.",
    ]
    if recurring:
        actions.append(f"Directly address your recurring gap: {recurring[0]}.")
    else:
        actions.append("Complete one timed Quick Interview Mode sprint this week to calibrate pacing.")

    return {
        "focus_summary": (
            f"At your current {rec_level} track for {target_role}, improving **{weakest}** "
            "will deliver the fastest overall score gain."
        ),
        "next_actions": actions,
        "mode": "Demo Mode (Offline Rule-Based)",
    }
