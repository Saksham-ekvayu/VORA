"""Helpers for evidence collector scheduler and agent invitation routes."""

from __future__ import annotations

import csv
import io
import logging
from email.utils import parseaddr
from pathlib import Path

import xlrd
from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.config import get_settings
from vora_shared.email import load_template, send_email

from app.db.endpoint_store import (
    create_invitation,
    mark_invitation_failed,
    organisation_name,
)

logger = logging.getLogger(__name__)

_REMOTE_AGENT_TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "remote-agent"
_AGENT_EMAIL_SUBJECT = "Action Required — One-Time Security Agent Setup"


def get_agent_download_url() -> str:
    """The link clients get in the setup email - loaded from vora_shared.config.get_settings()."""
    return get_settings().agent_download_url


def download_link(token: str | None) -> str:
    """The setup-email link; with a token it identifies the invitation (and so the organisation)."""
    download_url = get_agent_download_url()
    return f"{download_url}?t={token}" if token else download_url


async def send_one_agent_email(
    to: str, client_name: str, sender_name: str, company_name: str, download_url: str | None = None
) -> bool:
    html = load_template(
        _REMOTE_AGENT_TEMPLATES_DIR,
        "client-email-template",
        {
            "clientName": client_name,
            "senderName": sender_name,
            "companyName": company_name,
            "downloadUrl": download_url or get_agent_download_url(),
        },
    )
    return await send_email(to=to, subject=_AGENT_EMAIL_SUBJECT, html=html)


async def resolve_email_identity(
    db: AsyncSession, auth, tenant: str | None, sender_name: str | None, company_name: str | None
) -> tuple[str, str]:
    """(sender, company) for the email."""
    org: str | None = None
    if tenant:
        try:
            org = await organisation_name(db, tenant)
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
            await db.rollback()
            logger.exception("Could not look up the organisation name for %s", tenant)
    company = (company_name or "").strip() or org or "Our Company"
    user_name = getattr(getattr(auth, "user", None), "name", None) if auth is not None else None
    sender = (sender_name or "").strip() or user_name or (f"The {org} team" if org else "The Team")
    return sender, company


async def open_invitation(
    db: AsyncSession, to: str, client_name: str | None, **assignment
) -> tuple[str | None, str | None]:
    """Create invitation and enrollment token before sending email."""
    try:
        return await create_invitation(db, to, client_name, **assignment)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not create the invitation for '%s'; sending the plain link", to)
        return None, None


async def fail_invitation(db: AsyncSession, invitation_id: str | None) -> None:
    if not invitation_id:
        return
    try:
        await mark_invitation_failed(db, invitation_id)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not mark invitation %s as failed", invitation_id)


def normalise_header(value) -> str:
    return str(value or "").strip().lower()


def has_basic_email_syntax(email: str) -> bool:
    local, separator, domain = email.partition("@")
    if not separator or not local or not domain or "@" in domain:
        return False
    if any(character.isspace() for character in email):
        return False
    return any(char == "." and 0 < index < len(domain) - 1 for index, char in enumerate(domain))


def load_bulk_rows(extension: str, content: bytes) -> list:
    try:
        if extension == ".csv":
            text = content.decode("utf-8-sig")
            reader = csv.reader(io.StringIO(text))
            return list(reader)
        if extension == ".xlsx":
            workbook = load_workbook(
                io.BytesIO(content),
                read_only=True,
                data_only=True,
            )
            try:
                worksheet = workbook.active
                return list(worksheet.iter_rows(values_only=True))
            finally:
                workbook.close()
        if extension == ".xls":
            workbook = xlrd.open_workbook(file_contents=content)
            if workbook.nsheets == 0:
                raise HTTPException(
                    status_code=400,
                    detail=msg.EVIDENCE_COLLECTOR_MESSAGES["EXCEL_NO_WORKSHEETS"],
                )
            worksheet = workbook.sheet_by_index(0)
            return [worksheet.row_values(index) for index in range(worksheet.nrows)]
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UNSUPPORTED_FILE_FORMAT"],
        )
    except (csv.Error, ValueError, OSError, xlrd.XLRDError) as exc:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UNABLE_TO_READ_FILE"],
        ) from exc
    except (RuntimeError, TypeError, LookupError) as exc:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UPLOADED_FILE_CORRUPTED"],
        ) from exc


def header_column_index(headers: list[str], aliases: set[str]) -> int | None:
    return next((index for index, header in enumerate(headers) if header in aliases), None)


def parse_bulk_recipient_row(row: list, row_number: int, email_index: int, name_index: int | None):
    if not any(str(value or "").strip() for value in row):
        return None, None
    email = str(row[email_index] or "").strip() if email_index < len(row) else ""
    name = str(row[name_index] or "").strip() if name_index is not None and name_index < len(row) else ""
    if not email:
        return None, msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_ROW_EMAIL_MISSING"].format(row_number=row_number)
    _, parsed_email = parseaddr(email)
    if parsed_email != email or not has_basic_email_syntax(email):
        return None, msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_ROW_EMAIL_INVALID"].format(row_number=row_number)
    return {"reciever_name": name or "there", "reciever_email": email}, None


def validate_bulk_rows(rows: list) -> list[dict]:
    if not rows:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UPLOADED_FILE_NO_HEADER"],
        )

    headers = [normalise_header(value) for value in rows[0]]
    email_index = header_column_index(headers, {"reciever_email", "receiver_email", "email", "to"})
    name_index = header_column_index(headers, {"reciever_name", "receiver_name", "name", "client_name"})

    if email_index is None:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_EMAIL_COLUMN_MISSING"],
        )

    recipients = []
    errors = []
    for row_number, row in enumerate(rows[1:], start=2):
        recipient, error = parse_bulk_recipient_row(row, row_number, email_index, name_index)
        if recipient:
            recipients.append(recipient)
        if error:
            errors.append(error)

    if errors:
        raise HTTPException(
            status_code=422,
            detail={
                "message": msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_RECIPIENTS_INVALID"],
                "errors": errors[:50],
                "error_count": len(errors),
            },
        )

    if not recipients:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["FILE_NO_RECIPIENT_ROWS"],
        )

    return recipients


def read_bulk_recipients(filename: str, content: bytes) -> list[dict]:
    """Parse CSV, XLSX or XLS and validate recipient rows."""
    if not content:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UPLOADED_FILE_EMPTY"],
        )
    rows = load_bulk_rows(Path(filename or "").suffix.lower(), content)
    return validate_bulk_rows(rows)


def deployment_point_status(dp: dict, evidence: list[dict]) -> str:
    point_path = (dp.get("path") or "").strip()
    if not point_path or not (dp.get("source") or "").strip():
        return "empty"
    matches = [item for item in evidence if point_path in item["file_source"]]
    if any(item["has_extraction"] for item in matches):
        return "evaluated"
    return "evidence_uploaded" if matches else "configured_no_evidence"


def framework_coverage_summary(sections: list[dict], evidence: list[dict]) -> tuple[list, int, int]:
    summaries = []
    total_controls = 0
    covered_controls = 0
    for section in sections:
        controls = []
        for control in section.get("controls", []):
            points = control.get("deployment_points", [])
            statuses = [deployment_point_status(point, evidence) for point in points]
            covered = "evaluated" in statuses
            total_controls += 1
            covered_controls += int(covered)
            controls.append(
                {
                    "control_id": control.get("id"),
                    "deployment_point_count": len(points),
                    "empty_slots": statuses.count("empty"),
                    "configured_no_evidence": statuses.count("configured_no_evidence"),
                    "evidence_uploaded": statuses.count("evidence_uploaded"),
                    "evaluated": statuses.count("evaluated"),
                    "covered": covered,
                }
            )
        summaries.append({"section_id": section.get("id"), "controls": controls})
    return summaries, total_controls, covered_controls


def machine_evidence_status(hostname: str, evidence: list[dict]) -> str:
    matches = [item for item in evidence if hostname in item["file_source"]]
    if any(item["has_extraction"] for item in matches):
        return "evaluated"
    if matches:
        return "evidence_uploaded"
    return "configured_no_evidence"


def matching_control_points(section: dict, control: dict, hostname: str, evidence: list[dict]) -> list[dict]:
    matches = []
    for point in control.get("deployment_points", []):
        if point.get("source") != "remote_agent" or point.get("path") != hostname:
            continue
        matches.append(
            {
                "section_id": section.get("id"),
                "control_id": control.get("id"),
                "deployment_point_id": point.get("id"),
                "requirement": point.get("name"),
                "status": machine_evidence_status(hostname, evidence),
            }
        )
    return matches


def matching_machine_controls(controls_data: dict, hostname: str, evidence: list[dict]) -> list[dict]:
    matching = []
    for section in controls_data.get("controls_data", []):
        for control in section.get("controls", []):
            matching.extend(matching_control_points(section, control, hostname, evidence))
    return matching


def machine_framework_summary(framework: dict, controls: list[dict]) -> dict | None:
    if not controls:
        return None
    evaluated_count = sum(control["status"] == "evaluated" for control in controls)
    return {
        "framework_id": framework["framework_id"],
        "framework_name": framework["framework_name"],
        "matched_controls_count": len(controls),
        "evaluated_count": evaluated_count,
        "machine_compliant": evaluated_count == len(controls),
        "controls": controls,
    }
