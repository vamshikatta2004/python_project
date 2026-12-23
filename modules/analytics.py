"""Pandas-powered analytics, weekly reports, skill trajectories, and improvement challenges."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from config import DB_PATH
from database.db import fetch_challenges, upsert_challenge


def build_analytics_summary(
    sessions: list[dict[str, Any]],
    qa_rows: list[dict[str, Any]],
    negotiations: list[dict[str, Any]],
    exclude_sample: bool = False,
) -> dict[str, Any]:
    """Compute dashboard KPIs, weekly/monthly trends, skill development over time, and weekly report."""
    if exclude_sample:
        sessions = [s for s in sessions if not s.get("is_sample")]
        qa_rows = [q for q in qa_rows if not q.get("is_sample")]
        negotiations = [n for n in negotiations if not n.get("is_sample")]

    if not sessions:
        return {
            "total_interviews": 0,
            "real_session_count": 0,
            "average_score": 0.0,
            "technical_avg": 0.0,
            "hr_avg": 0.0,
            "behavioral_avg": 0.0,
            "negotiation_avg": 0.0,
            "communication_avg": 0.0,
            "sessions_df": pd.DataFrame(),
            "topic_df": pd.DataFrame(),
            "weekly_df": pd.DataFrame(),
            "monthly_df": pd.DataFrame(),
            "skill_trend_df": pd.DataFrame(),
            "strongest_topics": [],
            "weakest_topics": [],
            "skill_profile": {},
            "progress_comparison": {
                "week_delta": None,
                "month_delta": None,
                "recent_vs_earlier": None,
            },
            "weekly_report": _empty_weekly_report(),
            "monthly_report": _empty_monthly_report(),
            "recommendations": [
                "Complete your first Mock Interview or Quick Interview to unlock personalized topic recommendations."
            ],
        }

    sessions_df = pd.DataFrame(sessions)
    sessions_df["created_dt"] = pd.to_datetime(sessions_df["created_at"], errors="coerce")
    sessions_df["overall_score"] = pd.to_numeric(sessions_df["overall_score"], errors="coerce").fillna(0.0)
    sessions_df = sessions_df.sort_values("created_dt", ascending=True).reset_index(drop=True)

    total_interviews = int(len(sessions_df))
    real_session_count = int((sessions_df["is_sample"] == 0).sum()) if "is_sample" in sessions_df.columns else total_interviews
    average_score = round(float(sessions_df["overall_score"].mean()), 2)

    def cat_mean(cat_name: str) -> float:
        subset = sessions_df[sessions_df["category"].str.lower() == cat_name.lower()]
        if subset.empty:
            return 0.0
        return round(float(subset["overall_score"].mean()), 2)

    technical_avg = cat_mean("Technical")
    hr_avg = cat_mean("HR")
    behavioral_avg = cat_mean("Behavioral")

    if negotiations:
        neg_df = pd.DataFrame(negotiations)
        neg_df["created_dt"] = pd.to_datetime(neg_df["created_at"], errors="coerce")
        negotiation_avg = round(float(pd.to_numeric(neg_df["overall_score"], errors="coerce").mean()), 2)
    else:
        neg_df = pd.DataFrame()
        negotiation_avg = cat_mean("Negotiation")

    # Topic breakdown & communication average from Q&A table
    if qa_rows:
        qa_df = pd.DataFrame(qa_rows)
        qa_df["created_dt"] = pd.to_datetime(qa_df["created_at"], errors="coerce")
        qa_df["score"] = pd.to_numeric(qa_df["score"], errors="coerce").fillna(0.0)
        qa_df["communication_score"] = pd.to_numeric(qa_df["communication_score"], errors="coerce").fillna(0.0)
        qa_df["confidence_score"] = pd.to_numeric(qa_df["confidence_score"], errors="coerce").fillna(0.0)
        communication_avg = round(float(qa_df["communication_score"].mean()), 2)

        topic_df = (
            qa_df.groupby("topic", as_index=False)
            .agg(
                avg_score=("score", "mean"),
                attempts=("score", "count"),
                tech_avg=("technical_score", "mean"),
                comm_avg=("communication_score", "mean"),
            )
            .sort_values("avg_score", ascending=False)
            .reset_index(drop=True)
        )
        topic_df["avg_score"] = topic_df["avg_score"].round(2)
        strongest_topics = topic_df.head(3).to_dict("records")
        weakest_topics = topic_df.sort_values("avg_score", ascending=True).head(3).to_dict("records")
        skill_profile = _build_six_skill_profile(qa_df)
    else:
        qa_df = pd.DataFrame()
        communication_avg = 0.0
        topic_df = pd.DataFrame(columns=["topic", "avg_score", "attempts", "tech_avg", "comm_avg"])
        strongest_topics = []
        weakest_topics = []
        skill_profile = {}

    # Weekly and monthly progress
    valid_dt = sessions_df.dropna(subset=["created_dt"]).copy()
    if not valid_dt.empty:
        valid_dt["week"] = valid_dt["created_dt"].dt.to_period("W").apply(lambda p: str(p.start_time.date()))
        valid_dt["month"] = valid_dt["created_dt"].dt.strftime("%Y-%m")

        weekly_df = (
            valid_dt.groupby("week", as_index=False)
            .agg(avg_score=("overall_score", "mean"), sessions=("id", "count"))
            .sort_values("week")
            .reset_index(drop=True)
        )
        weekly_df["avg_score"] = weekly_df["avg_score"].round(2)

        monthly_df = (
            valid_dt.groupby("month", as_index=False)
            .agg(avg_score=("overall_score", "mean"), sessions=("id", "count"))
            .sort_values("month")
            .reset_index(drop=True)
        )
        monthly_df["avg_score"] = monthly_df["avg_score"].round(2)
    else:
        weekly_df = pd.DataFrame(columns=["week", "avg_score", "sessions"])
        monthly_df = pd.DataFrame(columns=["month", "avg_score", "sessions"])

    skill_trend_df = _build_skill_trajectory(qa_df, neg_df)
    progress_comparison = _build_progress_comparison(sessions_df, weekly_df, monthly_df)
    recommendations = _build_recommendations(
        technical_avg=technical_avg,
        hr_avg=hr_avg,
        behavioral_avg=behavioral_avg,
        negotiation_avg=negotiation_avg,
        weakest_topics=weakest_topics,
    )
    weekly_report = _build_weekly_report(
        weekly_df=weekly_df,
        average_score=average_score,
        communication_avg=communication_avg,
        negotiation_avg=negotiation_avg,
        strongest_topics=strongest_topics,
        weakest_topics=weakest_topics,
        recommendations=recommendations,
    )
    monthly_report = _build_monthly_report(
        sessions_df=sessions_df,
        qa_df=qa_df,
        neg_df=neg_df,
        monthly_df=monthly_df,
        recommendations=recommendations,
    )

    return {
        "total_interviews": total_interviews,
        "real_session_count": real_session_count,
        "average_score": average_score,
        "technical_avg": technical_avg,
        "hr_avg": hr_avg,
        "behavioral_avg": behavioral_avg,
        "negotiation_avg": negotiation_avg,
        "communication_avg": communication_avg,
        "sessions_df": sessions_df,
        "topic_df": topic_df,
        "weekly_df": weekly_df,
        "monthly_df": monthly_df,
        "skill_trend_df": skill_trend_df,
        "strongest_topics": strongest_topics,
        "weakest_topics": weakest_topics,
        "skill_profile": skill_profile,
        "progress_comparison": progress_comparison,
        "weekly_report": weekly_report,
        "monthly_report": monthly_report,
        "recommendations": recommendations,
    }


def _build_six_skill_profile(qa_df: pd.DataFrame) -> dict[str, float]:
    """Compute averages across the 6 communication skills from saved Q&A evaluations."""
    if qa_df.empty:
        return {}

    def col_mean(primary: str, fallback: str, default: float = 0.0) -> float:
        if primary in qa_df.columns:
            series = pd.to_numeric(qa_df[primary], errors="coerce").fillna(0.0)
            positive = series[series > 0]
            if not positive.empty:
                return round(float(positive.mean()), 2)
        if fallback in qa_df.columns:
            fb = pd.to_numeric(qa_df[fallback], errors="coerce").fillna(0.0)
            positive_fb = fb[fb > 0]
            if not positive_fb.empty:
                return round(float(positive_fb.mean()), 2)
        return default

    return {
        "Communication Clarity": col_mean("clarity_score", "communication_score"),
        "Confidence (Text)": col_mean("confidence_score", "communication_score"),
        "Active Listening": col_mean("active_listening_score", "relevance_score"),
        "Persuasion": col_mean("persuasion_score", "communication_score"),
        "Professionalism": col_mean("professionalism_score", "communication_score"),
        "Problem Solving": col_mean("problem_solving_score", "technical_score"),
    }


def _build_progress_comparison(
    sessions_df: pd.DataFrame,
    weekly_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
) -> dict[str, Any]:
    """Compare latest period against prior period using actual saved scores only."""
    week_delta = (
        round(float(weekly_df.iloc[-1]["avg_score"]) - float(weekly_df.iloc[-2]["avg_score"]), 2)
        if len(weekly_df) >= 2
        else None
    )
    month_delta = (
        round(float(monthly_df.iloc[-1]["avg_score"]) - float(monthly_df.iloc[-2]["avg_score"]), 2)
        if len(monthly_df) >= 2
        else None
    )
    recent_vs_earlier = None
    if len(sessions_df) >= 4:
        recent_avg = float(sessions_df.tail(3)["overall_score"].mean())
        earlier_avg = float(sessions_df.iloc[:-3]["overall_score"].mean())
        recent_vs_earlier = round(recent_avg - earlier_avg, 2)

    return {
        "week_delta": week_delta,
        "month_delta": month_delta,
        "recent_vs_earlier": recent_vs_earlier,
    }


def _build_skill_trajectory(qa_df: pd.DataFrame, neg_df: pd.DataFrame) -> pd.DataFrame:
    """Build chronological trajectories for Communication, Confidence (Text), and Negotiation."""
    records: list[dict[str, Any]] = []
    if not qa_df.empty:
        valid_qa = qa_df.dropna(subset=["created_dt"]).sort_values("created_dt")
        for _, row in valid_qa.iterrows():
            records.append(
                {
                    "date": row["created_dt"],
                    "metric": "Interview Communication",
                    "score": round(float(row["communication_score"]), 2),
                }
            )
            records.append(
                {
                    "date": row["created_dt"],
                    "metric": "Written Confidence",
                    "score": round(float(row["confidence_score"]), 2),
                }
            )
    if not neg_df.empty:
        valid_neg = neg_df.dropna(subset=["created_dt"]).sort_values("created_dt")
        for _, row in valid_neg.iterrows():
            records.append(
                {
                    "date": row["created_dt"],
                    "metric": "Negotiation Score",
                    "score": round(float(row["overall_score"]), 2),
                }
            )
            records.append(
                {
                    "date": row["created_dt"],
                    "metric": "Negotiation Communication",
                    "score": round(float(row["communication_score"]), 2),
                }
            )

    if not records:
        return pd.DataFrame(columns=["date", "metric", "score"])
    return pd.DataFrame(records).sort_values("date").reset_index(drop=True)


def _empty_weekly_report() -> dict[str, Any]:
    return {
        "latest_week": "N/A",
        "latest_avg": 0.0,
        "delta": 0.0,
        "sessions_this_week": 0,
        "markdown": "Complete your first practice session to generate a weekly performance report.",
    }


def _empty_monthly_report() -> dict[str, Any]:
    return {
        "latest_month": "N/A",
        "latest_avg": 0.0,
        "month_delta": None,
        "sessions_this_month": 0,
        "interview_avg": 0.0,
        "negotiation_avg": 0.0,
        "monthly_skills": {},
        "recurring_weaknesses": [],
        "next_month_recommendations": [
            "Complete practice sessions across interviews and negotiations to unlock monthly analytics."
        ],
        "markdown": "No saved monthly sessions yet.",
    }


def _build_monthly_report(
    sessions_df: pd.DataFrame,
    qa_df: pd.DataFrame,
    neg_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    recommendations: list[str],
) -> dict[str, Any]:
    """Build detailed monthly skill development, interview vs negotiation progress, and next-month plan."""
    if monthly_df.empty or sessions_df.empty:
        return _empty_monthly_report()

    latest = monthly_df.iloc[-1]
    latest_month = str(latest["month"])
    latest_avg = round(float(latest["avg_score"]), 2)
    sessions_cnt = int(latest["sessions"])
    month_delta = (
        round(latest_avg - float(monthly_df.iloc[-2]["avg_score"]), 2)
        if len(monthly_df) >= 2
        else None
    )

    valid_s = sessions_df.dropna(subset=["created_dt"]).copy()
    valid_s["month"] = valid_s["created_dt"].dt.strftime("%Y-%m")
    cur_s = valid_s[valid_s["month"] == latest_month]

    int_sub = cur_s[cur_s["category"].str.lower() != "negotiation"]
    neg_sub = cur_s[cur_s["category"].str.lower() == "negotiation"]
    int_avg = round(float(int_sub["overall_score"].mean()), 2) if not int_sub.empty else 0.0
    neg_avg = round(float(neg_sub["overall_score"].mean()), 2) if not neg_sub.empty else 0.0

    monthly_skills: dict[str, float] = {}
    recurring_weaknesses: list[str] = []
    if not qa_df.empty:
        valid_qa = qa_df.dropna(subset=["created_dt"]).copy()
        valid_qa["month"] = valid_qa["created_dt"].dt.strftime("%Y-%m")
        cur_qa = valid_qa[valid_qa["month"] == latest_month]
        if not cur_qa.empty:
            monthly_skills = _build_six_skill_profile(cur_qa)
            for raw_w in cur_qa["weaknesses"].astype(str):
                low = raw_w.lower()
                if "hedg" in low and "Hedging phrases lowering confidence" not in recurring_weaknesses:
                    recurring_weaknesses.append("Hedging phrases lowering confidence")
                if ("metric" in low or "persuasion" in low) and "Missing quantified impact metrics" not in recurring_weaknesses:
                    recurring_weaknesses.append("Missing quantified impact metrics")
                if "brief" in low and "Brief responses lacking concrete examples" not in recurring_weaknesses:
                    recurring_weaknesses.append("Brief responses lacking concrete examples")
                if "listening" in low and "Missed prompt constraints (Active Listening)" not in recurring_weaknesses:
                    recurring_weaknesses.append("Missed prompt constraints (Active Listening)")

    delta_txt = f"{month_delta:+.2f} vs prior month" if month_delta is not None else "First tracked month (no prior comparison)"
    md = (
        f"### Monthly Performance Report ({latest_month})\n"
        f"- **Sessions Completed:** {sessions_cnt}\n"
        f"- **Monthly Average Score:** {latest_avg}/10 ({delta_txt})\n"
        f"- **Interview Progress Avg:** {int_avg}/10 | **Negotiation Progress Avg:** {neg_avg}/10\n"
        f"- **Recurring Weaknesses:** {', '.join(recurring_weaknesses) if recurring_weaknesses else 'None flagged this month'}\n"
        f"- **Next Month Focus:** {recommendations[0] if recommendations else 'Continue balanced interview and negotiation practice.'}\n"
    )
    return {
        "latest_month": latest_month,
        "latest_avg": latest_avg,
        "month_delta": month_delta,
        "sessions_this_month": sessions_cnt,
        "interview_avg": int_avg,
        "negotiation_avg": neg_avg,
        "monthly_skills": monthly_skills,
        "recurring_weaknesses": recurring_weaknesses[:4],
        "next_month_recommendations": recommendations[:3],
        "markdown": md,
    }


def _build_weekly_report(
    weekly_df: pd.DataFrame,
    average_score: float,
    communication_avg: float,
    negotiation_avg: float,
    strongest_topics: list[dict[str, Any]],
    weakest_topics: list[dict[str, Any]],
    recommendations: list[str],
) -> dict[str, Any]:
    """Generate a structured weekly progress report and exportable Markdown summary."""
    if weekly_df.empty:
        return _empty_weekly_report()

    latest = weekly_df.iloc[-1]
    latest_week = str(latest["week"])
    latest_avg = round(float(latest["avg_score"]), 2)
    sessions_cnt = int(latest["sessions"])
    delta = round(latest_avg - float(weekly_df.iloc[-2]["avg_score"]), 2) if len(weekly_df) >= 2 else 0.0

    top_str = strongest_topics[0]["topic"] if strongest_topics else "General Fundamentals"
    weak_str = weakest_topics[0]["topic"] if weakest_topics else "Negotiation Strategy"
    delta_txt = f"+{delta}" if delta > 0 else f"{delta}"

    md = (
        f"### Weekly Performance Report (Week of {latest_week})\n"
        f"- **Sessions Completed:** {sessions_cnt}\n"
        f"- **Weekly Average Score:** {latest_avg}/10 ({delta_txt} vs prior week)\n"
        f"- **Overall Communication Avg:** {communication_avg}/10 | **Negotiation Avg:** {negotiation_avg}/10\n"
        f"- **Strongest Topic:** {top_str}\n"
        f"- **Priority Weak Area:** {weak_str}\n"
        f"- **Next Week Action:** {recommendations[0] if recommendations else 'Keep practicing consistently.'}\n"
    )
    return {
        "latest_week": latest_week,
        "latest_avg": latest_avg,
        "delta": delta,
        "sessions_this_week": sessions_cnt,
        "overall_avg": average_score,
        "markdown": md,
    }


def sync_improvement_challenges(
    analytics: dict[str, Any],
    user_id: int = 1,
    db_path: Path | str = DB_PATH,
) -> list[dict[str, Any]]:
    """Create or update user-scoped improvement challenges in SQLite from weak areas."""
    weakest = analytics.get("weakest_topics") or []
    tech_avg = float(analytics.get("technical_avg") or 0.0)
    comm_avg = float(analytics.get("communication_avg") or 0.0)
    neg_avg = float(analytics.get("negotiation_avg") or 0.0)
    real_cnt = int(analytics.get("real_session_count") or 0)

    if weakest:
        weak_topic = weakest[0]["topic"]
        weak_score = float(weakest[0]["avg_score"])
        target = 7.5 if weak_score < 7.5 else 8.5
        status = "completed" if weak_score >= target and real_cnt > 0 else "active"
        upsert_challenge(
            challenge_key=f"topic_{weak_topic.lower().replace(' ', '_')[:30]}",
            title=f"Master {weak_topic}",
            description=f"Raise your {weak_topic} evaluation average from {weak_score}/10 to at least {target}/10 using structured examples.",
            category="Topic Mastery",
            target_score=target,
            status=status,
            progress_note=f"Current avg: {weak_score}/10",
            user_id=user_id,
            db_path=db_path,
        )

    comm_status = "completed" if comm_avg >= 8.0 and real_cnt > 0 else "active"
    upsert_challenge(
        challenge_key="comm_zero_hedging",
        title="Weekly Communication: Confident & Clear Delivery (8.0+)",
        description="Complete an interview answer with zero hedging phrases ('maybe', 'I guess') and a quantified metric.",
        category="Weekly Communication",
        target_score=8.0,
        status=comm_status,
        progress_note=f"Current communication avg: {comm_avg}/10",
        user_id=user_id,
        db_path=db_path,
    )

    skill_profile = analytics.get("skill_profile") or {}
    if skill_profile:
        weakest_skill = min(skill_profile, key=skill_profile.get)
        weak_skill_val = float(skill_profile[weakest_skill])
        skill_target = 8.0
        skill_status = "completed" if weak_skill_val >= skill_target and real_cnt > 0 else "active"
        upsert_challenge(
            challenge_key=f"weekly_skill_{weakest_skill.lower().replace(' ', '_').replace('(', '').replace(')', '')[:24]}",
            title=f"Weekly Skill Focus: {weakest_skill}",
            description=f"Improve your {weakest_skill} score from {weak_skill_val}/10 to {skill_target}/10 in mock or negotiation practice.",
            category="Weekly Communication",
            target_score=skill_target,
            status=skill_status,
            progress_note=f"Current avg: {weak_skill_val}/10",
            user_id=user_id,
            db_path=db_path,
        )

    neg_status = "completed" if neg_avg >= 8.0 and real_cnt > 0 else "active"
    upsert_challenge(
        challenge_key="neg_tough_lead",
        title="Win-Win Counteroffer vs Tough Lead",
        description="Complete a Salary Negotiation with Tough Compensation Lead scoring 8.0+/10 without losing rapport.",
        category="Negotiation",
        target_score=8.0,
        status=neg_status,
        progress_note=f"Current negotiation avg: {neg_avg}/10",
        user_id=user_id,
        db_path=db_path,
    )

    if tech_avg > 0:
        tech_status = "completed" if tech_avg >= 8.0 and real_cnt > 0 else "active"
        upsert_challenge(
            challenge_key="tech_tradeoffs",
            title="Technical Depth & Complexity (8.0+)",
            description="Reach an 8.0+/10 Technical average by including time/space complexity and trade-offs.",
            category="Technical",
            target_score=8.0,
            status=tech_status,
            progress_note=f"Current technical avg: {tech_avg}/10",
            user_id=user_id,
            db_path=db_path,
        )

    return fetch_challenges(user_id=user_id, db_path=db_path)


def _build_recommendations(
    technical_avg: float,
    hr_avg: float,
    behavioral_avg: float,
    negotiation_avg: float,
    weakest_topics: list[dict[str, Any]],
) -> list[str]:
    """Generate targeted practice recommendations from weak categories and topics."""
    recs: list[str] = []
    for item in weakest_topics:
        if float(item["avg_score"]) < 7.8:
            recs.append(
                f"Prioritize **{item['topic']}** (current avg: {item['avg_score']}/10) — practice 2–3 structured answers with measurable examples."
            )

    if 0 < technical_avg < 7.5:
        recs.append("Run a **Technical** mock interview with the *Technical interviewer* persona focusing on complexity and edge cases.")
    if 0 < hr_avg < 7.5:
        recs.append("Practice concise 60-second pitches in **HR** mode to sharpen career motivation and clarity.")
    if 0 < behavioral_avg < 7.5:
        recs.append("Use the STAR framework (Situation, Task, Action, Result) in **Behavioral** interviews to raise structure scores.")
    if 0 < negotiation_avg < 7.5:
        recs.append("Practice counteroffer anchoring in the **Salary Negotiation Simulator** with the *Tough Compensation Lead* persona.")

    if not recs:
        recs.append("Great momentum! Challenge yourself with the **Stress interviewer** persona or a 25-minute **Quick Interview**.")
    return recs[:4]


def compute_practice_streak(
    sessions: list[dict[str, Any]],
    daily_challenges: list[dict[str, Any]] | None = None,
    exclude_sample: bool = True,
) -> dict[str, Any]:
    """Compute consecutive active practice days strictly from saved SQLite timestamps."""
    from datetime import datetime, timedelta

    dates: set[str] = set()
    for row in sessions:
        if exclude_sample and row.get("is_sample"):
            continue
        ts = str(row.get("created_at") or "")[:10]
        if len(ts) == 10:
            dates.add(ts)
    for row in (daily_challenges or []):
        ts = str(row.get("challenge_date") or row.get("created_at") or "")[:10]
        if len(ts) == 10:
            dates.add(ts)

    if not dates:
        return {"current_streak_days": 0, "total_active_days": 0, "practiced_today": False}

    today = datetime.now().date()
    practiced_today = today.strftime("%Y-%m-%d") in dates
    cursor = today if practiced_today else (today - timedelta(days=1))
    streak = 0
    while cursor.strftime("%Y-%m-%d") in dates:
        streak += 1
        cursor -= timedelta(days=1)

    return {
        "current_streak_days": streak,
        "total_active_days": len(dates),
        "practiced_today": practiced_today,
    }


def compute_readiness_indicator(analytics: dict[str, Any]) -> dict[str, Any]:
    """Compute an honest interview readiness badge from saved average score and session count."""
    count = int(analytics.get("total_interviews") or 0)
    avg = float(analytics.get("average_score") or 0.0)
    if count == 0 or avg <= 0.0:
        return {"label": "Not Yet Measured", "score": 0.0, "note": "Complete at least 1 practice session to calculate readiness."}
    if count < 3:
        return {"label": "Early Baseline", "score": avg, "note": f"Based on {count} session(s). Complete 3+ for a reliable trend."}
    if avg >= 8.0:
        return {"label": "Interview Ready", "score": avg, "note": f"Strong average ({avg}/10) across {count} sessions."}
    if avg >= 6.5:
        return {"label": "Building Confidence", "score": avg, "note": f"Solid progress ({avg}/10) across {count} sessions — target 8.0+."}
    return {"label": "Foundational Practice", "score": avg, "note": f"Focus on core structure & clarity ({avg}/10 across {count} sessions)."}
