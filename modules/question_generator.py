"""Interview question generator and Quick Interview Mode planner."""

from __future__ import annotations

import random
from typing import Any

from config import INTERVIEWER_PERSONALITIES, QUICK_MODE_PHASES
from utils.ai_client import AIClient

# Curated fallback question bank for Demo Mode and API fallback.
SAMPLE_QUESTION_BANK: dict[str, dict[str, list[dict[str, str]]]] = {
    "Technical": {
        "Fresher": [
            {
                "topic": "Data Structures & Algorithms",
                "question": "Explain the difference between an array/list and a hash map (dictionary). What is the average time complexity of lookup in each?",
                "ideal_points": "Contiguous memory vs hashing, O(n) search vs O(1) average lookup, collision handling.",
            },
            {
                "topic": "Python Fundamentals",
                "question": "What is the difference between a list and a tuple in Python, and why are tuples often used as dictionary keys?",
                "ideal_points": "Mutability vs immutability, hashability requirement for dict keys, memory/safety benefits.",
            },
            {
                "topic": "SQL & Databases",
                "question": "Explain the difference between INNER JOIN and LEFT JOIN, and give a practical example using Orders and Customers tables.",
                "ideal_points": "Matching rows in both vs preserving unmatched left-table rows with NULLs.",
            },
            {
                "topic": "OOP Concepts",
                "question": "What is polymorphism in Object-Oriented Programming? Give a clean real-world or Python example.",
                "ideal_points": "Same interface/method name, different behavior across subclasses or duck typing.",
            },
            {
                "topic": "Web & APIs",
                "question": "What happens when you send an HTTP GET vs POST request to a REST API, and what status codes would you expect?",
                "ideal_points": "Idempotency, payload in query vs body, 200 OK vs 201 Created / 400 / 404.",
            },
        ],
        "1–3 years": [
            {
                "topic": "REST APIs & Backend",
                "question": "How would you design an idempotent payment or order creation API so client retries do not create duplicate records?",
                "ideal_points": "Idempotency key header, unique DB constraint or Redis lock, returning original response.",
            },
            {
                "topic": "SQL & Performance",
                "question": "A SQL query on a 10-million-row table suddenly became slow. Walk me through how you would diagnose and optimize it.",
                "ideal_points": "EXPLAIN ANALYZE, missing/composite indexes, N+1 queries, pagination vs OFFSET.",
            },
            {
                "topic": "Python Concurrency",
                "question": "Explain the Python GIL and when you would choose asyncio, threading, or multiprocessing in a backend service.",
                "ideal_points": "GIL limits CPU-bound threads; asyncio/threads for I/O-bound, multiprocessing for CPU-bound.",
            },
            {
                "topic": "Caching & Reliability",
                "question": "What are the trade-offs of caching with Redis, and how do you handle cache invalidation or stale data?",
                "ideal_points": "TTL, write-through/cache-aside patterns, cache stampede prevention.",
            },
        ],
        "3–5 years": [
            {
                "topic": "System Design",
                "question": "Design a rate limiter for a public API serving 50,000 requests per minute. Which algorithm and data store would you pick?",
                "ideal_points": "Token bucket or sliding window, Redis atomic Lua/INCR, distributed consistency trade-offs.",
            },
            {
                "topic": "Microservices & Messaging",
                "question": "When would you introduce an asynchronous message queue like Kafka or RabbitMQ instead of synchronous REST calls?",
                "ideal_points": "Decoupling, spike smoothing, retries/DLQ, eventual consistency trade-offs.",
            },
            {
                "topic": "Observability & Debugging",
                "question": "How do you investigate an intermittent p99 latency spike in production without guessing?",
                "ideal_points": "Distributed tracing, correlation IDs, DB pool metrics, GC/CPU profiling, recent deploy diffs.",
            },
        ],
        "5+ years": [
            {
                "topic": "Architecture & Trade-offs",
                "question": "Describe a system architecture decision where choosing simplicity or a modular monolith beat premature microservices.",
                "ideal_points": "Operational overhead, team boundaries, transaction simplicity, clear migration path.",
            },
            {
                "topic": "Scalability & Data Modeling",
                "question": "How do you plan zero-downtime schema migrations on a high-traffic production database?",
                "ideal_points": "Expand-and-contract pattern, backwards-compatible deploys, dual writes, batched backfills.",
            },
            {
                "topic": "Engineering Leadership",
                "question": "How do you balance shipping urgent product features against paying down critical technical debt?",
                "ideal_points": "Risk quantification, error budgets, incremental refactoring, stakeholder alignment.",
            },
        ],
    },
    "HR": {
        "Fresher": [
            {
                "topic": "Self Introduction",
                "question": "Walk me through your background, key academic/internship projects, and why you are excited about this role.",
                "ideal_points": "Concise 60-90 second pitch connecting skills, project outcome, and role fit.",
            },
            {
                "topic": "Career Motivation",
                "question": "Why do you want to join our company specifically, and where do you see yourself growing in the next 2 years?",
                "ideal_points": "Research on company domain, learning mindset, realistic growth path.",
            },
            {
                "topic": "Adaptability",
                "question": "If you are assigned a tech stack you haven't used before on your first project, how will you ramp up quickly?",
                "ideal_points": "Structured learning plan, official docs, small prototype, asking targeted mentor questions.",
            },
            {
                "topic": "Strengths & Growth Areas",
                "question": "What is one genuine strength you bring to a team, and one skill you are actively working to improve?",
                "ideal_points": "Specific evidence for strength; honest growth area with concrete improvement steps.",
            },
        ],
        "1–3 years": [
            {
                "topic": "Role Transition",
                "question": "Why are you looking to switch from your current organization, and what are you prioritizing in your next role?",
                "ideal_points": "Positive forward-looking framing (scale, ownership, learning), no badmouthing.",
            },
            {
                "topic": "Compensation & Notice Period",
                "question": "What is your notice period, and how flexible are you regarding work location or hybrid collaboration?",
                "ideal_points": "Transparent timeline, buyout/early release clarity if relevant, collaborative attitude.",
            },
            {
                "topic": "Culture Fit",
                "question": "What kind of engineering culture or feedback style helps you do your best work?",
                "ideal_points": "Clear ownership, constructive code reviews, collaborative problem solving.",
            },
        ],
        "3–5 years": [
            {
                "topic": "Career Trajectory",
                "question": "How has your scope of responsibility evolved over the last 3+ years, and why is this role the right next step?",
                "ideal_points": "Progression from task execution to design ownership and mentoring.",
            },
            {
                "topic": "Stakeholder Alignment",
                "question": "How do you handle shifting product priorities from management right before a planned release?",
                "ideal_points": "Impact assessment, trade-off communication, calm reprioritization.",
            },
        ],
        "5+ years": [
            {
                "topic": "Leadership & Retention",
                "question": "What motivates you at a senior level, and how do you evaluate whether an engineering team is healthy?",
                "ideal_points": "Psychological safety, deployment velocity, clarity of vision, mentorship.",
            },
            {
                "topic": "Cross-Team Collaboration",
                "question": "Describe how you align engineering goals with product and business stakeholders during planning.",
                "ideal_points": "Translating technical constraints into business risk/ROI.",
            },
        ],
    },
    "Behavioral": {
        "Fresher": [
            {
                "topic": "Teamwork & Ownership",
                "question": "Tell me about a college or hackathon project where something went wrong before the deadline. How did you handle it?",
                "ideal_points": "STAR format: clear situation, personal action, team coordination, measurable result.",
            },
            {
                "topic": "Receiving Feedback",
                "question": "Describe a time you received critical feedback on your code or presentation. How did you respond?",
                "ideal_points": "Open mindset, concrete changes made, improved final outcome.",
            },
            {
                "topic": "Problem Solving Under Constraints",
                "question": "Tell me about the toughest bug or technical problem you solved recently and what you learned from it.",
                "ideal_points": "Systematic debugging steps, root cause, prevention.",
            },
        ],
        "1–3 years": [
            {
                "topic": "Conflict Resolution",
                "question": "Tell me about a time you disagreed with a teammate or senior engineer on a technical decision. How did you resolve it?",
                "ideal_points": "Objective data/benchmarks, respectful dialogue, shared commitment to outcome.",
            },
            {
                "topic": "Production Ownership",
                "question": "Describe a mistake or outage you contributed to in a project. How did you fix it and prevent recurrence?",
                "ideal_points": "Accountability without blame, swift mitigation, postmortem action items.",
            },
            {
                "topic": "Handling Deadlines",
                "question": "Tell me about a time you had multiple urgent tasks with competing deadlines. How did you prioritize?",
                "ideal_points": "Impact vs urgency, proactive stakeholder communication, clean delivery.",
            },
        ],
        "3–5 years": [
            {
                "topic": "Mentorship & Influence",
                "question": "Give an example of how you mentored a junior developer or improved your team's engineering practices.",
                "ideal_points": "Concrete coaching action, adoption by team, measurable quality/speed gain.",
            },
            {
                "topic": "Ambiguity Navigation",
                "question": "Tell me about a project where requirements were unclear at the start. How did you drive clarity and ship?",
                "ideal_points": "Customer/stakeholder discovery, iterative milestones, risk mitigation.",
            },
        ],
        "5+ years": [
            {
                "topic": "High-Stakes Trade-offs",
                "question": "Describe a high-stakes architectural or organizational decision you led under pressure and what you would do differently today.",
                "ideal_points": "Strategic context, trade-offs weighed, business impact, honest reflection.",
            },
            {
                "topic": "Cross-Org Conflict",
                "question": "Tell me about a time two teams had conflicting priorities. How did you broker alignment?",
                "ideal_points": "Shared metrics, empathy for constraints, documented agreement.",
            },
        ],
    },
    "Situational": {
        "Fresher": [
            {
                "topic": "Responding to Criticism",
                "question": "During a code review, a senior developer points out several bugs and unclear variable names in your PR right before demo day. How do you respond?",
                "ideal_points": "Stay calm, thank reviewer, prioritize critical bug fixes first, ask clarifying questions.",
            },
            {
                "topic": "Handling Ambiguity",
                "question": "Your team lead assigns a ticket with incomplete requirements and is unavailable for 3 hours. What steps do you take?",
                "ideal_points": "Check existing code/docs, list assumptions clearly, build minimal safe prototype, confirm once back.",
            },
            {
                "topic": "Workplace Misunderstanding",
                "question": "A teammate assumes you finished deploying a staging API, but you were waiting on database credentials. How do you resolve it constructively?",
                "ideal_points": "Own communication gap, avoid blame, state exact blocker and ETA.",
            },
        ],
        "1–3 years": [
            {
                "topic": "Production Incident Response",
                "question": "Ten minutes after your deployment, error rates jump from 0.1% to 8% on checkout. Walk through your immediate actions and stakeholder communication.",
                "ideal_points": "Rollback/mitigate first, notify stakeholders with ETA, investigate logs/metrics, write blameless postmortem.",
            },
            {
                "topic": "Presenting to Management",
                "question": "Product wants to ship an unreviewed hotfix before weekend traffic, while you see a race-condition risk. How do you persuade leadership?",
                "ideal_points": "Acknowledge business urgency, quantify user/data risk, propose 1-hour validation mitigation.",
            },
        ],
        "3–5 years": [
            {
                "topic": "Deadline Negotiation",
                "question": "Leadership moves a client launch forward by 2 weeks without reducing feature scope. How do you handle the conversation?",
                "ideal_points": "Present transparent risk trade-offs, propose phased MVP vs Phase 2 cutline, protect reliability.",
            },
        ],
        "5+ years": [
            {
                "topic": "Cross-Team Trade-offs",
                "question": "Two senior teams disagree on sharing a database vs duplicating data via events, delaying roadmap work. How do you drive resolution?",
                "ideal_points": "Align on SLAs/ownership, compare failure modes objectively, document ADR with clear owner.",
            },
        ],
    },
}


def generate_question(
    category: str,
    experience_level: str,
    personality: str,
    company: str = "General Tech Company",
    role: str = "Software Developer",
    asked_questions: list[str] | None = None,
    question_number: int = 1,
    ai_client: AIClient | None = None,
    previous_qa: list[dict[str, Any]] | None = None,
    difficulty: str = "Medium",
) -> dict[str, str]:
    """Generate one interview question tailored to category, level, personality, difficulty, and prior answers."""
    asked = set(asked_questions or [])
    client = ai_client or AIClient()
    persona_meta = INTERVIEWER_PERSONALITIES.get(personality, INTERVIEWER_PERSONALITIES["Friendly interviewer"])

    prior_context = ""
    if previous_qa:
        last_item = previous_qa[-1]
        prior_context = (
            f"\nPrevious Q: {last_item['question']['question']}\n"
            f"Candidate's last answer: {last_item['answer'][:400]}\n"
            f"Last score: {last_item['evaluation'].get('overall_score', 'N/A')}/10"
        )

    if client.live_enabled:
        prompt = f"""
You are acting as a "{personality}" ({persona_meta['tone']}; {persona_meta['style']}).
Generate interview question #{question_number} for:
- Category: {category}
- Experience level: {experience_level}
- Adaptive difficulty: {difficulty} (Easy = fundamentals & clear guidance; Medium = practical scenarios & trade-offs; Hard = edge cases, scale, and executive pushback)
- Company: {company}
- Role: {role}
- Already asked questions (do NOT repeat): {list(asked)}{prior_context}

Return valid JSON with exactly these keys:
{{
  "topic": "Short 2-4 word topic name",
  "question": "The interview question in the interviewer's natural voice (one clear question, optionally with brief context)",
  "ideal_points": "2-3 concise bullet points of what a strong answer should cover"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.7)
        if res.used_live_ai and res.data and res.data.get("question"):
            return {
                "topic": str(res.data.get("topic", category)),
                "question": str(res.data["question"]).strip(),
                "ideal_points": str(res.data.get("ideal_points", "")).strip(),
                "difficulty": difficulty,
                "source": "Live Gemini AI",
                "is_followup": "false",
            }

    # Demo Mode / Fallback selection (check substring so framed repeats across sessions are avoided)
    level_bank = SAMPLE_QUESTION_BANK.get(category, SAMPLE_QUESTION_BANK["Technical"])
    candidates = level_bank.get(experience_level) or level_bank.get("Fresher", [])
    unused = [
        item for item in candidates
        if not any(item["question"] in prev or prev in item["question"] for prev in asked)
    ]
    if not unused:
        all_cat = [
            q for items in level_bank.values() for q in items
            if not any(q["question"] in prev or prev in q["question"] for prev in asked)
        ]
        unused = all_cat if all_cat else candidates

    chosen = random.choice(unused)
    styled_question = _apply_personality_framing(chosen["question"], personality, company, role, question_number, difficulty)
    return {
        "topic": chosen["topic"],
        "question": styled_question,
        "ideal_points": chosen["ideal_points"],
        "difficulty": difficulty,
        "source": "Demo Mode (Offline)",
        "is_followup": "false",
    }


def generate_followup_question(
    category: str,
    experience_level: str,
    personality: str,
    company: str,
    role: str,
    last_question: dict[str, str],
    last_answer: str,
    last_evaluation: dict[str, Any],
    asked_questions: list[str] | None = None,
    ai_client: AIClient | None = None,
    difficulty: str = "Medium",
) -> dict[str, str]:
    """Generate a context-aware follow-up probing incomplete, unclear, off-topic, or strong answers."""
    client = ai_client or AIClient()
    persona_meta = INTERVIEWER_PERSONALITIES.get(personality, INTERVIEWER_PERSONALITIES["Friendly interviewer"])
    topic = last_question.get("topic", category)
    quality_flag = last_evaluation.get("response_quality_flag", "adequate")

    if client.live_enabled:
        prompt = f"""
You are acting as a "{personality}" ({persona_meta['tone']}; {persona_meta['style']}) interviewing for {role} at {company} ({experience_level}).
Target adaptive difficulty: {difficulty}.
The candidate just answered:
- Topic: {topic}
- Question: {last_question.get('question', '')}
- Candidate Answer: "{last_answer}"
- Response Quality Diagnosis: {quality_flag} ({last_evaluation.get('response_quality_reason', '')})
- Weaknesses detected: {last_evaluation.get('weaknesses', [])}

If Response Quality Diagnosis is "incomplete", "unclear", or "off_topic", politely but clearly probe the missing piece or redirect them back to the question.
Otherwise, ask ONE sharp follow-up scaling to {difficulty} difficulty that references what they said.
Do NOT repeat: {asked_questions or []}

Return valid JSON:
{{
  "topic": "{topic} (Follow-up)",
  "question": "Your context-aware follow-up question",
  "ideal_points": "2-3 concise points expected in a strong follow-up response"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.65)
        if res.used_live_ai and res.data and res.data.get("question"):
            return {
                "topic": str(res.data.get("topic", f"{topic} (Follow-up)")),
                "question": str(res.data["question"]).strip(),
                "ideal_points": str(res.data.get("ideal_points", "")).strip(),
                "difficulty": difficulty,
                "source": "Live Gemini AI",
                "is_followup": "true",
            }

    # Demo Mode: handle incomplete, off-topic, or unclear answers explicitly first!
    lower = last_answer.lower()
    snippet = " ".join(last_answer.strip().split()[:10])
    ref_clause = f'You mentioned "{snippet}..." — ' if snippet else ""

    if quality_flag == "incomplete":
        q_text = (
            f"{ref_clause}your answer felt cut short. Could you complete your explanation of {topic} "
            "and share one concrete example or outcome?"
        )
        ideal = f"Complete explanation of {topic} + concrete example."
    elif quality_flag == "off_topic":
        q_text = (
            f"I want to bring us back specifically to {topic}: how does your point address the exact constraint "
            f"asked for a {role} role at {company}?"
        )
        ideal = f"Direct alignment to {topic} prompt requirements."
    elif quality_flag == "unclear":
        q_text = (
            f"{ref_clause}could you clarify that more decisively without guessing, and give one concrete metric or step?"
        )
        ideal = "Direct, unambiguous reasoning with one measurable detail."
    elif "redis" in lower or "cache" in lower or "idempotency" in lower:
        q_text = (
            f"{ref_clause}what happens if the cache evicts that key early or "
            "two concurrent requests arrive at the exact same millisecond?"
        )
        ideal = "Atomic SETNX / DB unique constraint fallback, TTL sizing, race-condition handling."
    elif "sql" in lower or "join" in lower or "query" in lower or "database" in lower:
        q_text = (
            f"{ref_clause}if that table grows to 50 million rows, "
            "which columns would you index and how would you verify the query plan isn't doing a full scan?"
        )
        ideal = "Composite/filtered index on join/filter columns, EXPLAIN ANALYZE, avoiding select *."
    elif "python" in lower or "list" in lower or "tuple" in lower or "async" in lower or "oop" in lower or "class" in lower:
        q_text = (
            f"{ref_clause}what memory, mutability, or concurrency trade-off would change your approach "
            f"under high production load at {company}?"
        )
        ideal = "Memory overhead, mutability/thread safety, GIL or I/O vs CPU-bound trade-offs."
    elif category in {"HR", "Behavioral", "Situational"} or any(w in lower for w in ["team", "project", "deadline", "conflict", "manager"]):
        q_text = (
            f"{ref_clause}what was the toughest pushback or constraint you personally handled, "
            "and what measurable result proved your decision worked?"
        )
        ideal = "Specific personal ownership (I vs we), constraint navigated, quantified outcome."
    else:
        q_text = (
            f"{ref_clause}good foundation on {topic}. How would you test, monitor, or scale "
            f"that approach if load doubled at {company}?"
        )
        ideal = "Unit/integration testing, failure modes, scalability limits."

    if personality == "Strict interviewer":
        q_text = f"Be concise and specific: {q_text}"
    elif personality == "Stress interviewer":
        q_text = f"Under a tight production review deadline: {q_text}"
    elif personality == "Friendly interviewer" and quality_flag not in {"incomplete", "off_topic"}:
        q_text = f"Great point so far! {q_text}"

    return {
        "topic": f"{topic} (Follow-up)",
        "question": q_text,
        "ideal_points": ideal,
        "difficulty": difficulty,
        "source": "Demo Mode (Offline)",
        "is_followup": "true",
    }


def _apply_personality_framing(
    base_question: str,
    personality: str,
    company: str,
    role: str,
    question_number: int,
    difficulty: str = "Medium",
) -> str:
    """Adapt a base question's phrasing slightly to reflect interviewer style and difficulty."""
    diff_suffix = ""
    if difficulty == "Hard":
        diff_suffix = " Include edge cases, failure modes, and trade-offs."
    elif difficulty == "Easy":
        diff_suffix = " Walk through the core idea step by step."

    if personality == "Friendly interviewer":
        if question_number == 1:
            return f"Welcome! Glad to have you interviewing for the {role} role at {company}. Take your time — {base_question[0].lower() + base_question[1:]}{diff_suffix}"
        return f"Thanks for sharing that. Building on our conversation, {base_question[0].lower() + base_question[1:]}{diff_suffix}"
    if personality == "Strict interviewer":
        return f"Be precise and structured in your answer: {base_question}{diff_suffix}"
    if personality == "Stress interviewer":
        return f"Assume you only have 90 seconds before a production review for {company}: {base_question}{diff_suffix}"
    if personality == "Experienced senior interviewer":
        return f"Thinking like an engineer owning production systems at {company}: {base_question}{diff_suffix}"
    return f"{base_question}{diff_suffix}"


def build_quick_interview_plan(
    company: str,
    role: str,
    experience_level: str,
    interview_type: str,
    total_minutes: int = 25,
) -> list[dict[str, Any]]:
    """Scale the 5 Quick Interview phases proportionally to the user's available time."""
    total_minutes = max(10, int(total_minutes))
    base_total = sum(p["default_minutes"] for p in QUICK_MODE_PHASES)  # 25

    # Allocate proportional minutes with minimum 1 minute per phase
    raw_allocs = [max(1, round((p["default_minutes"] / base_total) * total_minutes)) for p in QUICK_MODE_PHASES]
    diff = total_minutes - sum(raw_allocs)
    # Adjust the largest phase ("technical") first so sum == total_minutes
    adjust_order = [1, 2, 3, 4, 0]
    idx = 0
    while diff != 0:
        target = adjust_order[idx % len(adjust_order)]
        if diff > 0:
            raw_allocs[target] += 1
            diff -= 1
        elif raw_allocs[target] > 1:
            raw_allocs[target] -= 1
            diff += 1
        idx += 1

    # Emphasize interview_type label in phase descriptions
    plan = []
    for phase, mins in zip(QUICK_MODE_PHASES, raw_allocs):
        plan.append(
            {
                "key": phase["key"],
                "label": phase["label"],
                "minutes": mins,
                "context": f"{company} | {role} ({experience_level}) — {interview_type} focus",
            }
        )
    return plan


def generate_quick_briefing(
    company: str,
    role: str,
    experience_level: str,
    interview_type: str,
    ai_client: AIClient | None = None,
) -> dict[str, Any]:
    """Generate a focused 2-minute pre-interview company & role briefing."""
    client = ai_client or AIClient()
    if client.live_enabled:
        prompt = f"""
You are a concise interview coach preparing a candidate who has an interview within 1 hour.
Target:
- Company: {company}
- Role: {role}
- Experience level: {experience_level}
- Interview type: {interview_type}

Note: Do NOT claim access to private company databases or invent verified insider facts. Focus on realistic role expectations and general preparation checklist.

Return valid JSON:
{{
  "role_focus": ["3 short bullets on what interviewers typically assess for this role/level"],
  "top_checklist": ["3 quick reminders to verify before joining the call"],
  "opening_pitch_tip": "A 2-sentence template for 'Tell me about yourself' tailored to this role"
}}
"""
        res = client.generate_json_with_meta(prompt, temperature=0.5)
        if res.used_live_ai and res.data and res.data.get("role_focus"):
            res.data["mode"] = res.mode_label
            return res.data

    return {
        "mode": "Demo Mode (Offline)",
        "role_focus": [
            f"Core {role} fundamentals expected at the {experience_level} level (clean problem solving, clarity, and trade-offs).",
            f"Structured communication: keep technical answers concise and behavioral answers in STAR format.",
            f"Practical readiness for {company}: connect past projects/internships directly to {interview_type} skills.",
        ],
        "top_checklist": [
            "Prepare a crisp 60-second introduction highlighting 1 flagship project and measurable impact.",
            "Keep 2 clarifying questions ready for the interviewer at the end of the round.",
            "Know your target compensation range and minimum acceptable offer before HR asks.",
        ],
        "opening_pitch_tip": (
            f"\"I am targeting the {role} position at {company}. As a {experience_level} candidate, "
            "I focus on building reliable software with Python and SQL, and recently delivered a project "
            "where I improved performance and code quality end-to-end.\""
        ),
    }
