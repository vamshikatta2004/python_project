"""Professional PDF Weekly Performance Report generator built with fpdf2 (in-memory, zero temp files)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _pdf_safe(text: Any) -> str:
    """Normalize Unicode punctuation/emojis so built-in PDF fonts never raise encoding errors."""
    raw = str(text or "")
    replacements = {
        "—": "-",
        "–": "-",
        "→": "->",
        "•": "*",
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "·": "|",
        "**": "",
    }
    for src, dst in replacements.items():
        raw = raw.replace(src, dst)
    return raw.encode("latin-1", errors="ignore").decode("latin-1")


class _CoachPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(15, 23, 42)
        self.rect(0, 0, 210, 22, "F")
        self.set_xy(12, 6)
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(255, 255, 255)
        self.cell(0, 8, "AI Negotiation Coach - Weekly Performance Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(15, 23, 42)
        self.ln(8)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} | Based on saved SQLite records | Page {self.page_no()}",
            align="C",
        )


def _write_line(pdf: FPDF, text: str, height: float = 5.5) -> None:
    """Safely render a wrapped line starting from left margin."""
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, height, _pdf_safe(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def generate_weekly_report_pdf(
    profile: dict[str, Any],
    analytics: dict[str, Any],
    challenges: list[dict[str, Any]],
    qa_rows: list[dict[str, Any]],
    include_sample: bool = True,
) -> bytes:
    """Render a professional Weekly Performance Report PDF in memory and return PDF bytes."""
    pdf = _CoachPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    report = analytics.get("weekly_report") or {}
    comp = analytics.get("progress_comparison") or {}
    skill_prof = analytics.get("skill_profile") or {}
    total_sessions = int(analytics.get("total_interviews") or 0)

    # Candidate Metadata
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(
        0,
        7,
        _pdf_safe(f"Candidate: {profile.get('name', 'Candidate')} | Target Role: {profile.get('target_role', 'Software Developer')}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(71, 85, 105)
    scope_note = "All Saved Sessions (Includes Sample Demo Data)" if include_sample else "User Practice Sessions Only"
    pdf.cell(
        0,
        6,
        _pdf_safe(
            f"Experience: {profile.get('experience_level', 'Fresher')} | "
            f"Report Week: {report.get('latest_week', 'N/A')} | Data Scope: {scope_note}"
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(3)

    if total_sessions == 0:
        _section_heading(pdf, "1. Insufficient Session History")
        pdf.set_font("Helvetica", "", 10)
        _write_line(
            pdf,
            "No saved practice sessions were found for the current filter. "
            "Complete at least one AI Mock Interview, Quick Interview, Initial Assessment, or Negotiation Simulation "
            "to populate weekly scores, skill breakdowns, and comparison metrics.",
            height=6,
        )
        return bytes(pdf.output())

    # 1. Weekly Performance Summary
    _section_heading(pdf, "1. Weekly Performance Summary")
    week_delta = comp.get("week_delta")
    delta_str = f"{week_delta:+.2f} vs prior week" if week_delta is not None else "Insufficient prior-week history for comparison"
    summary_rows = [
        ("Latest Week Period", str(report.get("latest_week", "N/A"))),
        ("Sessions in Latest Week", str(report.get("sessions_this_week", 0))),
        ("Latest Week Average Score", f"{report.get('latest_avg', 0.0)} / 10"),
        ("Previous-Week Comparison", delta_str),
        ("Overall Cumulative Average", f"{analytics.get('average_score', 0.0)} / 10 ({total_sessions} total sessions)"),
        ("Technical Avg | Negotiation Avg", f"{analytics.get('technical_avg', 0.0)}/10 | {analytics.get('negotiation_avg', 0.0)}/10"),
    ]
    for label, val in summary_rows:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(65, 6, _pdf_safe(label + ":"), border=0)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(0, 6, _pdf_safe(val), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # 2. Individual Communication Skill Scores + Vector Bar Chart
    _section_heading(pdf, "2. Communication Skill Scores")
    if skill_prof:
        _draw_horizontal_bar_chart(pdf, skill_prof)
    else:
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.cell(0, 6, "No Q&A evaluations saved yet to compute individual communication skills.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # 3. Weekly Progress Trend Chart
    weekly_df = analytics.get("weekly_df")
    if weekly_df is not None and not weekly_df.empty:
        _section_heading(pdf, "3. Weekly Score Progression")
        week_items = {str(r["week"]): float(r["avg_score"]) for _, r in weekly_df.tail(6).iterrows()}
        _draw_horizontal_bar_chart(pdf, week_items, bar_color=(13, 148, 136))
        pdf.ln(3)

    # 4. Strengths, Weaknesses & Improvements
    _section_heading(pdf, "4. Strengths, Weaknesses & Improvements")
    strongest = analytics.get("strongest_topics") or []
    weakest = analytics.get("weakest_topics") or []
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 6, "Top Strongest Topics:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    if strongest:
        for item in strongest:
            _write_line(pdf, f"  * {item['topic']} - {item['avg_score']}/10 ({item['attempts']} Qs)")
    else:
        _write_line(pdf, "  * Complete Q&A rounds to rank strongest topics.")

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 6, "Priority Weaknesses:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    if weakest:
        for item in weakest:
            _write_line(pdf, f"  * {item['topic']} - {item['avg_score']}/10 ({item['attempts']} Qs)")
    else:
        _write_line(pdf, "  * No weak topics flagged yet.")

    if qa_rows:
        import json

        obs_improvements: list[str] = []
        for row in qa_rows[:6]:
            try:
                recs = json.loads(row.get("recommendations") or "[]")
                obs_improvements.extend(recs)
            except Exception:
                pass
        unique_imp = list(dict.fromkeys(obs_improvements))[:3]
        if unique_imp:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(0, 6, "Observed Actionable Improvements:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", "", 9.5)
            for imp in unique_imp:
                _write_line(pdf, f"  * {imp}")
    pdf.ln(2)

    # 5. Completed Challenges & Recommended Next Steps
    _section_heading(pdf, "5. Challenges & Recommended Next Steps")
    completed_ch = [c for c in challenges if c.get("status") == "completed"]
    active_ch = [c for c in challenges if c.get("status") == "active"]

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 6, f"Completed Challenges ({len(completed_ch)}):", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    if completed_ch:
        for ch in completed_ch[:5]:
            _write_line(pdf, f"  [Done] {ch['title']} ({ch.get('progress_note', '')})")
    else:
        _write_line(pdf, "  * No challenges marked completed yet.")

    if active_ch:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 6, f"Active Challenges ({len(active_ch)}):", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        for ch in active_ch[:4]:
            _write_line(pdf, f"  [Active] {ch['title']} - Target {ch.get('target_score', 8.0)}/10")

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 6, "Recommended Next Steps:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    for rec in analytics.get("recommendations", []):
        _write_line(pdf, f"  * {rec}")

    return bytes(pdf.output())


def _section_heading(pdf: FPDF, title: str) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7.5, _pdf_safe(f"  {title}"), fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1.5)


def _draw_horizontal_bar_chart(
    pdf: FPDF,
    data: dict[str, float],
    bar_color: tuple[int, int, int] = (37, 99, 235),
) -> None:
    """Draw a crisp native vector horizontal bar chart (0-10 scale)."""
    label_w = 56
    max_bar_w = 105
    row_h = 6.5

    for label, score in data.items():
        if pdf.get_y() > 265:
            pdf.add_page()
        pdf.set_x(pdf.l_margin)
        y_start = pdf.get_y()
        x_start = pdf.get_x()

        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(label_w, row_h, _pdf_safe(label[:26]), border=0)

        bar_x = x_start + label_w + 2
        bar_y = y_start + 1.2
        pdf.set_fill_color(226, 232, 240)
        pdf.rect(bar_x, bar_y, max_bar_w, 4.0, "F")

        clamped = max(0.0, min(10.0, float(score)))
        fill_w = (clamped / 10.0) * max_bar_w
        pdf.set_fill_color(*bar_color)
        if fill_w > 0:
            pdf.rect(bar_x, bar_y, fill_w, 4.0, "F")

        pdf.set_xy(bar_x + max_bar_w + 3, y_start)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(20, row_h, f"{clamped:.1f} / 10", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
