"""Port of deployment-framework-service-main/src/helpers/framework-assignment-report.helper.js.

Rebuilt with reportlab/platypus (flowable-based layout) instead of pdfkit's
manual absolute positioning; content and structure are preserved.
"""

import re
from functools import partial
from io import BytesIO
from typing import Any

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from vora_shared.models import FrameworkAssignment
from vora_shared.models.framework_assignment import AssignmentSection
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

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_assignment_helper as assignment_helper

SYSTEM_UNKNOWN_LABEL = "System / Unknown"


async def prepare_assignment_report(session, assignment_id: str, ctx):
    assignment = await _load_assignment_for_report(session, assignment_id, ctx.tenant_id)
    if not assignment:
        return None, None, error("Assignment not found", 404)
    failure = await access_helper.validate_assignment_scope(session, assignment, ctx)
    if failure:
        return None, None, failure
    if assignment.status == "revoked":
        return None, None, error("Revoked framework assignments are unavailable.", 409)
    users = await assignment_helper.hydrate_user_refs(session, [assignment])
    organizations = await assignment_helper.hydrate_organizations(session, [assignment])
    organization = organizations.get(str(assignment.organizationId)) if assignment.organizationId else None
    session.expunge(assignment)
    _hydrate_report_references(assignment, users)
    filename = _assignment_report_filename(assignment)
    return generate_framework_assignment_report_pdf(assignment, organization), filename, None


async def _load_assignment_for_report(session, assignment_id: str, tenant_id: str | None):
    stmt = select(FrameworkAssignment).where(FrameworkAssignment.id == str(assignment_id))
    if tenant_id:
        stmt = stmt.where(FrameworkAssignment.tenantId == tenant_id)
    return (await session.execute(stmt)).scalar_one_or_none()


def _hydrate_report_references(assignment, users):
    assignment.assignmentHistory = [
        _hydrate_history_event(event, users) for event in (assignment.assignmentHistory or [])
    ]
    assignment.finalization = _hydrate_finalization(assignment.finalization, users)


def _hydrate_history_event(event, users):
    item = dict(event)
    user_id = str(item.get("by")) if item.get("by") else None
    if user_id and user_id in users:
        item["by"] = users[user_id]
    return item


def _hydrate_finalization(finalization, users):
    if not finalization:
        return finalization
    result = dict(finalization)
    user_id = str(result.get("finalizedBy")) if result.get("finalizedBy") else None
    if user_id and user_id in users:
        result["finalizedBy"] = users[user_id]
    return result


def _assignment_report_filename(assignment):
    base_name = assignment.frameworkName or assignment.frameworkCode
    safe_name = "_".join(filter(None, re.sub(r"[^a-zA-Z0-9]", "_", base_name).split("_")))
    version = (assignment.frameworkVersion or "framework").replace(".", "_")
    return f"{safe_name}_assigned_v{version}_report.pdf"


_styles_dict = get_shared_styles()


def _assignment_page_callback(header_text, canvas, doc):
    draw_common_footer(canvas, doc.page, REPORT_PAGESIZE, header_text)


def _make_assignment_info_cell(label: str, value: str):
    if not label:
        return ""
    return [
        Paragraph(
            label,
            ParagraphStyle(
                "AssigLabel",
                fontName="Helvetica-Bold",
                fontSize=8,
                textColor=COLORS["primary"],
            ),
        ),
        Paragraph(
            value,
            ParagraphStyle(
                "AssigVal",
                fontName="Helvetica",
                fontSize=10,
                textColor=COLORS["dark_text"],
                spaceBefore=4,
            ),
        ),
    ]


def _display_user(user: Any) -> str:
    if not user:
        return SYSTEM_UNKNOWN_LABEL
    if hasattr(user, "name") and user.name:
        return user.name
    if hasattr(user, "email") and user.email:
        return user.email
    if isinstance(user, dict):
        if user.get("name"):
            return user["name"]
        if user.get("email"):
            return user["email"]
    return str(user)


def _safe_get(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _add_header_section(story: list[Any], assignment: Any):
    story.extend(_assignment_cover_title(assignment))
    story.append(_assignment_version_box(assignment))


def _assignment_cover_title(assignment):
    name = assignment.frameworkName or assignment.frameworkCode
    return [
        Spacer(1, 30),
        Paragraph("COMPLIANCE / SECURITY", _styles_dict["cover_over_title"]),
        Paragraph("Assigned Framework", _styles_dict["cover_title1"]),
        Paragraph("Report", _styles_dict["cover_title2"]),
        HRFlowable(
            width=45 * mm, color=COLORS["primary"], thickness=3.5, spaceBefore=4, spaceAfter=20, hAlign="LEFT"
        ),
        Spacer(1, 10),
        Paragraph(str(name), _styles_dict["cover_subtitle1"]),
        Paragraph("Framework assignment and compliance reference", _styles_dict["cover_subtitle2"]),
    ]


def _assignment_version_box(assignment):
    label = ParagraphStyle("Lbl", fontName="Helvetica-Bold", fontSize=8, textColor=COLORS["primary"])
    value = ParagraphStyle(
        "Val", fontName="Helvetica", fontSize=12, textColor=COLORS["dark_text"], spaceBefore=5
    )
    columns = [
        [Paragraph("FRAMEWORK VERSION", label), Paragraph(str(assignment.frameworkVersion or "-"), value)],
        [Paragraph("FRAMEWORK CODE", label), Paragraph(str(assignment.frameworkCode or "-"), value)],
    ]
    table = Table([columns], colWidths=[80 * mm, 80 * mm])
    table.setStyle(TableStyle(_assignment_version_box_style()))
    return table


def _assignment_version_box_style():
    return [
        ("BACKGROUND", (0, 0), (-1, -1), COLORS["primary_light"]),
        ("ROUNDEDCORNERS", [8, 8, 8, 8]),
        ("BOX", (0, 0), (-1, -1), 0.5, COLORS["border"]),
        ("LINEBEFORE", (1, 0), (1, -1), 0.5, COLORS["border"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 15),
        ("RIGHTPADDING", (0, 0), (-1, -1), 15),
        ("TOPPADDING", (0, 0), (-1, -1), 15),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
    ]


def _add_stats_section(
    story: list[Any],
    assignment: Any,
    organization: Any,
    sections: list[Any],
    applicable_controls: list[Any],
    controls: list[Any],
    deployment_points: list[Any],
    org_specific_controls: int,
    avg_organization_weightage: float,
):
    story.extend(_assignment_info_flow(assignment, organization))
    story.extend(
        _assignment_stats_flow(
            sections,
            applicable_controls,
            controls,
            deployment_points,
            org_specific_controls,
            avg_organization_weightage,
        )
    )


def _assignment_info_flow(assignment, organization):
    return [
        Paragraph("Assignment Information", _styles_dict["section_title"]),
        Spacer(1, 4 * mm),
        _assignment_info_table(assignment, organization),
        Spacer(1, 10 * mm),
        Paragraph("Statistics", _styles_dict["section_title"]),
    ]


def _assignment_info_table(assignment, organization):
    row = [
        _make_assignment_info_cell("ORGANIZATION", _display_user(organization)),
        _make_assignment_info_cell("ASSIGNMENT STATUS", str(assignment.status or "assigned").upper()),
    ]
    table = Table([row], colWidths=[80 * mm, 80 * mm], hAlign="LEFT")
    table.setStyle(TableStyle(_assignment_info_table_style()))
    return table


def _assignment_info_table_style():
    return [
        ("BACKGROUND", (0, 0), (-1, -1), COLORS["primary_light"]),
        ("ROUNDEDCORNERS", [8, 8, 8, 8]),
        ("BOX", (0, 0), (-1, -1), 0.5, COLORS["border"]),
        ("LINEBEFORE", (1, 0), (1, -1), 0.5, COLORS["border"]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
    ]


def _assignment_stats_flow(sections, applicable, controls, points, org_specific, average):
    return [
        _assignment_stats_table(sections, applicable, controls, points, org_specific, average),
        Spacer(1, 15 * mm),
    ]


def _assignment_stats_table(sections, applicable, controls, points, org_specific, average):
    width = _assignment_stat_card_width()
    values = [
        ("SECTIONS", len(sections)),
        ("APPLICABLE CONTROLS", len(applicable)),
        ("NOT APPLICABLE", len(controls) - len(applicable)),
        ("DEPLOYMENT POINTS", len(points)),
        ("ORG SPECIFIC CONTROLS", org_specific),
        ("AVG ORGANIZATION WEIGHT", f"{average}/10"),
    ]
    cards = [build_stat_card(label, value, _styles_dict, width=width) for label, value in values]
    table = Table([cards[index : index + 3] for index in range(0, len(cards), 3)], hAlign="LEFT")
    table.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return table


def _assignment_stat_card_width():
    margins = REPORT_MARGINS["leftMargin"] + REPORT_MARGINS["rightMargin"]
    return (REPORT_PAGESIZE[0] - margins) / 3


def _get_user_info(user: Any) -> tuple[str, str]:
    if not user:
        return SYSTEM_UNKNOWN_LABEL, ""

    name = ""
    email = ""
    if hasattr(user, "name") and user.name:
        name = user.name
    elif isinstance(user, dict) and user.get("name"):
        name = user["name"]

    if hasattr(user, "email") and user.email:
        email = user.email
    elif isinstance(user, dict) and user.get("email"):
        email = user["email"]

    if not name and not email:
        return str(user), ""

    if not name:
        name = email
        email = ""

    return name, email


def _add_signatures_section(story: list[Any], assignment: Any):
    story.append(Spacer(1, 15 * mm))
    story.append(Paragraph("Signatures & Approvals", _styles_dict["section_title"]))
    add_signatures_block(story, _assignment_signatures(assignment, format_pdf_date))


def _assignment_signatures(assignment, format_date):
    return [_assigned_signature(assignment, format_date), _finalized_signature(assignment, format_date)]


def _assigned_signature(assignment, format_date):
    event = _first_assignment_event(_safe_get(assignment, "assignmentHistory", []))
    if not event:
        return {"title": "ASSIGNED BY", "name": SYSTEM_UNKNOWN_LABEL, "email": "", "date": "N/A"}
    name, email = _get_user_info(event.get("by"))
    return {"title": "ASSIGNED BY", "name": name, "email": email, "date": format_date(event.get("date"))}


def _first_assignment_event(history):
    events = [event for event in history or [] if event.get("action") == "assigned"]
    return min(events, key=lambda event: event.get("date", "")) if events else None


def _finalized_signature(assignment, format_date):
    finalization = assignment.finalization
    finalized = _safe_get(finalization, "isFinalized")
    if not finalized:
        return {"title": "FINALIZED BY", "name": "N/A", "email": "", "date": "N/A"}
    name, email = _get_user_info(_safe_get(finalization, "finalizedBy"))
    return {
        "title": "FINALIZED BY",
        "name": name,
        "email": email,
        "date": format_date(_safe_get(finalization, "finalizedAt")),
    }


def _get_control_label_info(control: Any) -> tuple[str, Any]:
    applicable = not control.customization or control.customization.is_applicable is not False
    is_org_specific = bool(
        control.customization and str(control.customization.source or "").lower() == "custom"
    )
    fw_weight = (
        control.customization.weightage.framework_weightage
        if control.customization and control.customization.weightage
        else 0
    )
    cust_weight = (
        control.customization.weightage.organization_weightage
        if control.customization and control.customization.weightage
        else 0
    )

    if not applicable:
        return "NOT APPLICABLE", COLORS["danger"]
    if is_org_specific:
        return "ORG SPECIFIC CONTROL", COLORS["warning"]
    return f"FW {int(fw_weight)}/10 | Organization {int(cust_weight)}/10", COLORS["primary"]


def _add_control_header(story: list[Any], control: Any, doc_width: float, label_text: str, accent: Any):
    text, key = _control_title(control)
    story.append(Paragraph(text, _styles_dict["toc_invisible_control"]))
    story.append(_control_header_table(text, key, label_text, accent, doc_width))


def _control_title(control):
    name = control.name or ""
    return f"[{control.id}] {name[:1].upper() + name[1:]}", str(
        hash(f"[{control.id}] {name[:1].upper() + name[1:]}")
    )


def _control_header_table(text, key, label_text, accent, doc_width):
    label_style = ParagraphStyle(
        "AFRCtrlLabel", fontName="Helvetica", fontSize=8, textColor=accent, alignment=2
    )
    table = Table(
        [
            [
                Paragraph(f'<a name="{key}"/>{text}', _styles_dict["control_title"]),
                Paragraph(label_text, label_style),
            ]
        ],
        colWidths=[doc_width * 0.65, doc_width * 0.35],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("LINEBEFORE", (0, 0), (0, 0), 3, accent),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 6),
            ]
        )
    )
    return table


def _add_control_deployment_points(story: list[Any], control: Any):
    if not control.deployment_points:
        return
    story.append(
        Paragraph(
            "Deployment Points",
            _styles_dict["dp_heading"],
        )
    )
    for idx, point in enumerate(control.deployment_points):
        remark_part = f" | Remark: {point.remark}" if point.remark else ""
        story.append(Paragraph(f"{idx + 1}. {point.name}{remark_part}", _styles_dict["dp_text"]))


def _add_single_control(story: list[Any], control: Any, doc_width: float):
    label_text, accent = _get_control_label_info(control)
    _add_control_header(story, control, doc_width, label_text, accent)

    if control.description:
        story.append(Paragraph(control.description, _styles_dict["control_desc"]))

    _add_control_deployment_points(story, control)

    story.extend(control_separator())


def _add_controls_section(story: list[Any], sections: list[Any], doc_width: float):
    story.extend(_controls_heading())
    _append_assignment_sections(story, sections, doc_width)


def _controls_heading():
    return [PageBreak(), Paragraph("Controls", _styles_dict["section_title"]), Spacer(1, 4 * mm)]


def _append_assignment_sections(story, sections, doc_width):
    for section in sections:
        story.extend(_assignment_section_flow(section, doc_width))
        for control in section.controls or []:
            _add_single_control(story, control, doc_width)


def _assignment_section_flow(section, doc_width):
    title = f"{section.id or ''} {section.name or ''}".strip()
    key = str(hash(title))
    return [
        Paragraph(title, _styles_dict["toc_invisible_section"]),
        _assignment_section_bar(title, key, doc_width),
        Spacer(1, 2 * mm),
    ]


def _assignment_section_bar(title, key, doc_width):
    table = Table(
        [[Paragraph(f'<a name="{key}"/>{title}', _styles_dict["section_title"])]],
        colWidths=[doc_width],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLORS["primary_light"]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def generate_framework_assignment_report_pdf(assignment: Any, organization: Any) -> bytes:
    buffer = BytesIO()
    doc, frame = _create_assignment_report_document(buffer, assignment)
    story = _build_assignment_report_story(assignment, organization, frame.width)
    doc.multiBuild(story)
    return buffer.getvalue()


def _create_assignment_report_document(buffer, assignment):
    frame = get_shared_frame(frame_id="normal")
    header_name = assignment.frameworkName or assignment.frameworkCode or "Framework"
    header = f"{str(header_name).upper()} - VERSION {assignment.frameworkVersion or '-'}"
    templates = [
        PageTemplate(
            id="cover",
            frames=[get_cover_frame(frame_id="cover")],
            onPage=get_cover_callback("Assigned Framework Report", f"v{assignment.frameworkVersion or '-'}"),
        ),
        PageTemplate(id="report", frames=[frame], onPage=partial(_assignment_page_callback, header)),
    ]
    document = VoraDocTemplate(
        buffer,
        pagesize=REPORT_PAGESIZE,
        **REPORT_MARGINS,
        title="Assigned Framework Report",
    )
    document.addPageTemplates(templates)
    return document, frame


def _build_assignment_report_story(assignment, organization, doc_width):
    sections = _assignment_report_sections(assignment)
    metrics = _assignment_report_metrics(sections)
    story = _assignment_report_front_matter(assignment, organization, sections, metrics)
    _add_controls_section(story, sections, doc_width)
    _add_signatures_section(story, assignment)
    return story


def _assignment_report_sections(assignment):
    return [AssignmentSection.model_validate(section) for section in (assignment.sections or [])]


def _assignment_report_metrics(sections):
    controls = [control for section in sections for control in (section.controls or [])]
    applicable = [
        control
        for control in controls
        if not control.customization or control.customization.is_applicable is not False
    ]
    points = [point for control in applicable for point in (control.deployment_points or [])]
    custom_count = sum(
        1
        for control in controls
        if control.customization and str(control.customization.source or "").lower() == "custom"
    )
    return controls, applicable, points, custom_count, _average_organization_weightage(applicable)


def _average_organization_weightage(controls):
    if not controls:
        return 0.0
    total = sum(
        (
            control.customization.weightage.organization_weightage
            if control.customization and control.customization.weightage
            else 0
        )
        for control in controls
    )
    return round(total / len(controls), 1)


def _assignment_report_front_matter(
    assignment: Any,
    organization: Any,
    sections: list[Any],
    metrics: tuple[Any, Any, Any, int, float],
) -> list[Any]:
    controls, applicable, points, custom_count, average = metrics
    story: list[Any] = []
    _add_header_section(story, assignment)
    story.extend([NextPageTemplate("report"), PageBreak(), *build_toc_story(_styles_dict)])
    _add_stats_section(
        story, assignment, organization, sections, applicable, controls, points, custom_count, average
    )
    return story
