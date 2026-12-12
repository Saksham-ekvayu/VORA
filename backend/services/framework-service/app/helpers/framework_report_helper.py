"""Port of framework-report.helper.js using reportlab.

Generates a professional framework report PDF, built with the reportlab
Platypus flowable API (Paragraph/Table/Spacer) instead of pdfkit's
manual/absolute positioning, but with equivalent content and sections:
header banner, summary stat cards, file information table, and a full
sections/controls breakdown with deployment points.
"""

from __future__ import annotations

import io
import re
from functools import partial

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from vora_shared import messages as msg
from vora_shared.models import User
from vora_shared.models.framework import Framework
from vora_shared.models.framework_merge import FrameworkMerge
from vora_shared.pdf import (
    COLORS,
    REPORT_MARGINS,
    REPORT_PAGESIZE,
    VoraDocTemplate,
    add_signatures_block,
    build_stat_card,
    build_toc_story,
    control_separator,
    draw_common_footer,
    format_pdf_date,
    get_cover_callback,
    get_cover_frame,
    get_shared_frame,
    get_shared_styles,
)
from vora_shared.responses import error


def _stat_status_color(ai_status: str) -> colors.Color:
    if ai_status in ("completed", "approved", "extracted"):
        return COLORS["green"]
    if ai_status in ("pending", "processing"):
        return COLORS["amber"]
    return COLORS["gray"]


def _build_stats_table(sections: list[dict], styles: dict) -> Table:
    total_sections = len(sections)
    all_controls = [c for s in sections for c in (s.get("controls") or [])]
    total_controls = len(all_controls)
    total_dps = sum(len(c.get("deployment_points") or []) for c in all_controls)
    total_weightage = sum((c.get("weightage") or 0) for c in all_controls)
    avg_weightage = round(total_weightage / total_controls, 1) if total_controls > 0 else 0.0

    usable_width = REPORT_PAGESIZE[0] - (REPORT_MARGINS["leftMargin"] + REPORT_MARGINS["rightMargin"])
    card_width = usable_width / 4

    stats = [
        ("TOTAL SECTIONS", total_sections),
        ("TOTAL CONTROLS", total_controls),
        ("DEPLOYMENT POINTS", total_dps),
        ("AVG PRIORITY SCORE", f"{avg_weightage}/10"),
    ]

    stat_cards = [build_stat_card(label, value, styles, width=card_width) for label, value in stats]
    rows = [stat_cards[i : i + 4] for i in range(0, len(stat_cards), 4)]
    stats_table = Table(rows, hAlign="LEFT", spaceBefore=0, spaceAfter=0)
    stats_table.setStyle(
        TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)])
    )
    return stats_table


def _attr(obj, key, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _build_file_table(framework, styles: dict) -> Table:
    header = [
        Paragraph("DOCUMENT ID", styles["table_header"]),
        Paragraph("FILE NAME", styles["table_header"]),
        Paragraph("SIZE", styles["table_header"]),
        Paragraph("AI EXTRACTION STATUS", styles["table_header"]),
    ]
    rows = [header, *[_document_table_row(item, styles) for item in reversed(framework.documents or [])]]
    table = Table(rows, colWidths=[60, 240, 70, 130], repeatRows=1)
    table.setStyle(TableStyle(_file_table_styles()))
    return table


def _document_table_row(document, styles):
    document_id = _attr(document, "fileId")
    file_size = _attr(document, "fileSize")
    filename = _attr(document, "originalFileName")
    status = "pending"
    size = f"{file_size / (1024 * 1024):.2f} MB" if file_size else "—"
    status_style = ParagraphStyle(
        "StatusCell",
        parent=styles["table_cell"],
        fontName="Helvetica-Bold",
        textColor=_stat_status_color(status),
    )
    return [
        Paragraph(str(document_id or "—"), styles["table_cell"]),
        Paragraph(filename or "—", styles["table_cell"]),
        Paragraph(size, styles["table_cell"]),
        Paragraph(status.upper(), status_style),
    ]


def _file_table_styles():
    return [
        ("BACKGROUND", (0, 0), (-1, 0), COLORS["primary_light"]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, COLORS["border"]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]


def _build_control_block(control: dict, styles: dict) -> list:
    flow = _control_title_flow(control, styles)
    if control.get("description"):
        flow.append(Paragraph(control["description"], styles["control_desc"]))
    flow.extend(_control_remark_flow(control, styles))
    flow.extend(_deployment_guidelines(control, styles))
    flow.extend(control_separator())
    return flow


def _control_title_flow(control, styles):
    label = _control_label(control)
    return [
        Paragraph(label, styles["toc_invisible_control"]),
        _control_header_table(control, label, styles),
    ]


def _control_label(control):
    name = control.get("name") or ""
    return f"[{control.get('id')}] {name[:1].upper() + name[1:]}"


def _control_header_table(control, label: str, styles):
    weight = control.get("weightage")
    weight_text = "—" if weight is None else str(weight)
    table = Table(
        [
            [
                Paragraph(f'<a name="{hash(label)}"/>{label}', styles["control_title"]),
                Paragraph(f"Priority Weightage: {weight_text}/10", styles["control_weightage"]),
            ]
        ],
        colWidths=[340, 140],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 6),
                ("LINEBEFORE", (0, 0), (0, 0), 3, COLORS["secondary"]),
            ]
        )
    )
    return table


def _control_remark_flow(control, styles):
    remark = control.get("remark")
    if not remark:
        return []
    table = Table([[Paragraph(f"<b>Remark:</b> {remark}", styles["remark"])]], colWidths=[480], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLORS["remark_bg"]),
                ("BOX", (0, 0), (-1, -1), 0.5, COLORS["remark_border"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return [Spacer(1, 4), table]


def _deployment_guidelines(control, styles):
    points = control.get("deployment_points") or []
    if not points:
        return []
    return [
        Paragraph("Deployment Guidelines:", styles["dp_heading"]),
        *[
            Paragraph(_deployment_point_text(index, point), styles["dp_text"])
            for index, point in enumerate(points, start=1)
        ],
    ]


def _deployment_point_text(index: int, point: dict) -> str:
    label = f"{index}. {point.get('name', '')}"
    return f"{label} | Guideline Remark: {point['remark']}" if point.get("remark") else label


def _calc_avg_dp_weightage(dps: list) -> float | None:
    dp_weights = []
    for dp in dps:
        dp_w = _attr(dp, "weightage")
        if dp_w is not None:
            try:
                dp_weights.append(float(dp_w))
            except (ValueError, TypeError):
                pass
    return round(sum(dp_weights) / len(dp_weights), 1) if dp_weights else None


def _parse_control(c) -> dict:
    dps = _attr(c, "deployment_points") or []
    c_weightage = _attr(c, "weightage")
    if c_weightage is None and dps:
        c_weightage = _calc_avg_dp_weightage(dps)

    return {
        "id": str(_attr(c, "id")) if _attr(c, "id") is not None else None,
        "name": _attr(c, "name"),
        "description": _attr(c, "description"),
        "weightage": c_weightage,
        "remark": _attr(c, "remark"),
        "deployment_points": [{"name": _attr(dp, "name"), "remark": _attr(dp, "remark")} for dp in dps],
    }


def _parse_section(section) -> dict:
    return {
        "id": str(_attr(section, "id")) if _attr(section, "id") is not None else None,
        "name": _attr(section, "name"),
        "controls": [_parse_control(c) for c in (_attr(section, "controls") or [])],
    }


def _framework_to_dict(framework, merge_extractions: dict | None = None) -> dict:
    """Convert nested pydantic/JSONB control structures to plain dicts for the PDF."""
    merge_extraction = framework.mergeId

    if isinstance(merge_extraction, str) and merge_extractions and merge_extraction in merge_extractions:
        merge_extraction = merge_extractions[merge_extraction].controls

    controls = merge_extraction if merge_extraction else None
    if not controls:
        return {"sections": []}

    controls_data = _attr(controls, "controls_data") or []
    sections = [_parse_section(section) for section in controls_data]
    return {"sections": sections}


def _create_header_story(framework, styles: dict) -> list:
    return [*_header_title_flow(framework, styles), _framework_info_box(framework)]


def _header_title_flow(framework, styles):
    return [
        Spacer(1, 30),
        Paragraph("COMPLIANCE / SECURITY", styles["cover_over_title"]),
        Paragraph("Framework", styles["cover_title1"]),
        Paragraph("Report", styles["cover_title2"]),
        HRFlowable(
            width=45 * mm, color=COLORS["primary"], thickness=3.5, spaceBefore=4, spaceAfter=20, hAlign="LEFT"
        ),
        Spacer(1, 10),
        Paragraph(str(framework.frameworkName), styles["cover_subtitle1"]),
        Paragraph("Information security management system structure", styles["cover_subtitle2"]),
    ]


def _framework_info_box(framework):
    labels = _framework_info_columns(framework, ParagraphStyle)
    table = Table([labels], colWidths=[55 * mm, 55 * mm, 55 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLORS["primary_light"]),
                ("ROUNDEDCORNERS", [8, 8, 8, 8]),
                ("BOX", (0, 0), (-1, -1), 0.5, COLORS["border"]),
                ("LINEBEFORE", (1, 0), (1, -1), 0.5, COLORS["border"]),
                ("LINEBEFORE", (2, 0), (2, -1), 0.5, COLORS["border"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 15),
                ("RIGHTPADDING", (0, 0), (-1, -1), 15),
                ("TOPPADDING", (0, 0), (-1, -1), 15),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
            ]
        )
    )
    return table


def _framework_info_columns(framework, style_factory):
    label = style_factory("Lbl", fontName="Helvetica-Bold", fontSize=8, textColor=COLORS["primary"])
    value = style_factory(
        "Val", fontName="Helvetica", fontSize=12, textColor=COLORS["dark_text"], spaceBefore=5
    )
    framework_type = (getattr(framework, "frameworkType", None) or "—").capitalize()
    return [
        [Paragraph("FRAMEWORK VERSION", label), Paragraph(str(framework.frameworkVersion), value)],
        [Paragraph("FRAMEWORK CODE", label), Paragraph(str(framework.frameworkCode), value)],
        [Paragraph("FRAMEWORK TYPE", label), Paragraph(framework_type, value)],
    ]


def _add_approval_status(story, framework, approval_by_user):
    """Add approval status to the story."""
    approval = framework.approval or {}
    approval_status = (_attr(approval, "status") if approval else "pending") or "pending"
    approver_name = approval_by_user.name if approval_by_user else None
    approver_email = getattr(approval_by_user, "email", "") if approval_by_user else ""
    if approver_name == approver_email:
        approver_email = ""

    title = f"EXPERT REVIEW: {approval_status.upper()}"
    sig = {"title": title}

    if approval_status in ("approved", "rejected") and approver_name:
        sig["name"] = approver_name
        if approver_email:
            sig["email"] = approver_email
        approval_date = _attr(approval, "date")
        if approval and approval_date:
            sig["date"] = format_pdf_date(approval_date)

    add_signatures_block(story, [sig])


def _add_file_info(story, framework, styles: dict):
    """Add file information section to the story."""
    if framework.documents:
        story.append(Paragraph("File Information", styles["section_title"]))
        story.append(_build_file_table(framework, styles))


def _add_controls_section(story, sections: list, styles: dict):
    """Add controls section to the story."""
    story.append(Paragraph("Controls", styles["section_title"]))

    if not sections:
        story.append(
            Paragraph("No controls have been extracted for this framework yet.", styles["no_controls"])
        )
        return

    _append_section_blocks(story, sections, styles)


def _append_section_blocks(story, sections, styles):
    for section in sections:
        _add_section_block(story, section, styles)


def _add_section_block(story, section: dict, styles: dict):
    """Add a single section block to the story."""
    text = f"{section['id']} {section['name']}"
    key = str(hash(text))
    story.append(Paragraph(text, styles["toc_invisible_section"]))
    header_table = Table(
        [[Paragraph(f'<a name="{key}"/>{text}', styles["section_header"])]],
        colWidths=[520],
        hAlign="LEFT",
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLORS["primary_light"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(KeepTogether([header_table, Spacer(1, 6)]))

    _append_section_controls(story, section.get("controls") or [], styles)


def _append_section_controls(story, controls, styles):
    if not controls:
        story.append(Paragraph("No controls in this section.", styles["no_controls"]))
        story.append(Spacer(1, 8))
        return
    for control in controls:
        story.extend(_build_control_block(control, styles))


def _on_page(canvas, framework):
    """Page template callback."""
    page_num = canvas.getPageNumber()
    header_text = f"{framework.frameworkName.upper()} - VERSION {framework.frameworkVersion}"
    draw_common_footer(canvas, page_num, REPORT_PAGESIZE, header_text)


def _framework_page_callback(framework, canvas, _doc):
    _on_page(canvas, framework)


def generate_framework_report_pdf(
    framework, approval_by_user=None, merge_extractions: dict | None = None
) -> bytes:
    styles = get_shared_styles()
    buffer = io.BytesIO()
    doc = _create_framework_report_document(buffer, framework)
    story = _build_framework_report_story(framework, approval_by_user, merge_extractions, styles)
    doc.multiBuild(story)
    return buffer.getvalue()


def _create_framework_report_document(buffer, framework):
    frame = get_shared_frame(frame_id="normal")
    cover_frame = get_cover_frame(frame_id="cover")
    page_callback = partial(_framework_page_callback, framework)
    cover_callback = get_cover_callback("Framework Report", f"v{framework.frameworkVersion}")
    document = VoraDocTemplate(
        buffer,
        pagesize=REPORT_PAGESIZE,
        **REPORT_MARGINS,
        title=f"{framework.frameworkName} Report",
    )
    document.addPageTemplates(
        [
            PageTemplate(id="cover", frames=[cover_frame], onPage=cover_callback),
            PageTemplate(id="report", frames=[frame], onPage=page_callback),
        ]
    )
    return document


def _build_framework_report_story(framework, approval_by_user, merge_extractions, styles):
    controls = _framework_to_dict(framework, merge_extractions)["sections"]
    story = _framework_cover_and_toc(framework, styles)
    story.extend(_framework_statistics_flow(controls, styles))
    _add_controls_section(story, controls, styles)
    _add_approval_status(story, framework, approval_by_user)
    return story


def _framework_cover_and_toc(framework, styles):
    return [
        *_create_header_story(framework, styles),
        NextPageTemplate("report"),
        PageBreak(),
        *build_toc_story(styles),
    ]


def _framework_statistics_flow(sections, styles):
    return [
        Paragraph("Statistics", styles["section_title"]),
        _build_stats_table(sections, styles),
        Spacer(1, 10 * mm),
    ]


async def prepare_framework_report(session, framework_id: str):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    approver_id = _attr(framework.approval, "by")
    approver = await session.get(User, str(approver_id)) if approver_id else None
    merge = await session.get(FrameworkMerge, framework.mergeId) if framework.mergeId else None
    merges = {str(merge.id): merge} if merge else {}
    pdf = generate_framework_report_pdf(framework, approver, merge_extractions=merges)
    return pdf, _framework_report_filename(framework), None


def _framework_report_filename(framework) -> str:
    safe_name = re.sub(r"[^a-zA-Z0-9]", "_", framework.frameworkName)
    return f"{safe_name}_report.pdf"
