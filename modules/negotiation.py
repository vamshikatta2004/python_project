"""Intelligent Negotiation Simulator supporting salary, offer, conflict, deadline, collaboration, and disagreement."""

from __future__ import annotations

import re
from typing import Any

from config import NEGOTIATION_SCENARIOS, RECRUITER_PERSONAS
from utils.ai_client import AIClient

NEGOTIATION_DISCLAIMER = (
    "Disclaimer: This simulator is for practice and educational coaching only. "
    "It does not guarantee real-world salary or workplace outcomes."
)


def is_workplace_scenario(scenario_type: str) -> bool:
    """Return True for non-salary workplace negotiation scenarios (conflict, deadline, collaboration, disagreement)."""
    meta = NEGOTIATION_SCENARIOS.get(scenario_type, {})
    return meta.get("mode") == "workplace"


def compute_initial_offer(
    current_salary_lpa: float,
    expected_salary_lpa: float,
    experience_level: str,
    persona: str,
    scenario_type: str = "New Job Offer Negotiation",
) -> tuple[float, float]:
    """Compute initial offer (LPA) or initial alignment (%) and stretch ceiling."""
    flexibility = RECRUITER_PERSONAS.get(persona, {}).get("flexibility", 0.55)
    if is_workplace_scenario(scenario_type):
        initial_align = 40.0
        max_align = round(min(98.0, 78.0 + flexibility * 20.0), 1)
        return initial_align, max_align

    if scenario_type == "Annual Appraisal / Salary Raise":
        base = current_salary_lpa if current_salary_lpa > 0 else max(5.0, expected_salary_lpa * 0.85)
        initial_offer = round(max(3.0, base * 1.07), 2)
    elif scenario_type == "Joining Bonus & Relocation Package":
        initial_offer = round(max(3.0, expected_salary_lpa * 0.86), 2)
    elif experience_level == "Fresher":
        initial_offer = round(max(3.6, expected_salary_lpa * 0.80), 2)
    else:
        hike_floor = current_salary_lpa * 1.15 if current_salary_lpa > 0 else expected_salary_lpa * 0.78
        anchor_base = min(expected_salary_lpa * 0.88, max(hike_floor, expected_salary_lpa * 0.78))
        initial_offer = round(max(3.0, anchor_base), 2)

    gap = max(0.5, expected_salary_lpa - initial_offer)
    max_stretch = round(initial_offer + gap * (0.65 + flexibility * 0.35), 2)
    return initial_offer, max_stretch


def start_negotiation(
    company: str,
    role: str,
    experience_level: str,
    persona: str,
    current_salary_lpa: float,
    expected_salary_lpa: float,
    ai_client: AIClient | None = None,
    scenario_type: str = "New Job Offer Negotiation",
) -> dict[str, Any]:
    """Initialize a compensation or workplace negotiation simulation."""
    workplace = is_workplace_scenario(scenario_type)
    initial_val, max_stretch = compute_initial_offer(
        current_salary_lpa, expected_salary_lpa, experience_level, persona, scenario_type
    )
    client = ai_client or AIClient()
    persona_info = RECRUITER_PERSONAS.get(persona, RECRUITER_PERSONAS["Collaborative HR Partner"])
    scenario_info = NEGOTIATION_SCENARIOS.get(scenario_type, NEGOTIATION_SCENARIOS["New Job Offer Negotiation"])

    opening_message = ""
    tips: list[str] = []
    suggested_responses: list[str] = []
    used_mode = "Demo Mode (Offline)"

    if client.live_enabled:
        target_ctx = (
            f"Initial stakeholder alignment: {initial_val}% (target 90%+)"
            if workplace
            else f"Candidate current CTC: {current_salary_lpa} LPA. Expected CTC: {expected_salary_lpa} LPA. Initial offer: {initial_val} LPA."
        )
        prompt = f"""
You are a "{persona}" ({persona_info['description']}; {persona_info['tone']}) at {company} in a "{scenario_type}" discussion ({scenario_info['description']}).
Role: {role} ({experience_level}).
{target_ctx}

Return valid JSON:
{{
  "recruiter_message": "Natural 2-3 sentence opening setting up the negotiation tension",
  "tips": ["3 short negotiation coaching tips for the candidate's first reply"],
  "suggested_responses": ["2 realistic candidate reply options demonstrating listening, reasoning, and flexibility"]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.6)
        if res.used_live_ai and res.data and res.data.get("recruiter_message"):
            opening_message = str(res.data["recruiter_message"]).strip()
            tips = list(res.data.get("tips") or [])
            suggested_responses = list(res.data.get("suggested_responses") or [])
            used_mode = res.mode_label

    if not opening_message:
        opening_message = _build_demo_opening(
            company, role, experience_level, persona, scenario_type, initial_val
        )
        tips = _build_demo_opening_tips(scenario_type, expected_salary_lpa)
        suggested_responses = _build_demo_opening_suggestions(
            company, role, scenario_type, initial_val, expected_salary_lpa
        )

    return {
        "scenario_type": scenario_type,
        "is_workplace": workplace,
        "metric_unit": "% Alignment" if workplace else "LPA",
        "initial_offer_lpa": initial_val,
        "current_offer_lpa": initial_val,
        "max_stretch_lpa": max_stretch,
        "recruiter_message": opening_message,
        "tips": tips,
        "suggested_responses": suggested_responses,
        "mode": used_mode,
    }


def _build_demo_opening(
    company: str,
    role: str,
    experience_level: str,
    persona: str,
    scenario_type: str,
    initial_val: float,
) -> str:
    if scenario_type == "Workplace Conflict Resolution":
        return (
            f"Look, as a {role} on our {company} team, I feel my frontend bug fixes keep getting blocked because your backend PRs "
            "change response fields without warning. Honestly, it's slowing down the whole sprint. How do you suggest we fix this?"
        )
    if scenario_type == "Project Deadline Negotiation":
        return (
            f"Leadership just promised the client a full production launch at {company} next Friday — 10 days earlier than planned. "
            f"As the {role}, I need all 5 planned features live by Friday. Can you commit to that?"
        )
    if scenario_type == "Team Collaboration & Ownership":
        return (
            f"Our platform team and your {role} squad at {company} both have competing Q4 goals, and nobody wants to own "
            "maintaining the shared auth webhook. If you don't take it, it stays unowned. What's your proposal?"
        )
    if scenario_type == "Professional Disagreement Resolution":
        return (
            f"I've reviewed your proposal at {company}, and as a senior lead I think splitting into 4 microservices right now "
            "is unnecessary — let's keep everything in one script and skip automated integration tests for speed. Do you disagree?"
        )
    if scenario_type == "Annual Appraisal / Salary Raise":
        return (
            f"Thanks for sitting down for your annual review at {company}. Given your contributions as a {role} "
            f"and our current appraisal budget, we are proposing a revised CTC of **{initial_val:.2f} LPA**. "
            "How are you feeling about this revision?"
        )
    if scenario_type == "Competing Offer Discussion":
        return (
            f"We're very keen to have you join {company} as a {role}. Our approved compensation package is "
            f"**{initial_val:.2f} LPA** CTC. You mentioned evaluating other opportunities — where do things stand?"
        )
    if scenario_type == "Joining Bonus & Relocation Package":
        return (
            f"Our fixed base band for {role} ({experience_level}) at {company} puts the initial offer at "
            f"**{initial_val:.2f} LPA**. Fixed bands are tight this quarter, so let's discuss how the total package looks to you."
        )
    if persona == "Startup Founder / Hiring Manager":
        return (
            f"Welcome! We'd love you to build core systems with us at {company} as a {role}. "
            f"We're extending **{initial_val:.2f} LPA** cash CTC plus early ESOP upside. How does that compare with your target?"
        )
    return (
        f"Hi! The team at {company} loved your interviews for the {role} position. "
        f"Based on our {experience_level} compensation band, we are pleased to extend an initial offer "
        f"of **{initial_val:.2f} LPA** CTC. How does this align with your expectations?"
    )


def _build_demo_opening_tips(scenario_type: str, expected_salary_lpa: float) -> list[str]:
    if scenario_type == "Workplace Conflict Resolution":
        return [
            "Validate the teammate's frustration first without getting defensive (Active Listening).",
            "Propose a lightweight shared process (API contract check / Slack ping) rather than debating blame.",
        ]
    if scenario_type == "Project Deadline Negotiation":
        return [
            "Acknowledge the client urgency before explaining technical constraints.",
            "Offer a phased cutline (Phase 1 MVP core features Friday, Phase 2 next week) to protect quality.",
        ]
    if scenario_type == "Team Collaboration & Ownership":
        return [
            "Focus on shared user impact and propose clear SLA boundaries or rotating/shared ownership.",
            "Avoid flat refusal; trade scope or support capacity to make ownership fair.",
        ]
    if scenario_type == "Professional Disagreement Resolution":
        return [
            "Acknowledge the lead's valid goal (delivery speed & avoiding premature complexity).",
            "Present concrete risk data and offer a small reversible safeguard rather than an all-or-nothing pushback.",
        ]
    if scenario_type == "Annual Appraisal / Salary Raise":
        return [
            "Anchor on measurable deliverables and expanded ownership from the last 6–12 months.",
            f"Frame {expected_salary_lpa:.2f} LPA as market alignment for your current scope rather than a personal demand.",
            "Ask about a mid-year review milestone if the annual hike pool is capped.",
        ]
    if scenario_type == "Competing Offer Discussion":
        return [
            "Reiterate that this company is your top choice before referencing a competing offer.",
            "Share concrete numbers calmly without issuing an ultimatum.",
        ]
    if scenario_type == "Joining Bonus & Relocation Package":
        return [
            "Acknowledge the fixed band constraint and pivot smoothly to one-time joining bonus or relocation.",
            "Highlight immediate transition costs or variable-to-fixed conversion options.",
        ]
    return [
        "Express enthusiasm for the role first before discussing numbers.",
        f"Anchor calmly near your target ({expected_salary_lpa:.2f} LPA) backed by skills and project impact.",
        "Avoid giving a hard ultimatum in turn 1; ask whether there is room in base, variable, or joining bonus.",
    ]


def _build_demo_opening_suggestions(
    company: str,
    role: str,
    scenario_type: str,
    initial_val: float,
    expected_salary_lpa: float,
) -> list[str]:
    if scenario_type == "Workplace Conflict Resolution":
        return [
            "I hear how frustrating unexpected API changes are right before testing. I should have flagged that schema update earlier. Going forward, can we add a quick PR checklist and notify #frontend 24 hours before merging breaking fields?",
            "You're completely right that silent field changes hurt sprint velocity. Let's lock the API contract for this sprint today, and I'll add a schema check test so your UI isn't surprised again.",
        ]
    if scenario_type == "Project Deadline Negotiation":
        return [
            "I understand the client launch is critical for the business. Shipping all 5 features untested risks checkout outages, so I propose delivering the 3 core MVP flows reliably this Friday and shipping the remaining 2 analytics widgets next Wednesday. Does that phased plan work?",
            "I share the goal of hitting Friday's client demo. To keep quality safe, if we cut or defer the non-critical export feature by 4 days, our team can guarantee zero regressions on the main flow.",
        ]
    if scenario_type == "Team Collaboration & Ownership":
        return [
            "Good point — an unowned webhook hurts both teams' reliability. Our squad can take primary maintenance for the webhook SLAs if your team handles initial consumer alert triage and shares documentation updates.",
            "Let's split ownership cleanly based on where changes originate: my team owns core auth reliability and uptime, while we set up an automated contract test so both squads catch issues early.",
        ]
    if scenario_type == "Professional Disagreement Resolution":
        return [
            "I completely agree we shouldn't over-engineer microservices right now. My only concern with skipping integration tests is silent billing regressions; if we keep a modular monolith and add 3 fast 5-minute smoke tests, we get speed without outage risk.",
            "You make a fair point about avoiding premature complexity. Let's keep the single deployable service, and just spend 30 minutes adding an automated smoke check on the critical payment path.",
        ]
    if scenario_type == "Annual Appraisal / Salary Raise":
        return [
            f"Thank you for recognizing my work at {company}. Over the past year I delivered key {role} milestones and took on extra ownership. Based on that impact and market benchmarks, I was hoping for closer to {expected_salary_lpa:.2f} LPA. Can we review how to bridge that?",
            f"I appreciate the revision to {initial_val:.2f} LPA. Given the production improvements I led, is there scope to reach {expected_salary_lpa:.2f} LPA or pair this with a performance bonus milestone?",
        ]
    if scenario_type == "Competing Offer Discussion":
        return [
            f"I'm genuinely excited about {company} and the {role} team is my first preference. I do have another offer closer to {expected_salary_lpa:.2f} LPA — if we can bridge nearer to that range, I would be happy to sign right away.",
            f"Thank you for the {initial_val:.2f} LPA offer. Because {company} aligns best with my career goals, I wanted to be transparent that my other benchmark is around {expected_salary_lpa:.2f} LPA. Is there flexibility?",
        ]
    return [
        f"Thank you so much for the offer — I am very excited about joining {company} as a {role}. Based on my relevant skills and the market range for this role, I was expecting closer to {expected_salary_lpa:.2f} LPA. Is there flexibility to bridge that gap?",
        f"I appreciate the {initial_val:.2f} LPA offer and look forward to contributing to {company}. Given my experience and the impact I can bring from day one, could we explore a package around {expected_salary_lpa:.2f} LPA, either via fixed pay or a joining bonus?",
    ]


def _detect_user_strategy(candidate_message: str) -> str:
    """Classify the user's negotiation strategy to adapt counterpart responses dynamically."""
    lower = candidate_message.lower()
    if any(w in lower for w in ["unfair", "insult", "ridiculous", "demand", "never", "impossible", "your fault", "stupid"]):
        return "defensive_or_rigid"
    if any(w in lower for w in ["phase", "split", "compromise", "bonus", "esop", "equity", "checklist", "smoke", "flexible", "option"]):
        return "creative_flexible"
    if any(w in lower for w in ["understand", "hear", "agree", "appreciate", "fair point", "share the goal"]):
        return "collaborative_listening"
    if any(w in lower for w in ["market", "benchmark", "risk", "latency", "metric", "impact", "data", "outage"]):
        return "assertive_data_driven"
    return "neutral"


def respond_to_candidate(
    company: str,
    role: str,
    experience_level: str,
    persona: str,
    current_salary_lpa: float,
    expected_salary_lpa: float,
    current_offer_lpa: float,
    max_stretch_lpa: float,
    history: list[dict[str, str]],
    candidate_message: str,
    turn_number: int,
    ai_client: AIClient | None = None,
    scenario_type: str = "New Job Offer Negotiation",
) -> dict[str, Any]:
    """Adapt counterpart response to user's negotiation strategy and update offer or alignment %."""
    client = ai_client or AIClient()
    workplace = is_workplace_scenario(scenario_type)
    persona_info = RECRUITER_PERSONAS.get(persona, RECRUITER_PERSONAS["Collaborative HR Partner"])
    strategy_detected = _detect_user_strategy(candidate_message)

    if client.live_enabled:
        formatted_history = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-6:])
        metric_desc = (
            f"Current Stakeholder Alignment: {current_offer_lpa}% (max realistic: {max_stretch_lpa}%)"
            if workplace
            else f"Current offer on table: {current_offer_lpa} LPA (max stretch: {max_stretch_lpa} LPA; Target: {expected_salary_lpa} LPA)"
        )
        prompt = f"""
You are a "{persona}" ({persona_info['description']}; {persona_info['tone']}) at {company} for {role} ({experience_level}).
Scenario: {scenario_type}.
{metric_desc}
Detected candidate strategy: {strategy_detected}. Turn: {turn_number}.

Recent conversation:
{formatted_history}
CANDIDATE: {candidate_message}

Adapt your tone and concession to the candidate's strategy (reward empathy, data, and creative trade-offs; push back calmly on rigid/defensive tone).
Return valid JSON:
{{
  "recruiter_message": "Realistic 2-4 sentence counterpart reply directly addressing candidate's points",
  "new_offer_lpa": {current_offer_lpa},
  "deal_status": "ongoing" | "accepted" | "stalled",
  "tips": ["2-3 tactical tips for the candidate's next move"],
  "suggested_responses": ["2 strong response options"]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.55)
        if res.used_live_ai and res.data and res.data.get("recruiter_message"):
            try:
                proposed = float(res.data.get("new_offer_lpa", current_offer_lpa))
            except (TypeError, ValueError):
                proposed = current_offer_lpa
            clamped_val = round(max(current_offer_lpa, min(max_stretch_lpa, proposed)), 2)
            return {
                "recruiter_message": str(res.data["recruiter_message"]).strip(),
                "new_offer_lpa": clamped_val,
                "deal_status": str(res.data.get("deal_status", "ongoing")),
                "strategy_detected": strategy_detected,
                "tips": list(res.data.get("tips") or []),
                "suggested_responses": list(res.data.get("suggested_responses") or []),
                "mode": res.mode_label,
            }

    lower = candidate_message.lower()
    if any(kw in lower for kw in ["accept", "sounds good", "deal", "agree to", "happy to proceed", "let's proceed", "confirmed"]):
        if "if " not in lower and "bridge" not in lower:
            final_msg = (
                f"Great — we're aligned on the {scenario_type} plan at {company} (**{current_offer_lpa:.0f}% alignment**). Let's document the next steps!"
                if workplace
                else f"Wonderful! We are thrilled to finalize your {role} compensation at {company} at **{current_offer_lpa:.2f} LPA**."
            )
            return {
                "recruiter_message": final_msg,
                "new_offer_lpa": current_offer_lpa,
                "deal_status": "accepted",
                "strategy_detected": strategy_detected,
                "tips": ["Click 'Finish & Evaluate' to review your detailed 6-dimension scorecard."],
                "suggested_responses": [],
                "mode": "Demo Mode (Offline)",
            }

    remaining_room = max(0.0, max_stretch_lpa - current_offer_lpa)
    if strategy_detected == "defensive_or_rigid":
        new_val = current_offer_lpa
        msg = (
            f"I want us to solve this constructively, but rigid or blaming phrasing makes alignment harder. "
            f"Let's step back — what specific trade-off or safeguard would work for both sides?"
            if workplace
            else f"I understand compensation matters, though collaborative dialogue works best here. Our figure stays at **{current_offer_lpa:.2f} LPA** unless we focus on value and structure."
        )
    elif workplace:
        bump = round(min(remaining_room, 14.0 if strategy_detected == "neutral" else 24.0), 1)
        new_val = round(min(max_stretch_lpa, current_offer_lpa + bump), 1)
        if strategy_detected == "creative_flexible":
            msg = (
                f"That phased trade-off actually solves my biggest concern while keeping risk low (alignment now **{new_val:.0f}%**). "
                "If we lock the success criteria and owner today, I can support that plan."
            )
        elif strategy_detected == "collaborative_listening":
            msg = (
                f"I appreciate you acknowledging the constraint instead of escalating (alignment now **{new_val:.0f}%**). "
                "What concrete milestone or check-in guarantees we don't slip again?"
            )
        else:
            msg = (
                f"Your data points make sense (alignment improved to **{new_val:.0f}%**). "
                "Let's clarify one fallback option so stakeholders feel comfortable."
            )
    elif remaining_room <= 0.05:
        new_val = current_offer_lpa
        msg = (
            f"We've stretched to the top of our approved band at **{current_offer_lpa:.2f} LPA**. "
            "While fixed cash cannot move higher right now, we can include a formal 6-month compensation review."
        )
    else:
        strength_signals = sum([
            any(w in lower for w in ["market", "benchmark", "range", "industry", "research", "parity"]),
            any(w in lower for w in ["impact", "experience", "project", "delivered", "skills", "value", "internship", "milestone", "ownership"]),
            any(w in lower for w in ["bonus", "variable", "equity", "esop", "relocation", "total", "flexible", "review"]),
            any(w in lower for w in ["thank", "excited", "appreciate", "look forward", "first preference"]),
        ])
        step_ratio = 0.25 + (0.14 * strength_signals)
        bump = round(min(remaining_room, max(0.15, remaining_room * step_ratio)), 2)
        new_val = round(min(max_stretch_lpa, current_offer_lpa + bump), 2)
        if "esop" in lower or "equity" in lower or persona == "Startup Founder / Hiring Manager":
            msg = (
                f"I appreciate your builder mindset and flexibility on structure. We can revise the cash package to **{new_val:.2f} LPA** "
                "and add an accelerated 6-month performance review plus equity refresh eligibility. Does that work?"
            )
        elif "competing" in lower or "other offer" in lower or scenario_type == "Competing Offer Discussion":
            msg = (
                f"Thanks for being transparent about your competing benchmark and prioritizing {company}. "
                f"Leadership approved a revised offer of **{new_val:.2f} LPA** to narrow that gap. How does that look?"
            )
        elif "bonus" in lower or "joining" in lower or "relocation" in lower:
            msg = (
                f"I appreciate your constructive flexibility on pay structure. We can bring the total package to **{new_val:.2f} LPA** "
                "by adding a joining/relocation component. Does that work for you?"
            )
        else:
            msg = (
                f"Thank you for outlining your contributions clearly. While {expected_salary_lpa:.2f} LPA exceeds our midpoint, "
                f"we can move up to **{new_val:.2f} LPA** for this {role} role. How do you feel about this revised figure?"
            )

    if workplace:
        tips = [
            "Confirm concrete owners and dates to lock alignment above 85%.",
            "Keep tone neutral, brief, and focused on shared outcomes.",
        ]
        suggested = [
            "Sounds aligned — I'll document the owners, milestones, and fallback plan in our sprint channel today so both teams stay in sync.",
            "Great, let's confirm those two guardrails and review progress together at our mid-week check-in.",
        ]
    else:
        mid_target = round((new_val + expected_salary_lpa) / 2, 2)
        tips = [
            "Acknowledge the movement positively before making any further ask.",
            "If fixed CTC is nearing the ceiling, negotiate joining bonus, relocation, or an early appraisal clause.",
        ]
        suggested = [
            f"Thank you for moving to {new_val:.2f} LPA. If we can add a one-time joining bonus or bridge closer to {mid_target:.2f} LPA, I am ready to confirm immediately.",
            f"I really appreciate the revision to {new_val:.2f} LPA and the team's support. That works well for me — let's proceed!",
        ]

    return {
        "recruiter_message": msg,
        "new_offer_lpa": new_val,
        "deal_status": "ongoing",
        "strategy_detected": strategy_detected,
        "tips": tips,
        "suggested_responses": suggested,
        "mode": "Demo Mode (Offline)",
    }


def evaluate_negotiation(
    company: str,
    role: str,
    experience_level: str,
    persona: str,
    current_salary_lpa: float,
    expected_salary_lpa: float,
    initial_offer_lpa: float,
    final_offer_lpa: float,
    transcript: list[dict[str, str]],
    ai_client: AIClient | None = None,
    scenario_type: str = "New Job Offer Negotiation",
) -> dict[str, Any]:
    """Evaluate negotiation across Persuasion, Reasoning, Professionalism, Listening, Flexibility, and Outcome."""
    client = ai_client or AIClient()
    workplace = is_workplace_scenario(scenario_type)
    candidate_msgs = [m["content"] for m in transcript if m["role"] == "candidate"]

    if client.live_enabled and candidate_msgs:
        convo_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in transcript)
        outcome_ctx = (
            f"Initial Alignment: {initial_offer_lpa}% | Final Alignment: {final_offer_lpa}%"
            if workplace
            else f"Current CTC: {current_salary_lpa} LPA | Expected: {expected_salary_lpa} LPA | Initial Offer: {initial_offer_lpa} LPA | Final Offer: {final_offer_lpa} LPA"
        )
        prompt = f"""
Evaluate this candidate's negotiation practice session.
Scenario: {scenario_type} | Company: {company} | Role: {role} | Level: {experience_level} | Counterpart: {persona}
{outcome_ctx}

Transcript:
{convo_text}

Score all 6 dimensions on 1.0–10.0:
- persuasion, reasoning, professionalism, listening, flexibility, negotiation_outcome (plus overall_score).
Note: Evaluate confidence strictly from written phrasing; do not guarantee real-world outcomes.
Return valid JSON:
{{
  "persuasion": 7.8,
  "reasoning": 7.6,
  "professionalism": 8.4,
  "listening": 7.5,
  "flexibility": 7.9,
  "negotiation_outcome": 7.7,
  "confidence": 7.6,
  "communication": 8.0,
  "strategy": 7.7,
  "justification": 7.6,
  "counteroffer_handling": 7.8,
  "overall_score": 7.8,
  "strengths": ["2-3 specific strengths"],
  "weaknesses": ["2-3 specific gaps"],
  "improvements": ["2-3 specific actionable coaching recommendations"],
  "improved_example_response": "One strong example response tailored to this scenario",
  "next_recommended_challenge": "Next concrete negotiation or communication challenge",
  "communication_feedback": "1-2 sentences analyzing tone, listening, persuasion, and clarity",
  "summary": "2-3 sentence overall coaching takeaway"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.3)
        if res.used_live_ai and res.data and "overall_score" in res.data:
            return _normalize_negotiation_eval(res.data, mode=res.mode_label)

    joined = " ".join(candidate_msgs).lower()
    turns = len(candidate_msgs)
    gain = max(0.0, final_offer_lpa - initial_offer_lpa)
    denom = max(10.0, 90.0 - initial_offer_lpa) if workplace else max(0.5, expected_salary_lpa - initial_offer_lpa)
    gain_ratio = min(1.2, gain / denom)

    polite = any(w in joined for w in ["thank", "appreciate", "excited", "glad", "first preference", "fair point", "share the goal"])
    acknowledged = any(w in joined for w in ["understand", "hear", "band", "constraint", "flexible", "budget", "urgency", "frustrating"])
    justified = any(w in joined for w in ["skill", "experience", "project", "impact", "market", "benchmark", "value", "delivered", "risk", "outage", "data"])
    flexible = any(w in joined for w in ["bonus", "variable", "review", "joining", "relocation", "total", "esop", "phase", "split", "checklist", "smoke", "defer"])
    hedging = any(w in joined for w in ["sorry", "whatever you think", "i guess", "maybe anything"])
    rude = any(w in joined for w in ["unfair", "insult", "ridiculous", "waste of time", "demand", "stupid", "your fault"])
    used_numbers = bool(re.search(r"\d+(\.\d+)?", joined))

    persuasion = round(min(9.5, 5.0 + (2.0 if justified else 0.0) + (1.2 if used_numbers else 0.0)), 1)
    reasoning = round(min(9.5, 5.2 + (1.8 if justified else 0.0) + (1.0 if len(joined.split()) >= 25 else 0.0) + (0.6 if used_numbers else 0.0)), 1)
    professionalism = round(max(3.0, min(9.5, 7.6 + (1.2 if polite else 0.0) - (2.8 if rude else 0.0))), 1)
    listening = round(min(9.5, 5.3 + (2.0 if acknowledged else 0.0) + (1.0 if turns >= 1 and not rude else 0.0)), 1)
    flexibility = round(min(9.5, 5.0 + (2.4 if flexible else 0.0) + (0.8 if acknowledged else 0.0)), 1)
    outcome = round(min(9.5, 5.2 + min(3.4, gain_ratio * 3.2) + (0.6 if turns >= 2 else 0.0)), 1)

    conf = round(min(9.5, 5.5 + (1.2 if used_numbers else 0.0) + (1.0 if turns >= 2 else 0.0) - (1.2 if hedging else 0.0)), 1)
    comm = round(min(9.5, (professionalism + listening + persuasion) / 3.0), 1)
    overall = round((persuasion + reasoning + professionalism + listening + flexibility + outcome) / 6.0, 1)

    strengths = []
    weaknesses = []
    improvements = []
    if polite and not rude:
        strengths.append("Maintained collaborative, respectful professionalism.")
    else:
        weaknesses.append("Tone sounded abrupt or defensive under pushback.")
        improvements.append("Open by validating the counterpart's goal before presenting your counter-proposal.")
    if acknowledged:
        strengths.append(f"Demonstrated active listening by addressing {persona}'s constraints.")
    else:
        weaknesses.append("Did not explicitly acknowledge the counterpart's constraint before countering.")
        improvements.append("Use 'I understand [constraint]; to address both goals, what if we...' before proposing numbers or trade-offs.")
    if justified:
        strengths.append("Supported your stance with concrete reasoning, impact, or benchmarks.")
    else:
        weaknesses.append("Lacked measurable evidence, ROI, or market data.")
        improvements.append(
            "As a Fresher, cite internship/project deliverables; otherwise cite quantifiable production impact."
            if experience_level == "Fresher"
            else "Anchor your case on measurable production impact, scope, or market benchmarks."
        )
    if flexible:
        strengths.append("Showed creative flexibility (phased scope, bonus, review milestones, or shared guardrails).")
    else:
        weaknesses.append("Negotiated along a single dimension without creative trade-offs.")
        improvements.append("Propose win-win levers (phased milestones, smoke tests, joining bonus, or 6-month review).")
    if hedging:
        weaknesses.append("Apologetic hedging lowered assertiveness.")
        improvements.append("Replace 'sorry / whatever you think' with calm, direct proposals.")

    unit_lbl = "% alignment" if workplace else " LPA"
    comm_fb = (
        f"Persuasion: {persuasion}/10 · Reasoning: {reasoning}/10 · Professionalism: {professionalism}/10 · "
        f"Listening: {listening}/10 · Flexibility: {flexibility}/10 · Outcome: {outcome}/10."
    )
    summary = (
        f"In {scenario_type} with {persona}, you moved from {initial_offer_lpa:.1f}{unit_lbl} to {final_offer_lpa:.1f}{unit_lbl} "
        f"(+{gain:.1f}{unit_lbl}). {improvements[0] if improvements else 'Well-balanced collaborative negotiation!'}"
    )
    example_resp = _build_demo_opening_suggestions(company, role, scenario_type, initial_offer_lpa, expected_salary_lpa)[0]
    next_challenge = (
        f"Retry {scenario_type} with Tough Compensation Lead"
        if not workplace
        else f"Try Presenting an Idea to Management (Advanced) to sharpen Persuasion ({persuasion}/10)"
    )

    return _normalize_negotiation_eval(
        {
            "persuasion": persuasion,
            "reasoning": reasoning,
            "professionalism": professionalism,
            "listening": listening,
            "flexibility": flexibility,
            "negotiation_outcome": outcome,
            "confidence": conf,
            "communication": comm,
            "strategy": flexibility,
            "justification": reasoning,
            "counteroffer_handling": outcome,
            "overall_score": overall,
            "strengths": strengths or ["Completed negotiation simulation."],
            "weaknesses": weaknesses or ["Continue refining multi-lever proposals."],
            "improvements": improvements or ["Practice framing trade-offs concisely."],
            "improved_example_response": example_resp,
            "next_recommended_challenge": next_challenge,
            "communication_feedback": comm_fb,
            "summary": summary,
        },
        mode="Demo Mode (Offline Heuristic)",
    )


def _normalize_negotiation_eval(raw: dict[str, Any], mode: str) -> dict[str, Any]:
    def clamp(v: Any, default: float = 6.8) -> float:
        try:
            return round(max(1.0, min(10.0, float(v))), 1)
        except (TypeError, ValueError):
            return default

    persuasion = clamp(raw.get("persuasion", raw.get("justification")))
    reasoning = clamp(raw.get("reasoning", raw.get("justification")))
    professionalism = clamp(raw.get("professionalism", raw.get("communication")))
    listening = clamp(raw.get("listening", raw.get("communication")))
    flexibility = clamp(raw.get("flexibility", raw.get("strategy")))
    outcome = clamp(raw.get("negotiation_outcome", raw.get("counteroffer_handling")))

    c = clamp(raw.get("confidence"), default=persuasion)
    m = clamp(raw.get("communication"), default=round((professionalism + listening + persuasion) / 3.0, 1))
    s = clamp(raw.get("strategy"), default=flexibility)
    j = clamp(raw.get("justification"), default=reasoning)
    h = clamp(raw.get("counteroffer_handling"), default=outcome)
    o = clamp(raw.get("overall_score"), default=round((persuasion + reasoning + professionalism + listening + flexibility + outcome) / 6.0, 1))

    return {
        "persuasion": persuasion,
        "reasoning": reasoning,
        "professionalism": professionalism,
        "listening": listening,
        "flexibility": flexibility,
        "negotiation_outcome": outcome,
        "confidence": c,
        "communication": m,
        "strategy": s,
        "justification": j,
        "counteroffer_handling": h,
        "overall_score": o,
        "strengths": list(raw.get("strengths") or []),
        "weaknesses": list(raw.get("weaknesses") or []),
        "improvements": list(raw.get("improvements") or []),
        "improved_example_response": str(raw.get("improved_example_response") or ""),
        "next_recommended_challenge": str(raw.get("next_recommended_challenge") or ""),
        "communication_feedback": str(
            raw.get("communication_feedback")
            or f"Persuasion {persuasion}/10 · Listening {listening}/10 · Flexibility {flexibility}/10 · Outcome {outcome}/10."
        ),
        "summary": str(raw.get("summary") or ""),
        "disclaimer": NEGOTIATION_DISCLAIMER,
        "mode": mode,
    }


def build_batna_zopa_guide(
    current_offer_lpa: float,
    target_lpa: float,
    walk_away_lpa: float,
    estimated_employer_max_lpa: float | None = None,
    batna_text: str = "",
) -> dict[str, Any]:
    """Build an educational BATNA & ZOPA worksheet (never guaranteeing real-world outcomes)."""
    walk_away = max(0.0, float(walk_away_lpa))
    offer = max(0.0, float(current_offer_lpa))
    target = max(walk_away, float(target_lpa))
    est_max = float(estimated_employer_max_lpa) if estimated_employer_max_lpa is not None else round(max(offer, target) * 1.05, 2)

    zopa_exists = est_max >= walk_away
    zopa_low = round(max(walk_away, offer), 2) if zopa_exists else None
    zopa_high = round(est_max, 2) if zopa_exists else None

    if not zopa_exists:
        recommendation = (
            "No apparent ZOPA on fixed cash alone. Focus on non-base levers (joining bonus, relocation, "
            "early 6-month review, ESOPs, remote flexibility) or prepare your BATNA."
        )
    elif offer >= target:
        recommendation = "Current offer meets or exceeds your target! Confirm variable/bonus terms and written offer details."
    else:
        recommendation = (
            f"Potential ZOPA between **{zopa_low:.2f} – {zopa_high:.2f} LPA**. Anchor calmly near **{target:.2f} LPA** "
            "backed by verified skills/impact while staying open to total-compensation levers."
        )

    return {
        "batna_summary": (batna_text or "").strip() or "Continuing your current search / staying in current role while interviewing.",
        "walk_away_lpa": round(walk_away, 2),
        "current_offer_lpa": round(offer, 2),
        "target_lpa": round(target, 2),
        "estimated_employer_max_lpa": round(est_max, 2),
        "zopa_exists": zopa_exists,
        "zopa_range": (zopa_low, zopa_high) if zopa_exists else None,
        "recommendation": recommendation,
        "disclaimer": NEGOTIATION_DISCLAIMER,
    }


def compare_compensation_packages(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute transparent Year-1 Cash and Total Annualized Value across multiple offers."""
    results: list[dict[str, Any]] = []
    for pkg in packages:
        label = str(pkg.get("label") or "Offer")
        base = max(0.0, float(pkg.get("base_lpa", 0.0)))
        variable = max(0.0, float(pkg.get("variable_lpa", 0.0)))
        joining_bonus = max(0.0, float(pkg.get("joining_bonus_lpa", 0.0)))
        relocation = max(0.0, float(pkg.get("relocation_lpa", 0.0)))
        equity_annual = max(0.0, float(pkg.get("annual_equity_lpa", 0.0)))
        benefits_note = str(pkg.get("benefits_note") or "").strip()

        year1_cash = round(base + variable + joining_bonus + relocation, 2)
        year1_total = round(year1_cash + equity_annual, 2)
        recurring_comp = round(base + variable + equity_annual, 2)

        results.append(
            {
                "Offer": label,
                "Base (LPA)": round(base, 2),
                "Variable (LPA)": round(variable, 2),
                "Joining Bonus (LPA)": round(joining_bonus, 2),
                "Relocation (LPA)": round(relocation, 2),
                "Annual Equity Est. (LPA)": round(equity_annual, 2),
                "Year-1 Cash (LPA)": year1_cash,
                "Year-1 Total (LPA)": year1_total,
                "Recurring Annual (LPA)": recurring_comp,
                "Benefits / Notes": benefits_note,
            }
        )
    return results
