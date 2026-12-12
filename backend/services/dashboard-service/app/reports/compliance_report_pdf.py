import io
from collections import defaultdict

import reportlab
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    NextPageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import Flowable
from vora_shared.pdf import (
    COLORS,
    REPORT_MARGINS,
    REPORT_PAGESIZE,
    VoraDocTemplate,
    build_stat_card,
    build_toc_story,
    draw_common_footer,
    get_cover_callback,
    get_cover_frame,
    get_shared_frame,
    get_shared_styles,
)


def _draw_status_indicator(canvas, x, y, width, height, status: str):
    """Draw a colored pill for the status."""
    canvas.saveState()
    status_lower = status.lower() if status else ""

    if "not-compliant" in status_lower or "non compliant" in status_lower:
        bg = COLORS["danger"]
        text_color = colors.white
        text = "not-compliant"
    elif "partial" in status_lower:
        bg = COLORS["warning"]
        text_color = colors.white
        text = "Partial"
    elif "compliant" in status_lower:
        bg = COLORS["success"]
        text_color = colors.white
        text = "compliant"
    else:
        bg = COLORS["gray"]
        text_color = colors.white
        text = status or "Unknown"

    canvas.setFillColor(bg)
    canvas.setStrokeColor(bg)
    canvas.roundRect(x, y, width, height, 4, stroke=1, fill=1)

    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.setFillColor(text_color)
    canvas.drawCentredString(x + width / 2.0, y + height / 2.0 - 2.5, text)
    canvas.restoreState()


def _get_status_flowable(status: str):
    class StatusFlowable(Flowable):
        def __init__(self, stat):
            Flowable.__init__(self)
            self.stat = stat
            self.width = 24 * mm
            self.height = 6 * mm

        def draw(self):
            _draw_status_indicator(self.canv, 0, 0, self.width, self.height, self.stat)

    return StatusFlowable(status)


def _build_cover_story(styles) -> list:
    return [
        Spacer(1, 30),
        Paragraph("AUDIT REPORT", styles["cover_over_title"]),
        Paragraph("Compliance", styles["cover_title1"]),
        Paragraph("Report", styles["cover_title2"]),
        HRFlowable(
            width=45 * mm,
            color=COLORS["primary"],
            thickness=3.5,
            spaceBefore=4,
            spaceAfter=20,
            hAlign="LEFT",
        ),
        Spacer(1, 10),
        Paragraph("Live Compliance Stream Analysis", styles["cover_subtitle1"]),
        Paragraph(
            "Comprehensive Compliance Audit Report for all deployment points.", styles["cover_subtitle2"]
        ),
        NextPageTemplate("normal"),
        PageBreak(),
    ]


def _group_reports_by_framework(filtered_reports: list[dict]) -> dict[str, list[dict]]:
    grouped_reports: dict[str, list[dict]] = defaultdict(list)
    for r in filtered_reports:
        fw = r.get("framework", "Unknown Framework")
        ver = r.get("version", "")
        pkg_ver = r.get("packageVersion", "")
        group_key = f"{fw} v{ver}"
        if pkg_ver:
            group_key += f" (Package v{pkg_ver})"
        grouped_reports[group_key].append(r)
    return grouped_reports


def _count_report_statuses(reports: list[dict]) -> tuple[int, int, int]:
    compliant_cnt = 0
    non_compliant_cnt = 0
    partial_cnt = 0
    for r in reports:
        st = (r.get("status") or "").lower()
        if "not-compliant" in st or "not compliant" in st:
            non_compliant_cnt += 1
        elif "partial" in st:
            partial_cnt += 1
        elif "compliant" in st:
            compliant_cnt += 1
    return compliant_cnt, partial_cnt, non_compliant_cnt


def _build_framework_stats_table(reports: list[dict], styles) -> Table:
    compliant_cnt, partial_cnt, non_compliant_cnt = _count_report_statuses(reports)
    card_width = 45.5 * mm
    stat_cards = [
        build_stat_card("Total Checks", len(reports), styles, width=card_width),
        build_stat_card("compliant", compliant_cnt, styles, width=card_width),
        build_stat_card("Partial", partial_cnt, styles, width=card_width),
        build_stat_card("not-compliant", non_compliant_cnt, styles, width=card_width),
    ]
    stat_table = Table(
        [stat_cards], colWidths=[card_width, card_width, card_width, card_width], hAlign="LEFT"
    )
    stat_table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return stat_table


def _build_framework_details_table(reports: list[dict], styles) -> Table:
    table_data: list[list] = [
        [
            Paragraph("Deployment Point", styles["table_header"]),
            Paragraph("Reason & Recommendation", styles["table_header"]),
            Paragraph("Status", styles["table_header"]),
        ]
    ]
    for r in reports:
        control = r.get("control", "")
        deployment_point = r.get("deploymentPoint", "")
        dp = f"{control} - {deployment_point}" if control else deployment_point
        reason = r.get("reason", "")
        recommendation = r.get("aiRecommendation", "")

        reason_para = Paragraph(f"<b>Reason:</b> {reason}" if reason else "-", styles["table_cell"])
        rec_para = Paragraph(
            f"<b>Recommendation:</b> {recommendation}" if recommendation else "-",
            styles["table_cell"],
        )
        table_data.append(
            [
                Paragraph(dp, styles["table_cell"]),
                [reason_para, Spacer(1, 2 * mm), rec_para],
                _get_status_flowable(r.get("status", "")),
            ]
        )

    table = Table(table_data, colWidths=[52 * mm, 104 * mm, 26 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLORS["primary_light"]),
                ("TEXTCOLOR", (0, 0), (-1, 0), COLORS["primary"]),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLORS["border"]),
                ("BOX", (0, 0), (-1, -1), 0.5, COLORS["border"]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _build_framework_section_story(group_key: str, reports: list[dict], styles) -> list:
    key = str(hash(group_key))
    return [
        Paragraph(group_key, styles["toc_invisible_control"]),
        Paragraph(f'<a name="{key}"/>{group_key.replace("&", "&amp;")}', styles["section_title"]),
        Spacer(1, 2 * mm),
        _build_framework_stats_table(reports, styles),
        Spacer(1, 6 * mm),
        _build_framework_details_table(reports, styles),
        Spacer(1, 8 * mm),
    ]


def generate_compliance_report_pdf(filtered_reports: list[dict]) -> bytes:
    """Generate a PDF for the Compliance Report."""
    buffer = io.BytesIO()
    doc = VoraDocTemplate(
        buffer,
        pagesize=REPORT_PAGESIZE,
        leftMargin=REPORT_MARGINS["leftMargin"],
        rightMargin=REPORT_MARGINS["rightMargin"],
        topMargin=REPORT_MARGINS["topMargin"],
        bottomMargin=REPORT_MARGINS["bottomMargin"],
    )

    styles = get_shared_styles()
    story = []
    story.extend(_build_cover_story(styles))
    story.extend(build_toc_story(styles))

    grouped_reports = _group_reports_by_framework(filtered_reports)
    if not grouped_reports:
        story.append(Paragraph("No records found matching the applied filters.", styles["meta"]))
    else:
        text = "Compliance Details"
        key = str(hash(text))
        story.extend(
            [
                Paragraph(text, styles["toc_invisible_section"]),
                Paragraph(f'<a name="{key}"/>Compliance Details', styles["h2"]),
                Spacer(1, 4 * mm),
            ]
        )

        for group_key, reports in grouped_reports.items():
            story.extend(_build_framework_section_story(group_key, reports, styles))

    doc.addPageTemplates(
        [
            reportlab.platypus.PageTemplate(
                id="cover",
                frames=[get_cover_frame()],
                onPage=get_cover_callback("VORA Compliance Report", "Generated by VORA"),
            ),
            reportlab.platypus.PageTemplate(
                id="normal",
                frames=[get_shared_frame()],
                onPage=lambda canv, doc: draw_common_footer(
                    canv, doc.page, REPORT_PAGESIZE, "Compliance Report Details"
                ),
            ),
        ]
    )
    doc.multiBuild(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
