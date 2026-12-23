"""Resume/CV Intelligence: PDF/DOCX extraction, PII redaction, role analysis, and resume-based questions."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from utils.ai_client import AIClient

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB limit
ALLOWED_EXTENSIONS = {".pdf", ".docx"}

TECH_SKILL_CATALOG = [
    "Python", "Java", "C++", "C", "JavaScript", "TypeScript", "Go", "SQL",
    "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "FastAPI", "Django",
    "Flask", "React", "Node.js", "Spring Boot", "Streamlit", "Pandas", "NumPy",
    "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Git", "Linux", "REST API",
    "GraphQL", "Microservices", "CI/CD", "Data Structures", "Algorithms", "OOP",
    "System Design", "Machine Learning", "PyTorch", "TensorFlow", "Unit Testing",
]

ROLE_KEYWORD_MAP = {
    "software": ["Python", "Java", "Data Structures", "Algorithms", "OOP", "Git", "SQL", "REST API", "Unit Testing"],
    "backend": ["Python", "SQL", "PostgreSQL", "FastAPI", "Django", "Redis", "REST API", "Docker", "Microservices", "System Design"],
    "python": ["Python", "FastAPI", "Django", "Flask", "SQL", "Pandas", "Git", "Unit Testing", "REST API"],
    "data": ["Python", "SQL", "Pandas", "NumPy", "Machine Learning", "PostgreSQL", "Statistics"],
    "frontend": ["JavaScript", "TypeScript", "React", "REST API", "Git", "Unit Testing"],
    "fullstack": ["Python", "JavaScript", "React", "SQL", "REST API", "Docker", "Git"],
}

SAMPLE_RESUMES: dict[str, dict[str, str]] = {
    "Fresher CS Graduate (Sample)": {
        "filename": "sample_fresher_resume.txt",
        "text": (
            "Education\n"
            "B.Tech in Computer Science and Engineering, JNTU Hyderabad (2022 - 2026) | CGPA: 8.4/10\n\n"
            "Technical Skills\n"
            "Languages: Python, SQL, Java, JavaScript | Frameworks: FastAPI, Streamlit, Flask | "
            "Databases: PostgreSQL, SQLite | Tools: Git, Docker, Linux | Core CS: Data Structures, Algorithms, OOP\n\n"
            "Projects\n"
            "1. Smart Campus Placement Tracker (Python, FastAPI, PostgreSQL)\n"
            "- Built REST APIs for 450+ student profiles and automated eligibility filtering, reducing coordinator manual effort by 60%.\n"
            "- Added SQL composite indexing that improved search query response time from 900ms to 120ms.\n"
            "2. Real-Time Log Anomaly Alerting Tool (Python, SQLite)\n"
            "- Parsed 50,000+ server log lines and flagged error spikes with unit tests covering 85% of parsing logic.\n\n"
            "Work Experience\n"
            "Software Engineering Intern, FinStack Solutions (May 2025 - Jul 2025)\n"
            "- Collaborated with a 4-member backend squad to fix 18 API validation bugs and write pytest suites.\n\n"
            "Achievements & Certifications\n"
            "- Finalist (Top 5 of 120 teams), Smart India Campus Hackathon 2025.\n"
            "- AWS Certified Cloud Practitioner (2025) | NPTEL Data Structures & Algorithms with Python (Elite)."
        ),
    },
    "2-Year Backend Engineer (Sample)": {
        "filename": "sample_backend_resume.txt",
        "text": (
            "Education\n"
            "B.E. in Information Technology, Anna University (2020 - 2024)\n\n"
            "Work Experience\n"
            "Software Engineer - Backend, PayPulse India (Jul 2024 - Present)\n"
            "- Designed idempotent webhook ingestion APIs in Python FastAPI and Redis handling 25,000+ daily transactions.\n"
            "- Reduced p95 checkout query latency by 48% via PostgreSQL query tuning and connection pooling.\n"
            "- Containerized 3 microservices with Docker and GitHub Actions CI/CD, cutting deployment rollbacks by 35%.\n\n"
            "Projects\n"
            "1. Distributed Rate Limiter Middleware (Python, Redis, Docker)\n"
            "- Implemented sliding-window token bucket limiting to protect public endpoints under burst traffic.\n\n"
            "Technical Skills\n"
            "Python, SQL, PostgreSQL, Redis, FastAPI, Django, Docker, AWS, Microservices, REST API, System Design, Git, Unit Testing\n\n"
            "Achievements & Certifications\n"
            "- Spot Award for zero-downtime database migration across 8M billing rows.\n"
            "- Certified Kubernetes Application Developer (CKAD)."
        ),
    },
}


def redact_pii(text: str) -> str:
    """Mask email addresses and phone numbers before displaying excerpts or sending to external APIs."""
    if not text:
        return ""
    masked = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL_REDACTED]", text)
    masked = re.sub(r"(?<!\d)(?:\+?\d[\d\s\-()]{7,15}\d)(?!\d)", "[PHONE_REDACTED]", masked)
    return masked


def validate_resume_file(filename: str, file_bytes: bytes) -> tuple[bool, str]:
    """Validate uploaded resume extension and byte size."""
    if not filename:
        return False, "Missing filename."
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file format '{ext or 'unknown'}'. Please upload a PDF (.pdf) or Word (.docx) file."
    if not file_bytes:
        return False, "The uploaded file is empty (0 bytes)."
    if len(file_bytes) > MAX_RESUME_BYTES:
        mb = round(len(file_bytes) / (1024 * 1024), 2)
        return False, f"File size ({mb} MB) exceeds the 5 MB maximum limit."
    return True, ""


def parse_uploaded_resume(filename: str, file_bytes: bytes) -> dict[str, Any]:
    """Extract readable text from an in-memory PDF or DOCX resume without writing files to disk."""
    ok, err = validate_resume_file(filename, file_bytes)
    if not ok:
        return {"ok": False, "error": err, "raw_text": "", "redacted_text": "", "extracted": {}}

    ext = Path(filename).suffix.lower()
    extracted_text = ""

    try:
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(file_bytes))
            if getattr(reader, "is_encrypted", False):
                return {
                    "ok": False,
                    "error": "This PDF is password-protected. Please upload an unlocked PDF or DOCX file.",
                    "raw_text": "",
                    "redacted_text": "",
                    "extracted": {},
                }
            pages_text = [(page.extract_text() or "").strip() for page in reader.pages]
            extracted_text = "\n".join(p for p in pages_text if p)
        elif ext == ".docx":
            from docx import Document

            doc = Document(io.BytesIO(file_bytes))
            parts: list[str] = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_vals = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_vals:
                        parts.append(" | ".join(row_vals))
            extracted_text = "\n".join(parts)
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Could not read this {ext.upper()} file ({type(exc).__name__}). Please verify it is not corrupted.",
            "raw_text": "",
            "redacted_text": "",
            "extracted": {},
        }

    cleaned = re.sub(r"[ \t]+", " ", extracted_text).strip()
    if len(re.findall(r"[A-Za-z]{2,}", cleaned)) < 12:
        return {
            "ok": False,
            "error": (
                "No readable text was found in this document (it may be a scanned image PDF). "
                "Please upload a text-selectable PDF or DOCX, or try a built-in Sample Resume."
            ),
            "raw_text": "",
            "redacted_text": "",
            "extracted": {},
        }

    safe_text = redact_pii(cleaned)
    sections = extract_resume_sections(safe_text)
    return {
        "ok": True,
        "error": "",
        "filename": Path(filename).name,
        "raw_text": safe_text,  # Store PII-redacted version for privacy safety
        "redacted_text": safe_text,
        "extracted": sections,
    }


def extract_resume_sections(text: str) -> dict[str, Any]:
    """Parse structured resume sections (education, skills, experience, projects, achievements, certifications)."""
    safe_text = redact_pii(text)
    lines = [line.strip() for line in safe_text.splitlines() if line.strip()]

    section_buckets: dict[str, list[str]] = {
        "education": [],
        "skills_lines": [],
        "work_experience": [],
        "projects": [],
        "achievements": [],
        "certifications": [],
    }

    header_map = {
        "education": "education",
        "academic": "education",
        "skills": "skills_lines",
        "technical skills": "skills_lines",
        "technologies": "skills_lines",
        "work experience": "work_experience",
        "experience": "work_experience",
        "employment": "work_experience",
        "internship": "work_experience",
        "projects": "projects",
        "personal projects": "projects",
        "academic projects": "projects",
        "achievements": "achievements",
        "awards": "achievements",
        "honors": "achievements",
        "certifications": "certifications",
        "certificates": "certifications",
    }

    current_bucket: str | None = None
    for line in lines:
        normalized = re.sub(r"[:\-–|]+$", "", line.lower()).strip()
        if len(normalized) <= 40:
            matched_bucket = None
            for hdr, bucket in header_map.items():
                if normalized == hdr or (hdr in normalized and len(normalized.split()) <= 4):
                    matched_bucket = bucket
                    break
            if matched_bucket:
                current_bucket = matched_bucket
                continue
        if current_bucket:
            section_buckets[current_bucket].append(line)

    # Also detect certifications/achievements across lines if combined header like "Achievements & Certifications"
    for line in lines:
        low = line.lower()
        if any(tok in low for tok in ["certified", "certification", "nptel", "coursera", "udemy", "aws ", "ckad"]):
            if line not in section_buckets["certifications"]:
                section_buckets["certifications"].append(line)
        if any(tok in low for tok in ["award", "finalist", "winner", "hackathon", "rank ", "scholarship"]) or re.search(r"\b\d+%", low):
            if line not in section_buckets["achievements"]:
                section_buckets["achievements"].append(line)
        if any(deg in low for deg in ["b.tech", "b.e.", "b.sc", "m.tech", "mca", "bachelor", "master", "university", "cgpa", "gpa"]):
            if line not in section_buckets["education"]:
                section_buckets["education"].append(line)

    found_skills = [
        kw for kw in TECH_SKILL_CATALOG
        if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", safe_text, flags=re.IGNORECASE)
    ]

    technical_knowledge = {
        "Languages": [s for s in found_skills if s in {"Python", "Java", "C++", "C", "JavaScript", "TypeScript", "Go", "SQL"}],
        "Frameworks & Libraries": [s for s in found_skills if s in {"FastAPI", "Django", "Flask", "React", "Node.js", "Spring Boot", "Streamlit", "Pandas", "NumPy", "PyTorch", "TensorFlow"}],
        "Databases & Caching": [s for s in found_skills if s in {"PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis"}],
        "Cloud, DevOps & Core CS": [s for s in found_skills if s in {"Docker", "Kubernetes", "AWS", "Azure", "GCP", "Git", "Linux", "REST API", "GraphQL", "Microservices", "CI/CD", "Data Structures", "Algorithms", "OOP", "System Design", "Unit Testing"}],
    }

    return {
        "education": section_buckets["education"][:6],
        "skills": found_skills,
        "work_experience": section_buckets["work_experience"][:10],
        "projects": section_buckets["projects"][:10],
        "achievements": section_buckets["achievements"][:8],
        "certifications": section_buckets["certifications"][:6],
        "technical_knowledge": {k: v for k, v in technical_knowledge.items() if v},
    }


def analyze_resume(
    resume_text: str,
    extracted: dict[str, Any],
    target_role: str = "Software Developer",
    experience_level: str = "Fresher",
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Evaluate resume clarity, structure, skills, projects, achievements, and role relevance."""
    client = ai_client or AIClient()
    safe_text = redact_pii(resume_text)[:4000]
    skills = extracted.get("skills") or []
    projects = extracted.get("projects") or []
    achievements = extracted.get("achievements") or []
    work_exp = extracted.get("work_experience") or []
    education = extracted.get("education") or []

    if client.live_enabled:
        prompt = f"""
Analyze this resume (PII redacted) for a {experience_level} candidate targeting "{target_role}".
Resume text:
\"\"\"{safe_text}\"\"\"

STRICT HONESTY RULES:
- NEVER invent qualifications, companies, metrics, or achievements not present in the resume.
- When rewriting example descriptions, use placeholders like [X%] or [metric] if numbers are missing.
- Score each criterion 1.0–10.0: clarity, structure, skills_presentation, project_descriptions, achievement_descriptions, role_relevance, overall_score.

Return ONLY valid JSON:
{{
  "clarity": 7.5,
  "structure": 8.0,
  "skills_presentation": 7.8,
  "project_descriptions": 7.2,
  "achievement_descriptions": 7.0,
  "role_relevance": 7.6,
  "overall_score": 7.5,
  "strengths": ["2-3 specific strengths observed in the resume"],
  "weaknesses": ["2-3 specific gaps"],
  "suggestions": ["3 practical improvement suggestions"],
  "improved_descriptions": [
    {{
      "original_focus": "Brief label for existing bullet/project",
      "suggested_rewrite": "Stronger action-verb rewrite (using [metric] placeholder if number wasn't provided)"
    }}
  ]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.35)
        if res.used_live_ai and res.data and "overall_score" in res.data:
            return _normalize_resume_analysis(res.data, mode=res.mode_label, extracted=extracted, target_role=target_role)

    # Offline Rule-Based Analysis
    lines = [ln.strip() for ln in safe_text.splitlines() if ln.strip()]
    word_count = len(re.findall(r"\b\w+\b", safe_text))
    action_verbs = ["built", "designed", "implemented", "reduced", "improved", "led", "created", "developed", "automated", "optimized", "fixed", "deployed"]
    action_hits = sum(1 for v in action_verbs if re.search(rf"\b{v}\b", safe_text.lower()))
    metric_hits = len(re.findall(r"\b\d+(?:\.\d+)?%|\b\d+\+|\b\d+\s*(?:ms|s|rows|users|apis|bugs|teams)\b", safe_text.lower()))

    role_lower = target_role.lower()
    expected_kws = ROLE_KEYWORD_MAP["software"]
    for key, kws in ROLE_KEYWORD_MAP.items():
        if key in role_lower:
            expected_kws = kws
            break
    matched_role_kws = [k for k in expected_kws if k.lower() in {s.lower() for s in skills}]

    clarity = round(min(9.5, 5.0 + (1.5 if 120 <= word_count <= 750 else 0.6) + min(2.0, action_hits * 0.4)), 1)
    sections_present = sum([bool(education), bool(skills), bool(projects), bool(work_exp or achievements)])
    structure = round(min(9.5, 4.0 + sections_present * 1.3), 1)
    skills_score = round(min(9.5, 4.5 + min(4.5, len(skills) * 0.45)), 1)
    proj_score = round(min(9.5, 4.2 + min(2.5, len(projects) * 0.7) + min(2.0, action_hits * 0.35)), 1)
    ach_score = round(min(9.5, 4.0 + min(2.5, len(achievements) * 0.8) + min(2.5, metric_hits * 0.7)), 1)
    rel_ratio = len(matched_role_kws) / max(1, len(expected_kws))
    role_rel = round(min(9.5, 4.5 + rel_ratio * 4.8), 1)
    overall = round((clarity + structure + skills_score + proj_score + ach_score + role_rel) / 6.0, 1)

    strengths = []
    weaknesses = []
    suggestions = []

    if sections_present >= 3:
        strengths.append("Well-organized core sections (Education, Skills, Projects/Experience) are clearly detectable.")
    else:
        weaknesses.append("Missing clear section headings (e.g., Projects, Technical Skills, or Education).")
        suggestions.append("Add standard headings: Education, Technical Skills, Experience, Projects, and Achievements.")

    if len(skills) >= 6:
        strengths.append(f"Strong technical keyword visibility ({len(skills)} skills identified: {', '.join(skills[:6])}).")
    else:
        weaknesses.append("Too few concrete technical skills detected for ATS and recruiter screening.")
        suggestions.append(f"Explicitly list verified tools you know relevant to {target_role} (e.g., {', '.join(expected_kws[:5])}).")

    if metric_hits >= 2:
        strengths.append("Includes quantified impact metrics (percentages, latency, or user/scale counts).")
    else:
        weaknesses.append("Project/achievement bullets lack quantified metrics (%, ms, scale, or count).")
        suggestions.append("Rewrite bullets using Action Verb + Tool + Measurable Result (add your real verified metrics).")

    if not projects and not work_exp:
        weaknesses.append("No dedicated Projects or Work Experience bullets were extracted.")
        suggestions.append("Include 2–3 concrete projects explaining the problem solved, stack used, and your contribution.")

    missing_role_kws = [k for k in expected_kws if k.lower() not in {s.lower() for s in skills}]
    if missing_role_kws:
        suggestions.append(f"If you already have experience with them, highlight relevant {target_role} skills: {', '.join(missing_role_kws[:4])}.")

    improved_descriptions = _build_demo_improved_descriptions(projects, work_exp, skills)

    return _normalize_resume_analysis(
        {
            "clarity": clarity,
            "structure": structure,
            "skills_presentation": skills_score,
            "project_descriptions": proj_score,
            "achievement_descriptions": ach_score,
            "role_relevance": role_rel,
            "overall_score": overall,
            "strengths": strengths or ["Readable resume structure."],
            "weaknesses": weaknesses or ["Continue refining quantified impact bullets."],
            "suggestions": suggestions[:4],
            "improved_descriptions": improved_descriptions,
        },
        mode="Demo Mode (Offline Rule-Based)",
        extracted=extracted,
        target_role=target_role,
    )


def _build_demo_improved_descriptions(
    projects: list[str],
    work_exp: list[str],
    skills: list[str],
) -> list[dict[str, str]]:
    """Produce non-fabricating rewrite templates grounded in detected resume lines."""
    rewrites: list[dict[str, str]] = []
    skill_hint = ", ".join(skills[:3]) if skills else "Python/SQL"
    candidates = [ln for ln in (projects + work_exp) if len(ln.split()) >= 5 and not ln.endswith(":")]
    for idx, line in enumerate(candidates[:2], start=1):
        rewrites.append(
            {
                "original_focus": line[:110] + ("..." if len(line) > 110 else ""),
                "suggested_rewrite": (
                    f"Action Template #{idx}: \"Built/Improved [feature from this item] using {skill_hint}, "
                    "resulting in [verified % latency/time reduction or scale metric].\" "
                    "(Verify and fill only real metrics from your work.)"
                ),
            }
        )
    if not rewrites:
        rewrites.append(
            {
                "original_focus": "General Project Bullet Template",
                "suggested_rewrite": (
                    f"\"Developed [Project Name] using {skill_hint} to solve [specific user problem], "
                    "improving [speed/reliability] by [verified metric].\""
                ),
            }
        )
    return rewrites


def _normalize_resume_analysis(
    raw: dict[str, Any],
    mode: str,
    extracted: dict[str, Any],
    target_role: str,
) -> dict[str, Any]:
    def clamp(v: Any, default: float = 6.5) -> float:
        try:
            return round(max(1.0, min(10.0, float(v))), 1)
        except (TypeError, ValueError):
            return default

    c = clamp(raw.get("clarity"))
    s = clamp(raw.get("structure"))
    sk = clamp(raw.get("skills_presentation"))
    p = clamp(raw.get("project_descriptions"))
    a = clamp(raw.get("achievement_descriptions"))
    r = clamp(raw.get("role_relevance"))
    o = clamp(raw.get("overall_score"), default=round((c + s + sk + p + a + r) / 6.0, 1))

    return {
        "target_role": target_role,
        "clarity": c,
        "structure": s,
        "skills_presentation": sk,
        "project_descriptions": p,
        "achievement_descriptions": a,
        "role_relevance": r,
        "overall_score": o,
        "strengths": list(raw.get("strengths") or []),
        "weaknesses": list(raw.get("weaknesses") or []),
        "suggestions": list(raw.get("suggestions") or []),
        "improved_descriptions": list(raw.get("improved_descriptions") or []),
        "extracted_skills_count": len(extracted.get("skills") or []),
        "mode": mode,
    }


def generate_resume_questions(
    extracted: dict[str, Any],
    target_role: str = "Software Developer",
    experience_level: str = "Fresher",
    num_questions: int = 5,
    difficulty: str = "Medium",
    ai_client: AIClient | None = None,
) -> list[dict[str, str]]:
    """Generate personalized technical, project, contribution, problem-solving, and behavioral questions from resume."""
    client = ai_client or AIClient()
    skills = extracted.get("skills") or ["Python", "SQL"]
    projects = extracted.get("projects") or []
    work_exp = extracted.get("work_experience") or []
    achievements = extracted.get("achievements") or []

    if client.live_enabled:
        prompt = f"""
Generate {num_questions} personalized interview questions strictly grounded in this candidate's extracted resume details.
Target Role: {target_role} | Experience: {experience_level} | Difficulty: {difficulty}
Extracted Skills: {skills[:12]}
Projects: {projects[:6]}
Work Experience: {work_exp[:6]}
Achievements: {achievements[:4]}

Include a mix of:
- Project deep-dive & personal contribution ("What did YOU design/own?")
- Technical knowledge grounded in their listed skills
- Problem-solving / trade-offs
- Behavioral / achievement follow-up
Never invent skills or projects not listed above.

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "topic": "Short topic",
      "category": "Technical" | "Behavioral" | "Situational",
      "question": "Tailored interview question referencing their resume",
      "ideal_points": "2-3 concise points expected"
    }}
  ]
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.6)
        if res.used_live_ai and res.data and res.data.get("questions"):
            out = []
            for q in res.data["questions"][:num_questions]:
                out.append(
                    {
                        "topic": str(q.get("topic", "Resume Deep-Dive")),
                        "category": str(q.get("category", "Technical")),
                        "question": str(q.get("question", "")).strip(),
                        "ideal_points": str(q.get("ideal_points", "")).strip(),
                        "difficulty": difficulty,
                        "source": "Live Gemini AI (Resume-Personalized)",
                        "is_followup": "false",
                    }
                )
            if out:
                return out

    # Offline Rule-Based Resume Question Generation
    questions: list[dict[str, str]] = []
    primary_skill = skills[0] if skills else "Python"
    secondary_skill = skills[1] if len(skills) > 1 else "SQL"

    # 1. Project & Personal Contribution question
    proj_ref = next((p for p in projects if len(p.split()) >= 3), f"your flagship {primary_skill} project")
    questions.append(
        {
            "topic": "Resume Project Contribution",
            "category": "Technical",
            "question": f'Looking at your resume entry "{proj_ref[:90]}", what was YOUR exact technical contribution, and what bottleneck or bug did you personally resolve?',
            "ideal_points": f"Clear personal ownership ('I implemented' vs 'we'), {primary_skill} design choice, measurable outcome.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based Resume)",
            "is_followup": "false",
        }
    )

    # 2. Technical depth on extracted skill #1 & #2
    questions.append(
        {
            "topic": f"Resume Skill: {primary_skill}",
            "category": "Technical",
            "question": f"Your resume highlights {primary_skill} and {secondary_skill}. Explain one real trade-off or performance pitfall you encountered while using {primary_skill} for {target_role} tasks.",
            "ideal_points": f"Practical {primary_skill} internals/pitfalls, debugging method, trade-offs weighed.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based Resume)",
            "is_followup": "false",
        }
    )

    # 3. Work experience or Achievement question
    exp_ref = next((w for w in (work_exp + achievements) if len(w.split()) >= 4), "your recent internship or team achievement")
    questions.append(
        {
            "topic": "Resume Experience & Impact",
            "category": "Behavioral",
            "question": f'Regarding "{exp_ref[:90]}" on your resume, describe a disagreement, tight deadline, or mistake you navigated and what changed afterward.',
            "ideal_points": "STAR format, constructive collaboration, verified lesson/outcome.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based Resume)",
            "is_followup": "false",
        }
    )

    # 4. Problem-solving & Scale scenario tied to resume stack
    questions.append(
        {
            "topic": f"Problem Solving ({secondary_skill})",
            "category": "Situational",
            "question": f"If usage on your {primary_skill}/{secondary_skill} project grew 10x tomorrow and response times spiked, what exact diagnostic and optimization steps would you take first?",
            "ideal_points": "Metrics/logs first, indexing/caching/query optimization, rollback or testing safeguard.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based Resume)",
            "is_followup": "false",
        }
    )

    # 5. Role alignment & Certifications/Growth question
    cert_ref = extracted.get("certifications") or []
    if cert_ref:
        q5 = f'You listed "{cert_ref[0][:80]}" on your resume. How did that learning directly improve the quality or architecture of your {target_role} projects?'
    else:
        q5 = f"Based on your current resume background ({', '.join(skills[:4])}), which missing skill for a {target_role} role are you actively building next and how?"
    questions.append(
        {
            "topic": "Role Readiness & Growth",
            "category": "HR",
            "question": q5,
            "ideal_points": "Concrete application of knowledge, honest self-awareness, structured upskilling plan.",
            "difficulty": difficulty,
            "source": "Demo Mode (Offline Rule-Based Resume)",
            "is_followup": "false",
        }
    )

    return questions[:num_questions]
