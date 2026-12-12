"""Editable assignment control operations."""

from copy import deepcopy
from typing import Any

from vora_shared import messages as msg
from vora_shared.models import FrameworkAssignment
from vora_shared.responses import error, success

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_helper
from app.helpers.framework_assignment_helper import now


async def load_editable_assignment(session, assignment_id: str, ctx):
    assignment = await session.get(FrameworkAssignment, str(assignment_id))
    if not assignment:
        return None, error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"], 404)
    failure = await access_helper.validate_assignment_editable(session, assignment, ctx)
    if failure:
        return None, failure
    return assignment, None


def assignment_sections(assignment) -> list[dict[str, Any]]:
    return deepcopy(assignment.sections or [])


def find_control(sections, control_id: str):
    return next(
        (
            control
            for section in sections
            for control in section.get("controls", [])
            if control.get("id") == control_id
        ),
        None,
    )


def next_control_id(sections, section_id: str) -> str:
    ids = {str(control.get("id")) for control in _controls(sections) if control.get("id") is not None}
    index = 1
    while f"{section_id}.{index}" in ids:
        index += 1
    return f"{section_id}.{index}"


def _controls(sections):
    return [control for section in sections for control in section.get("controls", [])]


def save_sections(assignment, sections) -> None:
    assignment.sections = sections
    assignment.updatedAt = now()


def add_control(sections, section_id: str | None, body: dict[str, Any], user_id: str):
    name = str(body.get("name") or "").strip()
    new_section = body.get("newSection")
    if not name or (not section_id and not str(new_section or "").strip()):
        return None, error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CONTROL_SECTION_NAME_REQUIRED"], 400)
    section, failure = _target_section(sections, section_id, new_section)
    if failure:
        return None, failure
    control = _new_control(sections, section, body, user_id)
    section.setdefault("controls", []).append(control)
    return control, None


def _target_section(sections, section_id: str | None, new_section: str | None):
    section = next((item for item in sections if item.get("id") == section_id), None)
    if not new_section:
        return (
            (section, None)
            if section
            else (None, error(msg.FRAMEWORK_MESSAGES["SECTION_NOT_FOUND_SIMPLE"], 404))
        )
    name = new_section.strip()
    if not name:
        return None, error(msg.FRAMEWORK_MESSAGES["SECTION_NAME_REQUIRED_SIMPLE"], 400)
    if any((item.get("name") or "").strip().lower() == name.lower() for item in sections):
        return None, error(msg.FRAMEWORK_MESSAGES["SECTION_ALREADY_EXISTS_SIMPLE"], 409)
    section = {"id": framework_helper.get_next_section_id(sections), "name": name, "controls": []}
    sections.append(section)
    return section, None


def _new_control(sections, section, body, user_id):
    return {
        "id": next_control_id(sections, section["id"]),
        "name": str(body["name"]).strip(),
        "description": body.get("description", ""),
        "deployment_points": body.get("deployment_points", []),
        "customization": {
            "source": "custom",
            "addedBy": str(user_id),
            "is_applicable": True,
            "weightage": {"framework_weightage": 10, "organization_weightage": 10},
        },
    }


def update_control(control: dict[str, Any], body: dict[str, Any]) -> None:
    for field in ("name", "description", "deployment_points"):
        if field in body:
            control[field] = body[field]


def delete_control(sections, control_id: str) -> bool:
    original_count = sum(len(section.get("controls", [])) for section in sections)
    for section in sections:
        section["controls"] = [
            control for control in section.get("controls", []) if control.get("id") != control_id
        ]
    sections[:] = [section for section in sections if section.get("controls")]
    remaining_count = sum(len(section.get("controls", [])) for section in sections)
    return original_count != remaining_count


def set_control_weightage(control, weightage: dict[str, Any]) -> None:
    customization = control.setdefault("customization", {})
    current = customization.setdefault("weightage", {})
    current.update(
        {
            key: value
            for key, value in weightage.items()
            if key in {"framework_weightage", "organization_weightage"} and value is not None
        }
    )
    customization["updatedAt"] = now().isoformat()


def set_applicability(controls, applicable: bool) -> None:
    for control in controls:
        control.setdefault("customization", {})["is_applicable"] = applicable


async def add_assigned_control(session, assignment_id: str, ctx, body: dict[str, Any]):
    assignment, sections, failure = await _editable_sections(session, assignment_id, ctx)
    if failure:
        return failure
    control, failure = add_control(sections, body.get("sectionId"), body, str(ctx.user.id))
    if failure:
        return failure
    save_sections(assignment, sections)
    return success({"control": control}, msg.FRAMEWORK_MESSAGES["CONTROL_ADDED"])


async def update_assigned_control(session, assignment_id: str, control_id: str, ctx, body: dict[str, Any]):
    assignment, sections, control, failure = await _editable_control(session, assignment_id, control_id, ctx)
    if failure:
        return failure
    update_control(control, body)
    save_sections(assignment, sections)
    return success({"control": control}, msg.FRAMEWORK_MESSAGES["CONTROL_UPDATED"])


async def delete_assigned_control(session, assignment_id: str, control_id: str, ctx):
    assignment, sections, _, failure = await _editable_control(session, assignment_id, control_id, ctx)
    if failure:
        return failure
    delete_control(sections, control_id)
    if not access_helper.has_applicable_control(sections):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["APPLICABLE_CONTROL_REQUIRED"], 400)
    save_sections(assignment, sections)
    return success({"controlId": control_id}, msg.FRAMEWORK_MESSAGES["CONTROL_DELETED"])


async def update_assigned_control_weightage(session, assignment_id: str, control_id: str, ctx, weightage):
    if not isinstance(weightage, dict):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CONTROL_WEIGHTAGE_REQUIRED"], 400)
    assignment, sections, control, failure = await _editable_control(session, assignment_id, control_id, ctx)
    if failure:
        return failure
    set_control_weightage(control, weightage)
    save_sections(assignment, sections)
    return success({"control": control}, msg.FRAMEWORK_MESSAGES["CONTROL_WEIGHTAGE_UPDATED"])


async def update_assigned_control_applicability(session, assignment_id: str, control_ids, applicable, ctx):
    if not control_ids or not isinstance(applicable, bool):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CONTROL_IDS_APPLICABILITY_REQUIRED"], 400)
    assignment, failure = await load_editable_assignment(session, assignment_id, ctx)
    if failure:
        return failure
    sections = assignment_sections(assignment)
    matches = [control for control in _controls(sections) if control.get("id") in control_ids]
    if not matches:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CONTROLS_NOT_FOUND"], 404)
    set_applicability(matches, applicable)
    if not access_helper.has_applicable_control(sections):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["APPLICABLE_CONTROL_REQUIRED"], 400)
    save_sections(assignment, sections)
    return success(
        {
            "controlIds": [control["id"] for control in matches],
            "is_applicable": applicable,
        },
        "Control applicability updated successfully.",
    )


async def _editable_sections(session, assignment_id: str, ctx):
    assignment, failure = await load_editable_assignment(session, assignment_id, ctx)
    if failure:
        return None, None, failure
    return assignment, assignment_sections(assignment), None


async def _editable_control(session, assignment_id: str, control_id: str, ctx):
    assignment, sections, failure = await _editable_sections(session, assignment_id, ctx)
    if failure:
        return None, None, None, failure
    control = find_control(sections, control_id)
    if not control:
        return None, None, None, error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNED_CONTROL_NOT_FOUND"], 404)
    return assignment, sections, control, None
