"""PDF rendering for candidate-facing AI interview practice reports."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


INK = colors.HexColor("#030303")
YELLOW = colors.HexColor("#EBA800")
RED = colors.HexColor("#E21806")
PAPER = colors.HexColor("#F4F2EC")
MUTED = colors.HexColor("#746F68")
LINE = colors.HexColor("#DED9CE")
GREEN = colors.HexColor("#2E8450")


def _safe_text(value) -> str:
    """Escape user/model text and replace unsupported glyphs for base fonts."""
    text = str(value or "")
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2026", "...")
        .replace("\u2022", "-")
    )
    text = text.encode("latin-1", "replace").decode("latin-1")
    return escape(text).replace("\n", "<br/>")


def _paragraph(text, style):
    return Paragraph(_safe_text(text), style)


def build_interview_report_pdf(
    target_role: str,
    created_at,
    report: dict,
) -> bytes:
    """Create a multi-page PDF based only on the saved evaluation payload."""
    report = report or {}
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        title="AI Mock Interview Practice Report",
        author="AI Interview Coach",
        subject="Evidence-based interview practice feedback",
    )

    base = getSampleStyleSheet()
    styles = {
        "eyebrow": ParagraphStyle(
            "Eyebrow", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7, leading=10, textColor=MUTED, tracking=1.1, spaceAfter=5,
        ),
        "title": ParagraphStyle(
            "ReportTitle", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=25, leading=29, alignment=TA_LEFT, textColor=INK,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle", parent=base["Normal"], fontName="Helvetica",
            fontSize=9, leading=14, textColor=MUTED, spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "Section", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=13, leading=17, textColor=INK, spaceBefore=15, spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "Body", parent=base["BodyText"], fontName="Helvetica",
            fontSize=8.5, leading=13, textColor=INK, spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "Small", parent=base["BodyText"], fontName="Helvetica",
            fontSize=7.5, leading=11, textColor=MUTED, spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["BodyText"], fontName="Helvetica",
            fontSize=8.5, leading=12.5, leftIndent=11, firstLineIndent=-8,
            textColor=INK, spaceAfter=5,
        ),
        "question": ParagraphStyle(
            "Question", parent=base["BodyText"], fontName="Helvetica-Bold",
            fontSize=9, leading=13, textColor=INK, spaceAfter=5,
        ),
        "answer": ParagraphStyle(
            "Answer", parent=base["BodyText"], fontName="Helvetica",
            fontSize=8, leading=12, textColor=colors.HexColor("#514C43"),
            spaceAfter=5,
        ),
        "score": ParagraphStyle(
            "Score", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=28, leading=31, textColor=YELLOW, alignment=TA_CENTER,
        ),
        "score_label": ParagraphStyle(
            "ScoreLabel", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=6.5, leading=9, textColor=colors.white,
            alignment=TA_CENTER,
        ),
        "table_head": ParagraphStyle(
            "TableHead", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7, leading=9, textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCell", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.5, leading=10, textColor=INK,
        ),
    }

    if isinstance(created_at, datetime):
        report_date = created_at.astimezone().strftime("%d %b %Y, %I:%M %p") if created_at.tzinfo else created_at.strftime("%d %b %Y, %I:%M %p")
    else:
        report_date = str(created_at or datetime.now().strftime("%d %b %Y"))

    overall = report.get("overall_score")
    has_score = isinstance(overall, (int, float))
    answers = int(report.get("questions_answered") or 0)
    skipped = int(report.get("questions_skipped") or 0)
    pending = int(report.get("questions_pending") or 0)
    total = int(report.get("questions_total") or 0)
    is_partial = report.get("evaluation_scope") != "complete"

    story = []
    story.append(_paragraph("INTERVIEWCOACH / PRACTICE REPORT", styles["eyebrow"]))
    story.append(_paragraph("Your interview, reviewed.", styles["title"]))
    story.append(_paragraph(
        f"Role: <b>{_safe_text(target_role or 'Not specified')}</b> &nbsp;&nbsp; | &nbsp;&nbsp; Generated: {_safe_text(report_date)}",
        styles["subtitle"],
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=YELLOW, spaceBefore=3, spaceAfter=13))

    score_content = (
        _paragraph(f"{int(overall)}<font size='11'>/100</font>", styles["score"])
        if has_score
        else _paragraph("NOT SCORED", ParagraphStyle("NoScore", parent=styles["score"], fontSize=16, leading=20))
    )
    score_label = "FINAL PRACTICE SCORE" if has_score else "NO ANSWERS AVAILABLE TO SCORE"
    score_box = Table(
        [[score_content], [_paragraph(score_label, styles["score_label"])]],
        colWidths=[55 * mm],
        rowHeights=[22 * mm, 10 * mm],
    )
    score_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), INK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    summary_text = report.get("summary") or "No candidate answer was available for an AI evaluation. Complete at least one answer in a future practice session to receive scored feedback."
    summary_box = Table(
        [[_paragraph("SESSION SUMMARY", styles["eyebrow"])], [_paragraph(summary_text, styles["body"])]],
        colWidths=[doc.width - 58 * mm],
    )
    summary_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PAPER),
        ("BOX", (0, 0), (-1, -1), .5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    top_row = Table([[score_box, summary_box]], colWidths=[58 * mm, doc.width - 58 * mm])
    top_row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(top_row)
    story.append(Spacer(1, 8))

    meta = Table([
        [
            _paragraph(f"<b>{answers}</b><br/>ANSWERS EVALUATED", styles["table_cell"]),
            _paragraph(f"<b>{skipped}</b><br/>QUESTIONS SKIPPED", styles["table_cell"]),
            _paragraph(f"<b>{pending}</b><br/>NOT REACHED", styles["table_cell"]),
            _paragraph(f"<b>{total}</b><br/>TOTAL QUESTIONS", styles["table_cell"]),
        ]
    ], colWidths=[doc.width / 4] * 4)
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F5EF")),
        ("BOX", (0, 0), (-1, -1), .5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), .35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(meta)
    if is_partial:
        story.append(Spacer(1, 7))
        story.append(_paragraph(
            "PARTIAL REPORT - Scores and feedback are based only on answers actually submitted. Skipped or unreached questions are not treated as incorrect answers.",
            styles["small"],
        ))

    scores = report.get("scores") or {}
    if scores:
        story.append(_paragraph("Performance breakdown", styles["section"]))
        score_rows = [[_paragraph("SKILL", styles["table_head"]), _paragraph("SCORE", styles["table_head"]), _paragraph("LEVEL", styles["table_head"])]]
        for key, value in scores.items():
            score_value = max(0, min(100, int(value)))
            level = "Strong" if score_value >= 80 else "Developing" if score_value >= 60 else "Focus area"
            score_rows.append([
                _paragraph(key.replace("_", " ").title(), styles["table_cell"]),
                _paragraph(f"{score_value}/100", styles["table_cell"]),
                _paragraph(level, styles["table_cell"]),
            ])
        score_table = Table(score_rows, colWidths=[doc.width * .55, doc.width * .2, doc.width * .25], repeatRows=1)
        score_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), INK),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
            ("GRID", (0, 0), (-1, -1), .35, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(score_table)

    strengths = report.get("strengths") or []
    improvements = report.get("improvements") or []
    if strengths or improvements:
        story.append(_paragraph("Strengths and next steps", styles["section"]))
        columns = []
        for label, items, accent in [
            ("WHAT WENT WELL", strengths, GREEN),
            ("WHAT TO IMPROVE", improvements, RED),
        ]:
            content = [_paragraph(f"<font color='{accent.hexval()}'><b>{label}</b></font>", styles["eyebrow"])]
            if items:
                content.extend(_paragraph(f"- {item}", styles["bullet"]) for item in items)
            else:
                content.append(_paragraph("No specific points were generated.", styles["small"]))
            columns.append(content)
        insights_table = Table([[columns[0], columns[1]]], colWidths=[doc.width / 2] * 2)
        insights_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#F1F6F0")),
            ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#FFF3F0")),
            ("BOX", (0, 0), (-1, -1), .5, LINE),
            ("INNERGRID", (0, 0), (-1, -1), .5, LINE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(insights_table)

    feedback_items = report.get("answer_feedback") or []
    if feedback_items:
        story.append(_paragraph("Question-by-question feedback", styles["section"]))
        for idx, item in enumerate(feedback_items, start=1):
            q_number = int(item.get("question_index", idx - 1)) + 1
            block = [
                _paragraph(f"QUESTION {q_number:02d} &nbsp;&nbsp; | &nbsp;&nbsp; SCORE: {item.get('score', 'N/A')}/100", styles["eyebrow"]),
                _paragraph(item.get("question") or "Question text unavailable", styles["question"]),
                _paragraph(f"<b>What went well:</b> {item.get('what_went_well', '')}", styles["body"]),
                _paragraph(f"<b>What to improve:</b> {item.get('what_to_improve', '')}", styles["body"]),
                _paragraph(f"<b>Suggested answer approach:</b> {item.get('suggested_answer', '')}", styles["answer"]),
                HRFlowable(width="100%", thickness=.45, color=LINE, spaceBefore=4, spaceAfter=8),
            ]
            story.append(KeepTogether(block))

    story.append(Spacer(1, 8))
    story.append(_paragraph(
        "This report is for interview practice and personal development only. It is not a hiring recommendation or a selection/rejection decision. Scores are AI-generated feedback based on the answers submitted in this session.",
        styles["small"],
    ))

    def draw_page(canvas, document):
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(INK)
        canvas.rect(0, height - 7 * mm, width, 7 * mm, stroke=0, fill=1)
        canvas.setFillColor(YELLOW)
        canvas.circle(width - 16 * mm, height - 3.5 * mm, 1.2 * mm, stroke=0, fill=1)
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(.5)
        canvas.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 9 * mm, "INTERVIEWCOACH / PRIVATE PRACTICE REPORT")
        canvas.drawRightString(width - 18 * mm, 9 * mm, f"PAGE {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return buffer.getvalue()
