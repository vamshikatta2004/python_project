"""Page 6: Performance Analytics, Weekly Reports, Monthly Graphs, and Improvement Challenges."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.db import (
    fetch_all_qa,
    fetch_interview_sessions,
    fetch_negotiation_sessions,
    get_user_profile,
    set_challenge_status,
)
from modules.analytics import build_analytics_summary, sync_improvement_challenges
from modules.report_generator import generate_weekly_report_pdf
from utils.ui_helpers import get_current_user_id

st.title("📊 Performance Analytics")
st.caption("Track interview scores, weekly reports, monthly progress, communication & negotiation trends, and improvement challenges.")

uid = get_current_user_id()
include_sample = st.checkbox("Include preloaded sample demo sessions in analytics", value=True)

sessions = fetch_interview_sessions(user_id=uid)
qa_rows = fetch_all_qa(user_id=uid)
negotiations = fetch_negotiation_sessions(user_id=uid)
analytics = build_analytics_summary(sessions, qa_rows, negotiations, exclude_sample=not include_sample)
challenges = sync_improvement_challenges(analytics, user_id=uid)

# KPI Row
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Sessions", analytics["total_interviews"])
k2.metric("Overall Average", f"{analytics['average_score']} / 10")
k3.metric("Technical Avg", f"{analytics['technical_avg']} / 10" if analytics["technical_avg"] else "—")
k4.metric("Communication Avg", f"{analytics['communication_avg']} / 10" if analytics["communication_avg"] else "—")
k5.metric("Negotiation Avg", f"{analytics['negotiation_avg']} / 10" if analytics["negotiation_avg"] else "—")

if analytics["total_interviews"] == 0:
    st.info("No sessions match the current filter. Complete a Mock Interview, Quick Interview, or Salary Negotiation (or enable sample data) to unlock analytics.")
    empty_pdf = generate_weekly_report_pdf(
        profile=get_user_profile(user_id=uid),
        analytics=analytics,
        challenges=challenges,
        qa_rows=[],
        include_sample=include_sample,
    )
    st.download_button(
        "📄 Export Weekly PDF Report (Empty State)",
        data=empty_pdf,
        file_name="weekly_performance_report_empty.pdf",
        mime="application/pdf",
    )
    st.stop()

# Progress Comparison Strip (computed strictly from actual saved sessions)
comp = analytics["progress_comparison"]
st.markdown("### Progress Comparisons")
p1, p2, p3 = st.columns(3)
p1.metric(
    "Week-over-Week Change",
    f"{comp['week_delta']:+.2f} / 10" if comp["week_delta"] is not None else "Need 2+ weeks",
)
p2.metric(
    "Month-over-Month Change",
    f"{comp['month_delta']:+.2f} / 10" if comp["month_delta"] is not None else "Need 2+ months",
)
p3.metric(
    "Last 3 Sessions vs Earlier",
    f"{comp['recent_vs_earlier']:+.2f} / 10" if comp["recent_vs_earlier"] is not None else "Need 4+ sessions",
)

st.markdown("---")
# Weekly Report & Monthly Progress side-by-side
rep_col, mon_col = st.columns([2, 3])

with rep_col:
    st.subheader("Weekly Performance Report")
    report = analytics["weekly_report"]
    with st.container(border=True):
        w1, w2 = st.columns(2)
        w1.metric("Latest Week Avg", f"{report['latest_avg']} / 10", delta=f"{report['delta']:+.2f}" if report["delta"] else "0.00")
        w2.metric("Week Sessions", report["sessions_this_week"])
        st.markdown(report["markdown"])
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                "Download Report (.md)",
                data=report["markdown"],
                file_name=f"weekly_report_{report['latest_week']}.md",
                mime="text/markdown",
                width="stretch",
            )
        with dl2:
            pdf_bytes = generate_weekly_report_pdf(
                profile=get_user_profile(user_id=uid),
                analytics=analytics,
                challenges=challenges,
                qa_rows=qa_rows if include_sample else [q for q in qa_rows if not q.get("is_sample")],
                include_sample=include_sample,
            )
            st.download_button(
                "📄 Export PDF Report",
                data=pdf_bytes,
                file_name=f"weekly_performance_report_{report['latest_week']}.pdf",
                mime="application/pdf",
                type="primary",
                width="stretch",
            )

with mon_col:
    st.subheader("Monthly & Weekly Performance Graphs")
    granularity = st.radio("Chart Granularity", ["Monthly", "Weekly"], horizontal=True)
    trend_df = analytics["monthly_df"] if granularity == "Monthly" else analytics["weekly_df"]
    x_col = "month" if granularity == "Monthly" else "week"
    if not trend_df.empty:
        fig_prog = px.bar(
            trend_df,
            x=x_col,
            y="avg_score",
            text="avg_score",
            hover_data=["sessions"],
            labels={x_col: granularity[:-2], "avg_score": "Average Score (/10)", "sessions": "Sessions"},
            color="avg_score",
            color_continuous_scale="Tealgrn",
            title=f"{granularity} Average Score Progression",
        )
        fig_prog.update_yaxes(range=[0, 10.8])
        fig_prog.update_layout(
            height=340,
            coloraxis_showscale=False,
            margin=dict(l=10, r=10, t=40, b=10),
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.45)",
        )
        st.plotly_chart(fig_prog, width="stretch")

# Monthly Performance Report Breakdown
m_rep = analytics.get("monthly_report") or {}
with st.expander(f"📅 Monthly Performance Report ({m_rep.get('latest_month', 'N/A')})", expanded=True):
    mc1, mc2, mc3, mc4 = st.columns(4)
    mc1.metric("Monthly Sessions", m_rep.get("sessions_this_month", 0))
    mc2.metric(
        "Monthly Avg",
        f"{m_rep.get('latest_avg', 0.0)} / 10",
        delta=f"{m_rep['month_delta']:+.2f}" if m_rep.get("month_delta") is not None else None,
    )
    mc3.metric("Interview Avg (Month)", f"{m_rep.get('interview_avg', 0.0)} / 10" if m_rep.get("interview_avg") else "—")
    mc4.metric("Negotiation Avg (Month)", f"{m_rep.get('negotiation_avg', 0.0)} / 10" if m_rep.get("negotiation_avg") else "—")

    m_col_l, m_col_r = st.columns(2)
    with m_col_l:
        st.markdown("**Monthly 6-Skill Development**")
        m_skills = m_rep.get("monthly_skills") or {}
        if m_skills:
            for sk_name, sk_val in m_skills.items():
                st.markdown(f"- **{sk_name}:** `{sk_val}/10`")
        else:
            st.caption("No Q&A evaluations recorded in the latest month yet.")
    with m_col_r:
        st.markdown("**Recurring Weaknesses This Month**")
        rec_w = m_rep.get("recurring_weaknesses") or []
        if rec_w:
            for w in rec_w:
                st.markdown(f"- {w}")
        else:
            st.caption("No recurring weakness patterns flagged this month.")
        st.markdown("**Recommendations for Following Month**")
        for r in m_rep.get("next_month_recommendations", []):
            st.markdown(f"- {r}")

st.markdown("---")
# Communication & Negotiation Development Over Time + Category Comparison
dev_col, cat_col = st.columns([3, 2])

with dev_col:
    st.subheader("Communication & Negotiation Development Over Time")
    skill_df = analytics["skill_trend_df"]
    if not skill_df.empty:
        fig_skill = px.line(
            skill_df,
            x="date",
            y="score",
            color="metric",
            markers=True,
            labels={"date": "Date", "score": "Score (/10)", "metric": "Skill"},
        )
        fig_skill.update_yaxes(range=[0, 10.8])
        fig_skill.update_layout(
            height=360,
            margin=dict(l=10, r=10, t=42, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None),
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.45)",
        )
        st.plotly_chart(fig_skill, width="stretch")
    else:
        st.info("Complete interviews and negotiations to track communication and negotiation curves over time.")

with cat_col:
    st.subheader("Category Comparison")
    cat_labels = ["Technical", "HR", "Behavioral", "Negotiation"]
    cat_vals = [
        analytics["technical_avg"],
        analytics["hr_avg"],
        analytics["behavioral_avg"],
        analytics["negotiation_avg"],
    ]
    fig_cat = go.Figure(
        data=[
            go.Bar(
                x=cat_labels,
                y=cat_vals,
                text=[f"{v:.1f}" if v else "0.0" for v in cat_vals],
                textposition="outside",
                marker_color=["#2563eb", "#0d9488", "#7c3aed", "#d97706"],
            )
        ]
    )
    fig_cat.update_yaxes(range=[0, 11.8], title="Average Score (/10)")
    fig_cat.update_layout(
        height=360,
        margin=dict(l=10, r=10, t=28, b=10),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.45)",
    )
    st.plotly_chart(fig_cat, width="stretch")

st.markdown("---")
# Topic breakdown + Personalized Improvement Challenges
t_col, ch_col = st.columns([3, 2])

with t_col:
    st.subheader("Topic Performance Breakdown")
    topic_df = analytics["topic_df"]
    if not topic_df.empty:
        fig_topic = px.bar(
            topic_df.sort_values("avg_score", ascending=True),
            x="avg_score",
            y="topic",
            orientation="h",
            text="avg_score",
            hover_data=["attempts"],
            labels={"avg_score": "Average Score (/10)", "topic": "Topic"},
            color="avg_score",
            color_continuous_scale="Blues",
        )
        fig_topic.update_xaxes(range=[0, 10.8])
        fig_topic.update_layout(
            height=360,
            coloraxis_showscale=False,
            margin=dict(l=10, r=10, t=15, b=10),
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.45)",
        )
        st.plotly_chart(fig_topic, width="stretch")
    else:
        st.info("Topic breakdown appears once you answer individual questions in Mock or Quick Interview Mode.")

    with st.container(border=True):
        c_s, c_w = st.columns(2)
        with c_s:
            st.markdown("**Strongest Topics**")
            for item in analytics["strongest_topics"]:
                st.markdown(f"- **{item['topic']}** (`{item['avg_score']}/10`)")
        with c_w:
            st.markdown("**Weakest Topics**")
            for item in analytics["weakest_topics"]:
                st.markdown(f"- **{item['topic']}** (`{item['avg_score']}/10`)")

    skill_prof = analytics.get("skill_profile") or {}
    if skill_prof:
        with st.container(border=True):
            st.markdown("**6-Skill Communication Profile**")
            for s_name, s_val in skill_prof.items():
                st.progress(min(1.0, float(s_val) / 10.0), text=f"{s_name}: {s_val}/10")

with ch_col:
    st.subheader("Personalized Improvement Challenges")
    for ch in challenges:
        is_done = ch["status"] == "completed"
        icon = "✅" if is_done else "🎯"
        with st.container(border=True):
            st.markdown(f"**{icon} {ch['title']}** · `{ch['category']}`")
            st.caption(ch["description"])
            st.caption(f"Progress: {ch['progress_note']} | Target: {ch['target_score']}/10 | Status: **{ch['status'].title()}**")
            btn_label = "Reopen Challenge" if is_done else "Mark Completed"
            next_status = "active" if is_done else "completed"
            if st.button(btn_label, key=f"ch_btn_{ch['id']}", width="stretch"):
                set_challenge_status(ch["id"], next_status, user_id=uid)
                st.rerun()

st.markdown("---")
st.subheader("Previous Interview & Negotiation Scores")

tab_int, tab_neg = st.tabs(["Interview Sessions", "Salary Negotiations"])

with tab_int:
    sessions_df = analytics["sessions_df"].sort_values("created_dt", ascending=False)
    categories = ["All"] + sorted(sessions_df["category"].dropna().unique().tolist())
    selected_cat = st.selectbox("Filter by Category", categories)
    filtered = sessions_df if selected_cat == "All" else sessions_df[sessions_df["category"] == selected_cat]

    if "ai_mode" not in filtered.columns:
        filtered = filtered.copy()
        filtered["ai_mode"] = "Demo Mode (Offline)"
    display_df = filtered[["created_at", "session_type", "ai_mode", "category", "company", "role", "experience_level", "overall_score", "summary"]].copy()
    display_df.columns = ["Date", "Mode", "AI Source", "Category", "Company", "Role", "Level", "Score (/10)", "Summary"]
    st.dataframe(display_df, width="stretch", hide_index=True)

with tab_neg:
    if negotiations:
        neg_list = negotiations if include_sample else [n for n in negotiations if not n.get("is_sample")]
        if neg_list:
            neg_df = pd.DataFrame(neg_list)
            if "evaluation_mode" not in neg_df.columns:
                neg_df["evaluation_mode"] = "Demo Mode (Offline)"
            cols = [
                "created_at",
                "company",
                "role",
                "persona",
                "evaluation_mode",
                "current_salary_lpa",
                "initial_offer_lpa",
                "final_offer_lpa",
                "expected_salary_lpa",
                "overall_score",
            ]
            neg_disp = neg_df[cols].copy()
            neg_disp.columns = [
                "Date",
                "Company",
                "Role",
                "Counterpart",
                "AI Source",
                "Current (LPA)",
                "Initial Offer",
                "Final Offer",
                "Target (LPA)",
                "Score (/10)",
            ]
            st.dataframe(neg_disp, width="stretch", hide_index=True)
        else:
            st.caption("No user negotiation sessions recorded yet.")
    else:
        st.caption("No negotiation simulations recorded yet.")
