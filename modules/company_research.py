"""Company-Specific Interview Intelligence with strict separation of verified public info vs AI predictions."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

import requests

from utils.ai_client import AIClient

TRANSPARENCY_NOTICE = (
    "Transparency Notice: This tool does NOT access private company databases or fabricate candidate stories. "
    "Verified public links/dates are shown only when actually retrieved from live public sources; "
    "all predicted interview questions are clearly labeled as AI-generated or Demo Mode simulations."
)


def extract_skills_from_jd(jd_text: str) -> list[str]:
    """Extract common technical and soft skill keywords from a user-provided public job description."""
    if not jd_text or not jd_text.strip():
        return []
    known_keywords = [
        "Python", "Java", "JavaScript", "TypeScript", "React", "Node.js", "Django", "FastAPI",
        "Flask", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Kubernetes",
        "AWS", "Azure", "GCP", "REST", "GraphQL", "Microservices", "Git", "CI/CD",
        "Data Structures", "Algorithms", "System Design", "Machine Learning", "Pandas",
        "Linux", "Testing", "Unit Testing", "Agile", "Communication", "Problem Solving",
    ]
    lower = jd_text.lower()
    found = [kw for kw in known_keywords if re.search(rf"\b{re.escape(kw.lower())}\b", lower)]
    return found[:12]


def _classify_request_error(service_name: str, exc: Exception, timeout: int) -> str:
    """Produce a clear, honest diagnostic message without weakening TLS/SSL checks."""
    if isinstance(exc, requests.exceptions.SSLError):
        return (
            f"{service_name} TLS/SSL certificate error "
            "(a local corporate proxy, firewall, or missing root CA may be intercepting HTTPS)"
        )
    if isinstance(exc, requests.exceptions.Timeout):
        return f"{service_name} timed out after {timeout}s"
    if isinstance(exc, requests.exceptions.ConnectionError):
        return f"{service_name} network unreachable or offline"
    return f"{service_name} unavailable ({type(exc).__name__})"


def fetch_public_company_sources(company: str, role: str, timeout: int = 5) -> tuple[list[dict[str, str]], str]:
    """Attempt lightweight lookups against public endpoints (Wikipedia & HN Algolia).

    Returns (sources_list, status_message). Never invents URLs or dates on failure.
    """
    sources: list[dict[str, str]] = []
    today = datetime.now().strftime("%Y-%m-%d")
    headers = {"User-Agent": "AI-Negotiation-Coach/1.0 (Educational MVP)"}
    errors: list[str] = []

    # 1. Wikipedia REST summary for verified company background
    try:
        wiki_slug = quote_plus(company.strip().replace(" ", "_"))
        wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_slug}"
        resp = requests.get(wiki_url, headers=headers, timeout=timeout)
        if resp.status_code == 200:
            payload = resp.json()
            extract = (payload.get("extract") or "").strip()
            page_url = (payload.get("content_urls", {}).get("desktop", {}).get("page") or "").strip()
            timestamp = (payload.get("timestamp") or today)[:10]
            if extract and page_url and payload.get("type") != "disambiguation":
                sources.append(
                    {
                        "title": f"Wikipedia: {payload.get('title', company)}",
                        "url": page_url,
                        "date": f"Updated {timestamp} (Retrieved {today})",
                        "snippet": extract[:320] + ("..." if len(extract) > 320 else ""),
                        "source_type": "Verified Public Source",
                    }
                )
        elif resp.status_code != 404:
            errors.append(f"Wikipedia returned HTTP {resp.status_code}")
    except Exception as exc:
        errors.append(_classify_request_error("Wikipedia lookup", exc, timeout))

    # 2. Hacker News Algolia public search for public engineering/interview discussions
    try:
        hn_query = quote_plus(f"{company} {role} interview")
        hn_url = f"https://hn.algolia.com/api/v1/search?query={hn_query}&tags=story&hitsPerPage=3"
        resp = requests.get(hn_url, headers=headers, timeout=timeout)
        if resp.status_code == 200:
            hits = resp.json().get("hits") or []
            for hit in hits:
                title = (hit.get("title") or "").strip()
                story_url = (hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}").strip()
                created_at = (hit.get("created_at") or "")[:10]
                if title and story_url:
                    sources.append(
                        {
                            "title": title,
                            "url": story_url,
                            "date": created_at or today,
                            "snippet": f"Public community discussion thread referencing {company} / {role}.",
                            "source_type": "Verified Public Source (Community Link)",
                        }
                    )
        else:
            errors.append(f"Public discussion lookup returned HTTP {resp.status_code}")
    except Exception as exc:
        errors.append(_classify_request_error("Public discussion lookup", exc, timeout))

    if sources:
        return sources, f"Retrieved {len(sources)} live public reference(s) on {today}."
    if errors:
        return [], "Live public web research unavailable (" + "; ".join(errors) + "). Showing clearly labeled AI/Demo predictions."
    return [], "No direct public web matches found. Showing clearly labeled AI/Demo predictions."


def generate_company_intelligence(
    company: str,
    role: str,
    experience_level: str = "Fresher",
    jd_text: str = "",
    attempt_live_web: bool = True,
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Build a transparent company briefing separating verified public sources from AI predictions."""
    client = ai_client or AIClient()
    jd_skills = extract_skills_from_jd(jd_text)

    if attempt_live_web:
        verified_sources, web_status = fetch_public_company_sources(company, role)
    else:
        verified_sources = []
        web_status = "Live web research skipped by user setting. Showing AI/Demo predictions only."

    ai_questions: list[dict[str, str]] = []
    role_summary = ""
    prediction_label = f"AI-Generated Prediction (Live Gemini AI · {client.model_name})"

    if client.live_enabled:
        skills_hint = ", ".join(jd_skills) if jd_skills else "general software engineering fundamentals"
        public_context = "\n".join(f"- {s['title']}: {s['snippet']}" for s in verified_sources[:3]) or "None retrieved."
        prompt = f"""
Prepare honest interview intelligence for:
- Company: {company}
- Job Role: {role}
- Experience Level: {experience_level}
- Skills from user's pasted JD (if any): {skills_hint}
- Verified public snippets retrieved: {public_context}

STRICT HONESTY RULES:
1. Do NOT invent candidate interview experiences, dates, or fake URLs.
2. Do NOT claim insider knowledge from private company databases.
3. Frame all generated questions as predicted practice questions based on general industry patterns and the role.

Return ONLY valid JSON:
{{
  "role_overview": "2-3 sentence honest overview of likely interview focus areas for {role} at {company}",
  "questions": [
    {{
      "category": "Technical" | "Behavioral" | "HR" | "System/Role",
      "question": "Specific practice question tailored to {role}",
      "why_relevant": "Brief explanation of why this skill/topic matters for {role}"
    }}
  ]
}}
Generate 6 diverse questions.
"""
        data = client.generate_json(prompt, temperature=0.55)
        if data and data.get("questions"):
            role_summary = str(data.get("role_overview", "")).strip()
            for q in data.get("questions", [])[:6]:
                ai_questions.append(
                    {
                        "category": str(q.get("category", "Technical")),
                        "question": str(q.get("question", "")).strip(),
                        "why_relevant": str(q.get("why_relevant", "")).strip(),
                        "label": prediction_label,
                    }
                )

    if not ai_questions:
        prediction_label = "Demo Mode Simulated Prediction (Offline)"
        skill_focus = jd_skills[0] if jd_skills else "Python, SQL, and Data Structures"
        role_summary = (
            f"Offline prediction for **{role}** ({experience_level}) targeting **{company}**: "
            f"expect a mix of core fundamentals ({skill_focus}), practical debugging/project deep-dives, "
            "and behavioral ownership questions."
        )
        ai_questions = [
            {
                "category": "Technical",
                "question": f"How would you design and test a core backend/feature module required for a {role} at {company}?",
                "why_relevant": f"Assesses end-to-end engineering clarity for {role} responsibilities.",
                "label": prediction_label,
            },
            {
                "category": "Technical",
                "question": f"Explain a performance bottleneck you solved involving {skill_focus}, and how you measured the improvement.",
                "why_relevant": "Evaluates practical debugging depth and quantitative impact.",
                "label": prediction_label,
            },
            {
                "category": "Technical",
                "question": "What trade-offs do you consider when choosing between SQL indexing, caching, and application-level optimization?",
                "why_relevant": "Commonly tested across product and IT services engineering interviews.",
                "label": prediction_label,
            },
            {
                "category": "System/Role",
                "question": f"Walk through your most complex project relevant to {role}. What would you redesign if traffic grew 10x?",
                "why_relevant": "Tests architecture judgment scaled to the candidate's experience level.",
                "label": prediction_label,
            },
            {
                "category": "Behavioral",
                "question": "Describe a situation where you had to learn an unfamiliar tool or resolve a team disagreement under a deadline.",
                "why_relevant": "Measures adaptability, ownership, and STAR storytelling.",
                "label": prediction_label,
            },
            {
                "category": "HR",
                "question": f"Why are you interested in the {role} role at {company}, and what are your expectations for growth and compensation?",
                "why_relevant": "Checks role alignment, company research, and professionalism.",
                "label": prediction_label,
            },
        ]

    return {
        "company": company,
        "role": role,
        "experience_level": experience_level,
        "web_status": web_status,
        "verified_sources": verified_sources,
        "jd_skills": jd_skills,
        "role_summary": role_summary,
        "predicted_questions": ai_questions,
        "prediction_label": prediction_label,
        "transparency_notice": TRANSPARENCY_NOTICE,
    }
