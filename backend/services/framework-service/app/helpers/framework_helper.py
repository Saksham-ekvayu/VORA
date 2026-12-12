"""Framework metadata, approval, and assignment conversion helpers."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from vora_shared import messages as msg
from vora_shared.models.framework import Framework


def now() -> datetime:
    return datetime.now(UTC)


def parse_upload_metadata(raw: str | dict[str, Any] | None) -> dict[str, Any]:
    if raw is None:
        return {}
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


def update_framework_metadata(metadata: dict[str, Any], framework: Framework) -> None:
    for field in ("frameworkName", "frameworkCode", "frameworkVersion", "frameworkCategoryId"):
        value = metadata.get(field)
        if value is not None:
            setattr(framework, field, str(value) if field == "frameworkCategoryId" else value)
    if metadata.get("frameworkType") in {"custom", "industry"}:
        framework.frameworkType = metadata["frameworkType"]


def approval_status(framework: Framework) -> str:
    approval = framework.approval or {}
    return approval.get("status", "pending") if isinstance(approval, dict) else "pending"


def approval_by(framework: Framework) -> str | None:
    approval = framework.approval or {}
    return approval.get("by") if isinstance(approval, dict) else None


def approval_date(framework: Framework):
    approval = framework.approval or {}
    return approval.get("date") if isinstance(approval, dict) else None


def approval_remark(framework: Framework) -> str | None:
    approval = framework.approval or {}
    return approval.get("remark") if isinstance(approval, dict) else None


def get_framework_message(
    data_length: int, search: str | None, ai_status: str | None, approval_status_filter: str | None
) -> str:
    if data_length:
        return msg.FRAMEWORK_MESSAGES["USER_FRAMEWORKS_RETRIEVED"]
    if search or ai_status or approval_status_filter:
        return msg.FRAMEWORK_MESSAGES["NO_FRAMEWORKS_MATCH_CRITERIA"]
    return msg.FRAMEWORK_MESSAGES["NO_USER_FRAMEWORKS"]


def get_next_section_id(sections: list[Any]) -> str:
    max_number = 0
    for section in sections:
        section_id = section.get("id") if isinstance(section, dict) else getattr(section, "id", "")
        match = re.match(r"^SEC-(\d+)$", str(section_id or ""))
        if match:
            max_number = max(max_number, int(match.group(1)))
    return f"SEC-{max_number + 1:02d}"


def get_next_control_id(sections: list[dict[str, Any]], section_id: str) -> str:
    existing_ids = {
        str(control.get("id"))
        for section in sections
        for control in section.get("controls", [])
        if control.get("id") is not None
    }
    index = 1
    while f"{section_id}.{index}" in existing_ids:
        index += 1
    return f"{section_id}.{index}"


def invalid_control_weightage(sections: list[dict[str, Any]]) -> dict[str, Any] | None:
    for section in sections or []:
        for control in section.get("controls", []):
            weightage = control.get("weightage")
            if not isinstance(weightage, (int, float)) or not 1 <= weightage <= 10:
                return control
    return None


def transform_extraction_to_assignment(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for section in sections or []:
        controls = []
        for control in section.get("controls", []):
            weight = control.get("weightage", 10)
            points = [
                {
                    "id": point.get("id"),
                    "name": point.get("name"),
                    "status": point.get("status", "pending"),
                    "path": point.get("path", ""),
                    "remark": point.get("remark", ""),
                    "weightage": {
                        "framework_weightage": point.get("weightage", 10),
                        "organization_weightage": point.get("weightage", 10),
                    },
                }
                for point in control.get("deployment_points", [])
            ]
            controls.append(
                {
                    "id": control.get("id"),
                    "name": control.get("name"),
                    "description": control.get("description", ""),
                    "deployment_points": points,
                    "customization": {
                        "source": "system",
                        "is_applicable": True,
                        "weightage": {"framework_weightage": weight, "organization_weightage": weight},
                    },
                }
            )
        result.append({"id": section.get("id"), "name": section.get("name"), "controls": controls})
    return result
