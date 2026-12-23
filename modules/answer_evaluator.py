"""AI Answer Evaluator across 6 communication skills + technical depth with Live Gemini & Demo Mode."""

from __future__ import annotations

import re
from typing import Any

from utils.ai_client import AIClient

CONFIDENCE_DISCLAIMER = (
    "Note: Confidence score reflects written phrasing indicators (assertiveness, specificity, "
    "minimal hedging) from text only — it does not measure vocal tone or body language."
)

HEDGING_PHRASES = [
    "i think maybe",
    "i guess",
    "sort of",
    "kind of",
    "not really sure",
    "i don't know",
    "probably",
    "maybe",
]

UNPROFESSIONAL_TERMS = [
    "stupid",
    "idiot",
    "hate my",
    "useless",
    "whatever",
    "shut up",
    "sucks",
    "crap",
    "lazy",
]

STAR_MARKERS = [
    "situation",
    "context",
    "task",
    "challenge",
    "action",
    "implemented",
    "built",
    "designed",
    "resolved",
    "result",
    "outcome",
    "impact",
    "reduced",
    "improved",
    "increased",
    "first",
    "second",
    "finally",
]


def analyze_communication(answer: str) -> dict[str, Any]:
    """Extract objective text-based communication signals from a candidate's response."""
    lower = (answer or "").lower()
    words = re.findall(r"\b\w+\b", lower)
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", answer or "") if s.strip()]
    sentence_count = max(1, len(sentences)) if words else 0
    avg_sentence_len = round(word_count / max(1, sentence_count), 1)
    found_hedges = [h for h in HEDGING_PHRASES if h in lower]
    unprof_hits = [u for u in UNPROFESSIONAL_TERMS if u in lower]
    star_hits = sum(1 for m in STAR_MARKERS if m in lower)
    has_quantified = bool(re.search(r"\d+%?|\bo\([^)]+\)", lower))

    if word_count < 20:
        pacing = "Too brief — add explanation and an example."
    elif word_count <= 130:
        pacing = "Well-paced length for an interview response."
    else:
        pacing = "Detailed response — watch conciseness in timed rounds."

    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_sentence_length": avg_sentence_len,
        "hedging_terms": found_hedges,
        "hedging_count": len(found_hedges),
        "unprofessional_terms": unprof_hits,
        "star_signals": star_hits,
        "has_quantified_impact": has_quantified,
        "pacing_summary": pacing,
    }


def evaluate_answer(
    question: str,
    answer: str,
    category: str = "Technical",
    experience_level: str = "Fresher",
    topic: str = "General",
    ideal_points: str = "",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Evaluate an answer across 6 communication skills + technical depth, with beginner scaffolding."""
    client = ai_client or AIClient()
    comm_analysis = analyze_communication(answer)

    if client.live_enabled:
        prompt = f"""
Evaluate the following candidate interview answer fairly for a {experience_level} candidate.
Category: {category}
Topic: {topic}
Question: {question}
Key concepts expected: {ideal_points or 'Standard depth expected for the role and level'}
Candidate Answer:
\"\"\"{answer}\"\"\"

IMPORTANT RULES:
- Score all 6 communication skills + technical_correctness on a 1.0 to 10.0 scale:
  1. communication_clarity (clear phrasing, logical flow, conciseness)
  2. confidence_indicators (strictly from written text cues: assertiveness, specificity, minimal hedging — NEVER claim vocal tone)
  3. active_listening (how directly the answer addresses every part/constraint of the question)
  4. persuasion (use of concrete evidence, metrics, and compelling justification)
  5. professionalism (respectful, constructive, interview-appropriate tone)
  6. problem_solving (structured breakdown, trade-offs, edge cases)
- Include beginner_coaching_tip if the candidate is a Fresher or scored below 6.5 on communication/clarity.
- Return ONLY valid JSON with these exact keys:
{{
  "technical_correctness": 7.5,
  "communication_clarity": 8.0,
  "confidence_indicators": 7.5,
  "active_listening": 7.8,
  "persuasion": 7.2,
  "professionalism": 8.5,
  "problem_solving": 7.6,
  "overall_score": 7.7,
  "strengths": ["2-3 specific strengths observed in the answer"],
  "weaknesses": ["2-3 specific gaps or weaknesses"],
  "response_quality_flag": "strong" | "adequate" | "incomplete" | "unclear" | "off_topic",
  "response_quality_reason": "Short note if incomplete, unclear, or off_topic (else empty string)",
  "communication_insight": "1-2 sentences evaluating clarity, tone, active listening, and persuasion",
  "beginner_coaching_tip": "Practical sentence template or step-by-step phrasing tip if beginner/weak communication, else empty string",
  "improved_sample_answer": "A crisp, high-scoring example answer tailored to this level",
  "recommendations": ["2-3 actionable recommendations targeting the weaker areas"]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.3)
        if res.used_live_ai and res.data and "overall_score" in res.data:
            if res.data.get("communication_insight"):
                comm_analysis["ai_communication_insight"] = str(res.data["communication_insight"]).strip()
            return _normalize_eval(
                res.data,
                mode=res.mode_label,
                comm_analysis=comm_analysis,
                experience_level=experience_level,
                category=category,
                topic=topic,
            )

    return _heuristic_evaluate(question, answer, category, experience_level, topic, ideal_points, comm_analysis)


def _normalize_eval(
    raw: dict[str, Any],
    mode: str,
    comm_analysis: dict[str, Any] | None = None,
    experience_level: str = "Fresher",
    category: str = "Technical",
    topic: str = "General",
) -> dict[str, Any]:
    """Clamp scores to [1, 10], map legacy aliases cleanly, and ensure beginner coaching tip when needed."""
    def clamp(val: Any, default: float = 6.5) -> float:
        try:
            num = float(val)
            return round(max(1.0, min(10.0, num)), 1)
        except (TypeError, ValueError):
            return default

    tech = clamp(raw.get("technical_correctness"))
    clarity = clamp(raw.get("communication_clarity", raw.get("clarity", raw.get("communication_skills"))))
    comm = clamp(raw.get("communication_skills"), default=clarity)
    conf = clamp(raw.get("confidence_indicators"))
    active_listen = clamp(raw.get("active_listening", raw.get("relevance")), default=clarity)
    persuasion = clamp(raw.get("persuasion"), default=round((clarity + conf) / 2, 1))
    professionalism = clamp(raw.get("professionalism"), default=8.0)
    ps = clamp(raw.get("problem_solving"), default=round((tech + active_listen) / 2, 1))
    struct = clamp(raw.get("answer_structure"), default=clarity)
    rel = clamp(raw.get("relevance"), default=active_listen)

    overall = clamp(
        raw.get("overall_score"),
        default=round((tech + clarity + conf + active_listen + persuasion + professionalism + ps) / 7.0, 1),
    )

    beginner_tip = str(raw.get("beginner_coaching_tip") or "").strip()
    if not beginner_tip and (experience_level == "Fresher" or clarity < 6.5 or conf < 6.5):
        beginner_tip = _build_beginner_scaffold(category, topic)

    return {
        "technical_correctness": tech,
        "communication_clarity": clarity,
        "communication_skills": comm,
        "clarity": clarity,
        "answer_structure": struct,
        "confidence_indicators": conf,
        "active_listening": active_listen,
        "persuasion": persuasion,
        "professionalism": professionalism,
        "problem_solving": ps,
        "relevance": rel,
        "overall_score": overall,
        "strengths": list(raw.get("strengths") or ["Clear attempt at answering the prompt."]),
        "weaknesses": list(raw.get("weaknesses") or ["Could add more concrete detail."]),
        "response_quality_flag": str(raw.get("response_quality_flag") or ("strong" if overall >= 7.8 else "adequate")),
        "response_quality_reason": str(raw.get("response_quality_reason") or "").strip(),
        "beginner_coaching_tip": beginner_tip,
        "improved_sample_answer": str(raw.get("improved_sample_answer") or ""),
        "recommendations": list(raw.get("recommendations") or ["Practice structured answers with measurable outcomes."]),
        "communication_analysis": comm_analysis or {},
        "confidence_note": CONFIDENCE_DISCLAIMER,
        "mode": mode,
    }


def _heuristic_evaluate(
    question: str,
    answer: str,
    category: str,
    experience_level: str,
    topic: str,
    ideal_points: str,
    comm_analysis: dict[str, Any],
) -> dict[str, Any]:
    """Offline heuristic evaluator across all 6 communication skills + technical depth."""
    lower = answer.lower()
    words = re.findall(r"\b\w+\b", lower)
    word_count = comm_analysis["word_count"]
    sentence_count = max(1, comm_analysis["sentence_count"])
    star_hits = comm_analysis["star_signals"]
    has_numbers = comm_analysis["has_quantified_impact"]
    hedge_hits = comm_analysis["hedging_count"]
    unprof_hits = len(comm_analysis["unprofessional_terms"])

    ref_words = set(re.findall(r"\b[a-z]{4,}\b", f"{question} {ideal_points} {topic}".lower()))
    ans_words = set(words)
    overlap = len(ref_words & ans_words)

    depth_score = min(3.2, word_count / 18.0)
    active_listen_score = min(9.5, 4.4 + overlap * 0.8 + (1.0 if word_count >= 20 else 0.0))
    clarity_score = min(
        9.5,
        4.7 + (1.6 if 10 <= comm_analysis["avg_sentence_length"] <= 26 else 0.7)
        + (1.2 if sentence_count >= 2 else 0.0)
        + min(1.2, star_hits * 0.4)
        - min(1.5, hedge_hits * 0.5),
    )
    persuasion_score = min(
        9.5,
        4.3 + (1.8 if has_numbers else 0.0)
        + (1.2 if any(w in lower for w in ["because", "result", "impact", "improved", "example", "for instance"]) else 0.0)
        + min(1.6, depth_score * 0.5),
    )
    prof_score = max(3.0, min(9.5, 8.2 + (0.6 if word_count >= 15 else 0.0) - unprof_hits * 2.5))
    tech_score = min(9.5, 4.4 + depth_score * 0.8 + (1.2 if has_numbers else 0.0) + min(2.2, overlap * 0.55))
    ps_score = min(
        9.5,
        4.5 + min(2.2, overlap * 0.55)
        + (1.3 if has_numbers else 0.0)
        + (1.0 if any(w in lower for w in ["trade-off", "edge", "because", "instead", "scale", "complexity", "benchmark"]) else 0.0),
    )
    conf_score = min(
        9.5,
        5.2 + (1.3 if word_count >= 25 else 0.0) + (1.0 if has_numbers else 0.0)
        + (0.6 if star_hits >= 2 else 0.0) - min(2.2, hedge_hits * 0.8),
    )

    if word_count < 12:
        tech_score = min(tech_score, 4.8)
        clarity_score = min(clarity_score, 5.0)
        ps_score = min(ps_score, 4.8)
        active_listen_score = min(active_listen_score, 5.2)
        persuasion_score = min(persuasion_score, 4.6)

    unique_ratio = len(set(words)) / max(1, word_count)

    # Detect incomplete, repetitive/low-substance, off-topic/irrelevant, or unclear responses
    quality_flag = "adequate"
    quality_reason = ""
    if word_count < 12 or answer.strip().endswith("..."):
        quality_flag = "incomplete"
        quality_reason = "Response is too brief or cut off without a complete explanation or example."
    elif word_count >= 8 and unique_ratio < 0.35:
        quality_flag = "unclear"
        quality_reason = "Response repeats the same words instead of explaining distinct ideas or examples."
        tech_score = min(tech_score, 4.2)
        clarity_score = min(clarity_score, 4.0)
        persuasion_score = min(persuasion_score, 4.0)
        ps_score = min(ps_score, 4.2)
    elif len(ref_words) >= 5 and overlap == 0:
        quality_flag = "off_topic"
        quality_reason = f"Response did not address key {topic} concepts asked in the prompt."
        active_listen_score = min(active_listen_score, 4.2)
    elif hedge_hits >= 2 or (word_count < 22 and overlap <= 1 and not has_numbers):
        quality_flag = "unclear"
        quality_reason = "Response lacks concrete specifics or uses uncertain phrasing."

    overall = round((tech_score + clarity_score + conf_score + active_listen_score + persuasion_score + prof_score + ps_score) / 7.0, 1)
    if quality_flag == "adequate" and overall >= 7.8:
        quality_flag = "strong"

    strengths = []
    weaknesses = []
    recommendations = []

    if word_count >= 25:
        strengths.append("Provided sufficient context instead of a one-line response.")
    else:
        weaknesses.append("Response is brief; add reasoning and a quick concrete example.")
        recommendations.append("Use a 3-sentence pattern: 1) direct answer, 2) why it works, 3) brief example.")

    if overlap >= 2:
        strengths.append(f"Demonstrated active listening by addressing core {topic} concepts from the question.")
    else:
        weaknesses.append(f"Missed key terms from the prompt related to {topic} (active listening gap).")
        recommendations.append(f"Mirror key words from the question and connect directly to {topic} fundamentals.")

    if has_numbers:
        strengths.append("Persuasive evidence: included concrete numbers, complexity, or measurable impact.")
    else:
        weaknesses.append("Low persuasion impact: no measurable outcome, metric, or complexity bound cited.")
        recommendations.append("Back up your claim with one concrete metric (e.g., latency -30%, O(1) lookup, 50k rows).")

    if hedge_hits > 0:
        weaknesses.append(f"Uncertain hedging phrases ({', '.join(comm_analysis['hedging_terms'][:2])}) lowered written confidence.")
        recommendations.append("Replace 'maybe / I guess' with direct ownership phrases ('I implemented', 'The trade-off is').")

    if unprof_hits > 0:
        weaknesses.append("Contains casual or negative wording that reduces interview professionalism.")
        recommendations.append("Keep phrasing constructive and neutral even when describing team or project challenges.")

    beginner_tip = ""
    if experience_level == "Fresher" or clarity_score < 6.5 or conf_score < 6.5:
        beginner_tip = _build_beginner_scaffold(category, topic)

    sample_answer = _build_demo_sample_answer(question, category, experience_level, topic, ideal_points)

    return _normalize_eval(
        {
            "technical_correctness": tech_score,
            "communication_clarity": clarity_score,
            "communication_skills": clarity_score,
            "clarity": clarity_score,
            "answer_structure": clarity_score,
            "confidence_indicators": conf_score,
            "active_listening": active_listen_score,
            "persuasion": persuasion_score,
            "professionalism": prof_score,
            "problem_solving": ps_score,
            "relevance": active_listen_score,
            "overall_score": overall,
            "strengths": strengths[:3],
            "weaknesses": weaknesses[:3],
            "response_quality_flag": quality_flag,
            "response_quality_reason": quality_reason,
            "beginner_coaching_tip": beginner_tip,
            "improved_sample_answer": sample_answer,
            "recommendations": recommendations[:3],
        },
        mode="Demo Mode (Offline Heuristic)",
        comm_analysis=comm_analysis,
        experience_level=experience_level,
        category=category,
        topic=topic,
    )


def _build_beginner_scaffold(category: str, topic: str) -> str:
    """Provide gentle beginner-friendly sentence templates for Freshers or weak-communication scores."""
    if category == "Technical":
        return (
            f"Beginner Template for {topic}: "
            "\"[Concept] is used to [main purpose]. Compared to [alternative], its key advantage is [benefit/complexity]. "
            "In my project, I used it to [measurable outcome].\""
        )
    if category == "Behavioral":
        return (
            "STAR Starter Template: "
            "\"During [project/internship] (Situation), I needed to [goal] (Task). I personally [concrete action] (Action), "
            "which resulted in [measurable result] (Result).\""
        )
    return (
        "Clear HR Framing Template: "
        "\"I am excited about this role because [specific alignment]. In my recent work on [project], I built [skill proof], "
        "and I aim to bring that same ownership here.\""
    )


def _build_demo_sample_answer(
    question: str,
    category: str,
    experience_level: str,
    topic: str,
    ideal_points: str,
) -> str:
    """Create a realistic sample answer for Demo Mode feedback."""
    points = ideal_points or f"core principles of {topic} with a concrete example"
    if category == "Technical":
        return (
            f"At a {experience_level} level, a strong answer starts with a direct definition of {topic}, "
            f"then covers the key points ({points}). For example: 'In my recent project, I applied this "
            "approach to cut processing time and avoid edge-case failures, while weighing memory vs speed trade-offs.'"
        )
    if category == "Behavioral":
        return (
            f"Using the STAR framework for {topic}: Situation — briefly state the project context and stakes. "
            "Task — define your exact ownership. Action — describe the concrete steps you took (such as benchmarking options "
            "or aligning stakeholders). Result — close with a measurable outcome (e.g., shipped on time with zero regressions)."
        )
    if category == "Situational":
        return (
            f"Structured Situational Approach for {topic}: Assess — verify scope and impact in the first 15 minutes; "
            "Prioritize — separate critical blockers from nice-to-haves; Communicate — align stakeholders with clear options "
            "and trade-offs; Safeguard — add tests or monitoring to prevent repeat risk."
        )
    return (
        f"A strong HR response for {topic} links your genuine motivation to the role: briefly highlight your relevant skills, "
        "give one concrete proof point from a project or internship, and explain how you plan to contribute in the first 90 days."
    )
