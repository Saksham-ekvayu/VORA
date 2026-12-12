"""Helpers for editing merged framework controls and sections."""

from typing import Any

from vora_shared import messages as msg
from vora_shared.framework_access import is_framework_approved
from vora_shared.models.framework import Framework
from vora_shared.models.framework_merge import FrameworkMerge
from vora_shared.responses import error, success

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_helper


async def load_editable_merge(session, framework_id: str, user):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    failure = access_helper.require_framework_manager(user)
    if failure:
        return None, None, failure
    if is_framework_approved(framework):
        return None, None, error(msg.FRAMEWORK_MESSAGES["APPROVED_FRAMEWORK_CONTROLS_DENIED"], 403)
    failure = await access_helper.validate_category_access(session, framework.frameworkCategoryId, user)
    if failure:
        return None, None, failure
    merge = await _current_merge(session, framework)
    if not merge:
        return None, None, error(msg.FRAMEWORK_MESSAGES["MERGE_BEFORE_CONTROL_EDIT"], 409)
    sections = (merge.controls or {}).get("controls_data", [])
    return framework, (merge, [dict(section) for section in sections]), None


async def _current_merge(session, framework: Framework) -> FrameworkMerge | None:
    if not framework.mergeId:
        return None
    return await session.get(FrameworkMerge, framework.mergeId)


def save_merge_sections(merge: FrameworkMerge, sections: list[dict[str, Any]]) -> None:
    total_controls = sum(len(section.get("controls") or []) for section in sections)
    total_dps = sum(
        len(control.get("deployment_points") or [])
        for section in sections
        for control in section.get("controls") or []
    )
    merge.controls = {
        **(merge.controls or {}),
        "controls_data": sections,
        "total_sections": len(sections),
        "total_controls": total_controls,
        "total_dps": total_dps,
    }
    merge.summary = {
        **(merge.summary or {}),
        "total_sections": len(sections),
        "total_controls": total_controls,
        "total_dps": total_dps,
    }


def find_control(sections: list[dict[str, Any]], control_id: str) -> dict[str, Any] | None:
    return next(
        (
            control
            for section in sections
            for control in section.get("controls", [])
            if control.get("id") == control_id
        ),
        None,
    )


async def add_merged_control(session, framework_id: str, user, body):
    if not body.name.strip() or (not body.sectionId and not (body.newSection or "").strip()):
        return error(msg.FRAMEWORK_MESSAGES["SECTION_CONTROL_INPUT_REQUIRED"], 400)
    framework, state, failure = await load_editable_merge(session, framework_id, user)
    if failure:
        return failure
    merge, sections = state
    section, failure = _target_section(sections, body.sectionId, body.newSection)
    if failure:
        return failure
    control = _new_merged_control(sections, section, body)
    section.setdefault("controls", []).append(control)
    save_merge_sections(merge, sections)
    framework.updatedAt = framework_helper.now()
    return success({"control": control, "sectionId": section["id"]}, msg.FRAMEWORK_MESSAGES["CONTROL_ADDED"])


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


def _new_merged_control(sections, section, body):
    return {
        "id": framework_helper.get_next_control_id(sections, section["id"]),
        "name": body.name.strip(),
        "description": body.description or "",
        "weightage": 10,
        "deployment_points": [point.model_dump(mode="json") for point in body.deployment_points],
    }


async def update_merged_control(session, framework_id: str, control_id: str, user, body):
    if body.name is not None and not body.name.strip():
        return error(msg.FRAMEWORK_MESSAGES["CONTROL_NAME_EMPTY"], 400)
    framework, merge, sections, control, failure = await _load_target_control(
        session, framework_id, control_id, user
    )
    if failure:
        return failure
    _apply_control_changes(control, body)
    save_merge_sections(merge, sections)
    framework.updatedAt = framework_helper.now()
    return success({"control": control}, msg.FRAMEWORK_MESSAGES["CONTROL_UPDATED"])


def _apply_control_changes(control, body):
    if body.name is not None:
        control["name"] = body.name.strip()
    if body.description is not None:
        control["description"] = body.description.strip()
    if body.deployment_points is not None:
        control["deployment_points"] = [point.model_dump(mode="json") for point in body.deployment_points]


async def update_merged_control_weightage(
    session, framework_id: str, control_id: str, user, weightage: float
):
    if weightage < 0:
        return error(msg.FRAMEWORK_MESSAGES["CONTROL_WEIGHTAGE_NON_NEGATIVE"], 400)
    framework, merge, sections, control, failure = await _load_target_control(
        session, framework_id, control_id, user
    )
    if failure:
        return failure
    control["weightage"] = weightage
    save_merge_sections(merge, sections)
    framework.updatedAt = framework_helper.now()
    return success({"control": control}, msg.FRAMEWORK_MESSAGES["CONTROL_WEIGHTAGE_UPDATED"])


async def delete_merged_control(session, framework_id: str, control_id: str, user):
    framework, merge, sections, _, failure = await _load_target_control(
        session, framework_id, control_id, user
    )
    if failure:
        return failure
    for section in sections:
        section["controls"] = [item for item in section.get("controls", []) if item.get("id") != control_id]
    sections = [section for section in sections if section.get("controls")]
    save_merge_sections(merge, sections)
    framework.updatedAt = framework_helper.now()
    return success({"controlId": control_id}, msg.FRAMEWORK_MESSAGES["CONTROL_DELETED"])


async def rename_merged_section(session, framework_id: str, section_id: str, user, name: str):
    if not name.strip():
        return error(msg.FRAMEWORK_MESSAGES["SECTION_NAME_REQUIRED_SIMPLE"], 400)
    framework, state, failure = await load_editable_merge(session, framework_id, user)
    if failure:
        return failure
    merge, sections = state
    section = next((item for item in sections if item.get("id") == section_id), None)
    if not section:
        return error(msg.FRAMEWORK_MESSAGES["SECTION_NOT_FOUND_SIMPLE"], 404)
    clean_name = name.strip()
    if _section_name_exists(sections, section_id, clean_name):
        return error(msg.FRAMEWORK_MESSAGES["SECTION_ALREADY_EXISTS_SIMPLE"], 409)
    section["name"] = clean_name
    save_merge_sections(merge, sections)
    framework.updatedAt = framework_helper.now()
    return success({"section": section}, msg.FRAMEWORK_MESSAGES["SECTION_UPDATED"])


def _section_name_exists(sections, current_id: str, name: str) -> bool:
    return any(
        item.get("id") != current_id and (item.get("name") or "").strip().lower() == name.lower()
        for item in sections
    )


async def _load_target_control(session, framework_id: str, control_id: str, user):
    framework, state, failure = await load_editable_merge(session, framework_id, user)
    if failure:
        return None, None, None, None, failure
    merge, sections = state
    control = find_control(sections, control_id)
    if not control:
        return (
            None,
            None,
            None,
            None,
            error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNED_CONTROL_NOT_FOUND"], 404),
        )
    return framework, merge, sections, control, None
