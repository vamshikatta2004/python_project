"""Job & Career Intelligence: Resume-to-JD matching, skill gaps, roadmaps, and JD-based questions."""

from __future__ import annotations

import re
from typing import Any

from modules.resume_analyzer import ROLE_KEYWORD_MAP, TECH_SKILL_CATALOG, redact_pii
from utils.ai_client import AIClient

CAREER_HONESTY_NOTICE = (
    "Note: Skill matching compares your provided resume and job description text. "
    "AI suggestions do not invent qualifications, job openings, or guaranteed hiring outcomes."
)


def extract_jd_skills(jd_text: str) -> list[str]:
    """Extract recognized technical skills mentioned in a job description."""
    if not jd_text or not jd_text.strip():
        return []
    found = [
        kw for kw in TECH_SKILL_CATALOG
        if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", jd_text, flags=re.IGNORECASE)
    ]
    return found


def match_resume_to_jd(
    resume_text: str,
    extracted_resume: dict[str, Any],
    jd_text: str,
    target_role: str = "Software Developer",
    experience_level: str = "Fresher",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Compare resume skills against a pasted Job Description with gap analysis and roadmap."""
    client = ai_client or AIClient()
    safe_resume = redact_pii(resume_text or "")[:3000]
    safe_jd = redact_pii(jd_text or "")[:3000]

    resume_skills = list(extracted_resume.get("skills") or [])
    if not resume_skills and safe_resume:
        resume_skills = extract_jd_skills(safe_resume)

    jd_skills = extract_jd_skills(safe_jd)
    if not jd_skills:
        role_low = (target_role or "").lower()
        jd_skills = list(ROLE_KEYWORD_MAP.get("software", ["Python", "SQL", "Git", "REST API"]))
        for key, kws in ROLE_KEYWORD_MAP.items():
            if key in role_low:
                jd_skills = list(kws)
                break

    res_lower = {s.lower() for s in resume_skills}
    matched_skills = [s for s in jd_skills if s.lower() in res_lower]
    missing_skills = [s for s in jd_skills if s.lower() not in res_lower]
    match_pct = round((len(matched_skills) / max(1, len(jd_skills))) * 100, 1)

    if match_pct >= 75:
        compatibility = "Strong Match"
    elif match_pct >= 50:
        compatibility = "Moderate Match"
    else:
        compatibility = "Developing Match (Skill Gaps Present)"

    if client.live_enabled and safe_jd.strip():
        prompt = f"""
Compare this candidate's resume (PII redacted) to the pasted Job Description for "{target_role}" ({experience_level}).
Detected matched skills: {matched_skills}
Detected missing skills: {missing_skills}
Resume excerpt:
\"\"\"{safe_resume}\"\"\"
Job Description excerpt:
\"\"\"{safe_jd}\"\"\"

STRICT HONESTY RULES:
- Never invent qualifications, employers, metrics, or certifications the candidate does not have.
- Clearly frame missing skills as learning opportunities.

Return ONLY valid JSON:
{{
  "compatibility_summary": "2 concise sentences on fit and biggest opportunity",
  "resume_improvements": ["3 specific, honest resume adjustments tailored to this JD"],
  "skill_recommendations": ["3 prioritized technical or project recommendations for missing skills"],
  "learning_roadmap": [
    {{"phase": "Week 1-2", "focus": "Concise study/build action"}},
    {{"phase": "Week 3-4", "focus": "Concise project/interview action"}}
  ]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.35)
        if res.used_live_ai and res.data and res.data.get("compatibility_summary"):
            return {
                "target_role": target_role,
                "match_percent": match_pct,
                "compatibility_label": compatibility,
                "matched_skills": matched_skills,
                "missing_skills": missing_skills,
                "compatibility_summary": str(res.data["compatibility_summary"]).strip(),
                "resume_improvements": [str(x) for x in (res.data.get("resume_improvements") or [])[:4]],
                "skill_recommendations": [str(x) for x in (res.data.get("skill_recommendations") or [])[:4]],
                "learning_roadmap": list(res.data.get("learning_roadmap") or [])[:4],
                "mode": res.mode_label,
                "notice": CAREER_HONESTY_NOTICE,
            }

    # Offline rule-based match
    if missing_skills:
        skill_recs = [
            f"Build one focused mini-project or coding drill using {sk} and document what problem it solved."
            for sk in missing_skills[:3]
        ]
        improvements = [
            f"Highlight your matched skills ({', '.join(matched_skills[:5]) or 'core fundamentals'}) near the top of your resume.",
            "Mirror verified keywords from the Job Description in your project bullets without claiming unused tools.",
            f"If you have coursework or labs touching {', '.join(missing_skills[:2])}, explicitly list them under Projects or Learning.",
        ]
        roadmap = [
            {"phase": "Week 1–2", "focus": f"Cover fundamentals and hands-on practice for: {', '.join(missing_skills[:2])}."},
            {"phase": "Week 3–4", "focus": f"Integrate {', '.join(missing_skills[:2])} into a portfolio project and run JD-based mock interviews."},
        ]
    else:
        skill_recs = [
            f"Deepen production trade-offs, debugging, and testing across {', '.join(matched_skills[:4])}.",
            "Quantify real project impact (latency, test coverage, throughput) using verified numbers only.",
        ]
        improvements = [
            "Strong keyword overlap — focus on clarifying your personal contribution ('I designed/built') in each bullet.",
            "Add measurable outcomes (e.g., speed, reliability, or user scale) only where you have real evidence.",
        ]
        roadmap = [
            {"phase": "Week 1–2", "focus": f"Practice hard interview scenarios & edge cases across {', '.join(matched_skills[:3])}."},
            {"phase": "Week 3–4", "focus": "Run timed Quick Interview sprints and salary/offer negotiation simulations."},
        ]

    summary = (
        f"Rule-based overlap: **{len(matched_skills)}/{len(jd_skills)}** JD skills detected on your resume "
        f"({match_pct}% — {compatibility})."
    )
    return {
        "target_role": target_role,
        "match_percent": match_pct,
        "compatibility_label": compatibility,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "compatibility_summary": summary,
        "resume_improvements": improvements,
        "skill_recommendations": skill_recs,
        "learning_roadmap": roadmap,
        "mode": "Demo Mode (Offline Rule-Based)",
        "notice": CAREER_HONESTY_NOTICE,
    }


def generate_jd_questions(
    jd_text: str,
    target_role: str = "Software Developer",
    experience_level: str = "Fresher",
    num_questions: int = 5,
    difficulty: str = "Medium",
    ai_client: AIClient | None = None,
) -> list[dict[str, str]]:
    """Generate role-specific interview questions grounded strictly in a pasted Job Description."""
    client = ai_client or AIClient()
    safe_jd = redact_pii(jd_text or "")[:3500]
    jd_skills = extract_jd_skills(safe_jd)

    if client.live_enabled and safe_jd.strip():
        prompt = f"""
Generate {num_questions} tailored interview questions strictly based on this Job Description.
Target Role: {target_role} | Level: {experience_level} | Difficulty: {difficulty}
Detected skills: {jd_skills[:12]}
Job Description:
\"\"\"{safe_jd}\"\"\"

Do NOT invent company secrets or unlisted requirements. Mix Technical, Behavioral, and Situational prompts.

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "topic": "Short topic",
      "category": "Technical" | "Behavioral" | "Situational" | "HR",
      "question": "Clear interview question directly tied to the JD",
      "ideal_points": "2-3 concise points a strong answer covers"
    }}
  ]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.55)
        if res.used_live_ai and res.data and isinstance(res.data.get("questions"), list):
            out = []
            for q in res.data["questions"][:num_questions]:
                if not q.get("question"):
                    continue
                out.append(
                    {
                        "topic": str(q.get("topic", "JD Focus")),
                        "category": str(q.get("category", "Technical")),
                        "question": str(q["question"]).strip(),
                        "ideal_points": str(q.get("ideal_points", "")).strip(),
                        "difficulty": difficulty,
                        "source": "Live Gemini AI (JD-Personalized)",
                        "is_followup": "false",
                    }
                )
            if out:
                return out

    # Offline fallback grounded in extracted JD skills
    s1 = jd_skills[0] if jd_skills else "core programming"
    s2 = jd_skills[1] if len(jd_skills) > 1 else "SQL / databases"
    s3 = jd_skills[2] if len(jd_skills) > 2 else "system reliability"
    fallback_qs = [
        {
            "topic": f"JD Skill: {s1}",
            "category": "Technical",
            "question": f"This {target_role} JD emphasizes {s1}. Walk through a project or problem where you applied {s1} and explain one key trade-off you made.",
            "ideal_points": f"Direct {s1} usage, concrete design choice, measurable outcome.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based JD)",
            "is_followup": "false",
        },
        {
            "topic": f"JD Skill: {s2}",
            "category": "Technical",
            "question": f"How would you debug a slow or failing workflow involving {s2} in a {target_role} environment?",
            "ideal_points": "Systematic log/metric isolation, root cause verification, safeguard/test.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based JD)",
            "is_followup": "false",
        },
        {
            "topic": "JD Collaboration & Delivery",
            "category": "Behavioral",
            "question": f"Tell me about a time you collaborated across teammates to deliver a {target_role}-style milestone under a tight deadline.",
            "ideal_points": "STAR format, clear personal ownership, verified result.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based JD)",
            "is_followup": "false",
        },
        {
            "topic": f"Problem Solving ({s3})",
            "category": "Situational",
            "question": f"Suppose requirements shift mid-sprint on a feature using {s1} and {s3}. How would you reprioritize and communicate risks?",
            "ideal_points": "Impact assessment, MVP cutline vs Phase 2, calm stakeholder alignment.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based JD)",
            "is_followup": "false",
        },
        {
            "topic": "Role Readiness",
            "category": "HR",
            "question": f"Based on the {target_role} responsibilities in this JD, which area are you strongest in today and what is your plan to ramp up on the rest?",
            "ideal_points": "Honest self-assessment, concrete evidence, realistic learning plan.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based JD)",
            "is_followup": "false",
        },
    ]
    return fallback_qs[:num_questions]
