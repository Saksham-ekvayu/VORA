"""Renders a remote-agent security-status payload as the evidence document the AI pipeline reads.

DeploymentFrameworkDocument.fileType (vora_shared.models.deployment_document, a shared model) only
accepts Literal["pdf","doc","docx"], so machine data goes in as a real PDF.

WHAT IS IN THAT PDF MATTERS, because of how the (separate, unchanged) AI services treat a deployment
document:

  * extract-controls-service asks an LLM to pull "controls" out of it, in the layout of a structured
    deployment document: a heading with an id and name, a "Description:" block and a "Deployment
    Points" list. Points that are written out explicitly are copied verbatim; where they are missing
    the LLM INVENTS five "best practice" ones. It also forces EXACTLY five points per control - fewer
    are padded with generic filler, more are cut.
  * compliance-agent-service then matches each framework deployment point against the extracted
    points: first by (control id, point id) - a hit there is "compliant" without looking at the text -
    then by embedding similarity (>= 80% compliant without any LLM), with an LLM only in between.

So the document is written in exactly that layout, with these rules:

  1. Every control block has exactly five points, all TRUE statements about this machine (the last
     block of an area is filled up with plain facts about the evidence), so nothing is invented or
     padded.
  2. Only checks that PASSED become points. A similarity match cannot tell "disk encryption is
     enabled" from "disk encryption is NOT enabled" and would mark both compliant; failures are
     already decided deterministically (annex_a8 / evidence_results), so they are summarised in one
     sentence and never phrased as a point.
  3. Control ids carry an "EP-" prefix. The extractor renumbers points DP-001.. by position, so the
     only way to stay out of the id-equality shortcut is for the control id never to equal a
     framework's ("A.8.1"); every match is then judged on the text.

Agents older than v0.2 (no schema_version) keep the previous plain JSON rendering.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import (  # nosemgrep: python.lang.security.use-defused-xml.use-defused-xml  # escaping only, no XML parsing
    escape,
)

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

BASE_DIR = Path(__file__).resolve().parents[4]
REMOTE_STATUS_PDF_DIR = BASE_DIR / "shared" / "uploads" / "remote-security-status-evidence"

POINTS_PER_CONTROL = 5  # the extractor enforces exactly this many

# ISO/IEC 27001:2022 Annex A control areas the agent reports on: title and a short purpose.
_AREAS: dict[str, tuple[str, str]] = {
    "A.8.1": ("user endpoint devices", "Information on user endpoint devices is protected."),
    "A.8.5": ("secure authentication", "Users and devices are authenticated securely."),
    "A.8.7": ("protection against malware", "The device is protected against malware."),
    "A.8.8": (
        "management of technical vulnerabilities",
        "Technical vulnerabilities are found and fixed in time.",
    ),
    "A.8.9": ("configuration management", "The device is configured securely and kept that way."),
    "A.8.15": ("logging", "Activity on the device is logged and the logs are retained."),
    "A.8.17": ("clock synchronization", "The device clock is synchronised with a trusted source."),
    "A.8.18": (
        "use of privileged utility programs",
        "Privileged utility programs are restricted and controlled.",
    ),
    "A.8.19": ("installation of software on operational systems", "Only approved software is installed."),
    "A.8.20": ("networks security", "The networks the device uses are secured."),
    "A.8.23": ("web filtering", "Access to external websites is filtered."),
}
_AREA_ORDER = list(_AREAS)


def _json(actual: Any) -> Any:
    try:
        return json.loads(actual) if isinstance(actual, str) else actual
    except ValueError:
        return None


def _statements() -> dict[str, Any]:
    """check name -> sentence for a PASSED check. Each is a self-contained statement of something
    that IS implemented, phrased like a deployment point so it matches framework requirements."""
    return {
        "Device enrolled in MDM": "The device is enrolled in mobile device management (MDM).",
        "Disk encryption enabled": "Full-disk encryption is enabled on all system volumes.",
        "OS automatic updates enabled": "Operating system automatic updates are enabled.",
        "Last patch installed recently": lambda r: (
            f"Operating system patches are applied regularly; the latest was installed on {r['actual']}."
        ),
        "No pending critical updates": "No critical security updates are pending on the device.",
        "Firewall enabled on all profiles": "The host firewall is enabled on all network profiles.",
        "Screen lock enabled": lambda r: (
            "Automatic screen lock is enforced"
            + (
                f" after {(_json(r['actual']) or {}).get('timeout_minutes')} minutes of inactivity."
                if (_json(r["actual"]) or {}).get("timeout_minutes")
                else "."
            )
        ),
        "Local administrator count": lambda r: (
            f"Local administrator rights are limited to {r['actual']} account(s)."
        ),
        "USB storage blocked": "Removable USB storage is blocked.",
        "Remote wipe supported": "Remote wipe of the device is supported.",
        "Minimum password length": lambda r: (
            f"A minimum password length of {r['actual']} characters is enforced."
        ),
        "Password complexity required": "Password complexity requirements are enforced.",
        "Account lockout threshold": lambda r: f"Accounts lock after {r['actual']} failed sign-in attempts.",
        "Idle lock timeout (minutes)": lambda r: (
            f"Sessions lock automatically after {r['actual']} minutes of inactivity."
        ),
        "MFA enrolled": "Multi-factor authentication is enrolled for the user.",
        "EDR / antivirus product present": lambda r: f"Anti-malware protection is installed ({r['actual']}).",
        "Real-time protection enabled": "Real-time malware protection is enabled.",
        "Tamper protection enabled": "Anti-malware tamper protection is enabled.",
        "Signatures updated recently": "Anti-malware signatures are kept up to date.",
        "Full scan run recently": "A full malware scan has been run recently.",
        "No unremediated detections (30d)": "All malware detections in the last 30 days were remediated.",
        "Vulnerability scan run recently": "The device was scanned for technical vulnerabilities recently.",
        "No findings past remediation SLA": "No known vulnerabilities are overdue for remediation.",
        "Baseline compliance score": lambda r: (
            f"The device meets its secure configuration baseline ({r['actual']}%)."
        ),
        "No failed baseline checks": "All secure-configuration baseline checks pass.",
        "Guest account disabled": "The built-in guest account is disabled.",
        "RDP disabled": "Remote desktop (RDP) is disabled.",
        "SSH disabled": "SSH remote access is disabled.",
        "TLS 1.0 disabled": "The obsolete TLS 1.0 protocol is disabled.",
        "TLS 1.1 disabled": "The obsolete TLS 1.1 protocol is disabled.",
        "TLS 1.2 enabled": "TLS 1.2 or newer is enabled.",
        "Clock within tolerance of NTP": "The system clock is synchronised with a trusted time source.",
        "Application allow-listing enforced": "Application allow-listing is enforced.",
        "Privileged tools restricted": "Privileged utility programs are restricted to authorised users.",
        "No unapproved software installed": "Only approved software is installed.",
        "No weak Wi-Fi security in use": "Wireless networks in use have strong security (WPA2 or WPA3).",
        "VPN / ZTNA active": "A VPN or zero-trust network connection is active.",
        "Web filtering enabled": "Web filtering is enabled.",
        "Web filtering policy applied": "A web filtering policy is applied to the device.",
        "Log retention (days)": lambda r: f"Security logs are retained for {r['actual']} days.",
        "No log source silent > 1h": "All log sources are actively reporting.",
    }


_STATEMENTS = _statements()


def _statement(row: dict) -> str:
    name = str(row.get("check_name") or "")
    for key, make in _STATEMENTS.items():
        if name == key or name.startswith(
            key + " "
        ):  # the baseline check's name carries the baseline in brackets
            return make(row) if callable(make) else make
    return f"{name} (verified: {row.get('actual')})."


def _facts(payload: dict) -> list[str]:
    """True, neutral statements about the evidence itself. They only ever fill a block up to five
    points, so the extractor has nothing to pad with."""
    raw_device = payload.get("device")
    device: dict[str, Any] = raw_device if isinstance(raw_device, dict) else {}
    raw_os = device.get("os")
    os_info: dict[str, Any] = raw_os if isinstance(raw_os, dict) else {}
    hostname = payload.get("hostname", "unknown")
    facts = [
        f"These results were collected automatically from the device {hostname} on {payload.get('collected_at', '')}.",
        (
            f"The collection was run by the monitoring agent {(payload.get('agent') or {}).get('name', 'vora-agent')} "
            f"version {(payload.get('agent') or {}).get('version', '')}."
        ),
        "The results are evaluated against ISO/IEC 27001:2022 Annex A.8 technology controls.",
        "Each result was read directly from the device's own configuration by the agent.",
        f"The device is identified as {device.get('device_id') or hostname}.",
    ]  # always at least five: a block with one real point still needs four of these to reach five
    os_name = " ".join(str(x) for x in (os_info.get("name"), os_info.get("version")) if x)
    if os_name:
        facts.append(f"The device runs {os_name}.")
    make = " ".join(str(x) for x in (device.get("manufacturer"), device.get("model")) if x)
    if make:
        facts.append(f"The device hardware is {make}.")
    return facts


def _build_area_blocks(area: str, statements: list[str], facts: list[str]) -> list[dict]:
    title, purpose = _AREAS[area]
    groups = [statements[i : i + POINTS_PER_CONTROL] for i in range(0, len(statements), POINTS_PER_CONTROL)]
    multi = len(groups) > 1
    blocks: list[dict] = []
    for number, group in enumerate(groups, start=1):
        fill = [f for f in facts if f not in group]
        points = (group + fill)[:POINTS_PER_CONTROL]
        blocks.append(
            {
                "id": f"EP-{area}" + (f"-{number}" if multi else ""),
                "name": title + (f" (part {number})" if multi else ""),
                "description": purpose,
                "points": points,
            }
        )
    return blocks


def build_evidence_blocks(payload: dict) -> list[dict]:
    """Group passed checks into controls of 5 deployment points each, one per Annex A.8 area.
    Pure function (no PDF), so the structure can be tested on its own."""
    rows = payload.get("evidence_results") or []
    by_area: dict[str, list[str]] = {}
    for row in rows:
        if row.get("status") == "pass":
            by_area.setdefault(str(row.get("control_id")), []).append(_statement(row))

    facts = _facts(payload)
    blocks: list[dict] = []
    for area in _AREA_ORDER:
        statements = by_area.get(area)
        if statements:
            blocks.extend(_build_area_blocks(area, statements, facts))
    return blocks


def _summary_sentence(payload: dict) -> str:
    rows = payload.get("evidence_results") or []
    passed = sum(1 for r in rows if r.get("status") == "pass")
    failed = sum(1 for r in rows if r.get("status") == "fail")
    unknown = sum(1 for r in rows if r.get("status") == "unknown")
    return (
        f"Automated result for this device: {passed} checks passed, {failed} failed and {unknown} could not be "
        "read. Only the checks that passed are listed below as implemented deployment points."
    )


def _para(text: str, style) -> Paragraph:
    return Paragraph(escape(text), style)


def _render_structured(payload: dict, story: list, styles) -> None:
    hostname = payload.get("hostname", "unknown")
    story.extend(
        [
            _para(f"Endpoint security evidence - {hostname}", styles["Title"]),
            _para(f"Collected at: {payload.get('collected_at', '')}", styles["Normal"]),
            _para(_summary_sentence(payload), styles["Normal"]),
            Spacer(1, 6 * mm),
            _para("Endpoint security (ISO/IEC 27001:2022 Annex A.8)", styles["Heading1"]),
        ]
    )

    for block in build_evidence_blocks(payload):
        story.extend(
            [
                _para(f"{block['id']} - {block['name']}", styles["Heading2"]),
                _para(f"Description: {block['description']}", styles["Normal"]),
                _para("Deployment Points", styles["Heading3"]),
                *[
                    _para(f"{number}. DP-{number:03d}: {point}", styles["Normal"])
                    for number, point in enumerate(block["points"], start=1)
                ],
                Spacer(1, 4 * mm),
            ]
        )


def render_status_pdf(payload: dict) -> str:
    hostname = payload.get("hostname", "unknown")
    host_dir = REMOTE_STATUS_PDF_DIR / hostname
    host_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    pdf_path = host_dir / f"{timestamp}.pdf"

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
    story: list = []

    if payload.get("schema_version") and payload.get("evidence_results"):
        _render_structured(payload, story, styles)
    else:  # an older agent: no per-check results to structure, keep the plain rendering
        story += [
            Paragraph(f"Remote Security Status &ndash; {escape(str(hostname))}", styles["Title"]),
            Paragraph(f"Collected at: {escape(str(payload.get('collected_at', '')))}", styles["Normal"]),
            Spacer(1, 8 * mm),
            Preformatted(json.dumps(payload, indent=2), styles["Code"]),
        ]
    doc.build(story)

    return str(pdf_path)
