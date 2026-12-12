"""ISO/IEC 27001:2022 Annex A.8 evaluation of a remote-agent status payload.

The agent only REPORTS raw facts about the machine. Everything that is a
judgement - is it approved, is it breached, did it pass - is decided here, on
the server, so a client can't mark its own homework:

  enrich_payload()      adds what an endpoint can't know: per-software `approved`
                        flags (A.8.19), SLA due/breached on vulnerability findings
                        (A.8.8) and the authoritative `evidence_results` list.
  evaluate_annex_a8()   one pass/fail/unknown row per check; also feeds
                        remote_status_compliance.evaluate_compliance.

Status meanings: "pass", "fail", or "unknown" when the agent could not read the
value (not admin/SYSTEM, feature absent). Unknown is reported but never counted
as a failure.

Thresholds live in POLICY below - they are organisation policy, not facts, so
review them. Any can be overridden with an env var A8_<KEY upper-cased>.
"""

import fnmatch
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Policy (organisation-specific - review these)
# ---------------------------------------------------------------------------
POLICY: dict[str, Any] = {
    "min_password_length": 14,
    "require_password_complexity": True,
    "max_lockout_threshold": 10,  # 1..N bad attempts; 0 (never lock) fails
    "max_idle_lock_minutes": 15,
    "max_screen_lock_minutes": 15,
    "max_patch_age_days": 30,
    "max_signature_age_days": 3,
    "max_full_scan_age_days": 14,
    "max_vuln_scan_age_days": 7,
    "max_local_admins": 3,
    "min_cis_score_percent": 90.0,
    "min_log_retention_days": 180,
    # Remediation SLA (days) by finding severity - used to compute sla_due_utc
    "sla_days_critical": 7,
    "sla_days_high": 30,
    "sla_days_medium": 90,
    "sla_days_low": 180,
}

for _key, _default in list(POLICY.items()):
    _env = os.getenv(f"A8_{_key.upper()}")
    if _env is not None:
        if isinstance(_default, bool):
            POLICY[_key] = _env.strip().lower() in ("1", "true", "yes")
        else:
            POLICY[_key] = type(_default)(_env)

# Wi-Fi security values that are NOT acceptable (matched case-insensitively)
_WEAK_WIFI = ("open", "none", "wep", "wpa-personal", "wpa-psk", "wpa ")

APPROVED_SOFTWARE_FILE = Path(
    os.getenv("APPROVED_SOFTWARE_FILE", Path(__file__).resolve().parents[2] / "approved_software.json")
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _get(data: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _parse_dt(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        try:
            parsed = datetime.strptime(value.strip()[:10], "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _age_days(value: Any, now: datetime) -> float | None:
    parsed = _parse_dt(value)
    return None if parsed is None else (now - parsed).total_seconds() / 86400


def _fmt(value: Any) -> str:
    if value is None:
        return "not reported"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"))[:300]
    return str(value)


# ---------------------------------------------------------------------------
# approved software (A.8.19)
# ---------------------------------------------------------------------------
def load_approved_software() -> list[dict] | None:
    """Approved-software policy: {"approved": [{"name": "Google Chrome*", "publisher": "Google*"}, ...]}.

    `name` / `publisher` are case-insensitive fnmatch patterns; an entry may
    give either or both (both must match). Returns None when the file is
    missing or the list is empty - approval is then UNKNOWN rather than
    marking every installed package unapproved.
    """
    try:
        data = json.loads(APPROVED_SOFTWARE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entries = [
        e
        for e in (data.get("approved") or [])
        if isinstance(e, dict) and (e.get("name") or e.get("publisher"))
    ]
    return entries or None


def _is_approved(item: dict, approved: list[dict]) -> bool:
    name = (item.get("name") or "").lower()
    publisher = (item.get("publisher") or "").lower()
    for entry in approved:
        if entry.get("name") and not fnmatch.fnmatch(name, entry["name"].lower()):
            continue
        if entry.get("publisher") and not fnmatch.fnmatch(publisher, entry["publisher"].lower()):
            continue
        return True
    return False


# ---------------------------------------------------------------------------
# enrichment
# ---------------------------------------------------------------------------
def _enrich_software(payload: dict) -> None:
    software = _get(payload, "software", "software") or []
    approved = load_approved_software()

    items = []
    unapproved = 0
    for sw in software:
        flag = None if approved is None else _is_approved(sw, approved)
        if flag is False:
            unapproved += 1
        items.append({**sw, "approved": flag})

    payload["controls"]["A.8.19_installed_software"] = {
        "software": items,
        "unapproved_count": None if approved is None else unapproved,
    }


def _enrich_vulnerabilities(payload: dict, now: datetime) -> None:
    vulns = _get(payload, "controls", "A.8.8_vulnerabilities")
    if not isinstance(vulns, dict):
        return
    for finding in vulns.get("findings") or []:
        detected = _parse_dt(finding.get("detected_utc"))
        days = POLICY.get(f"sla_days_{str(finding.get('severity') or '').lower()}")
        if detected is None or days is None:
            finding.setdefault("sla_due_utc", None)
            finding.setdefault("sla_breached", None)
            continue
        due = detected + timedelta(days=int(days))
        finding["sla_due_utc"] = due.strftime("%Y-%m-%dT%H:%M:%SZ")
        finding["sla_breached"] = now > due


def enrich_payload(payload: dict, now: datetime | None = None) -> dict:
    """Returns a NEW payload with server-computed fields; the input is untouched."""
    now = now or datetime.now(UTC)
    result = json.loads(json.dumps(payload, default=str))  # cheap deep copy

    # Only agents that report ISO evidence get enriched; old agents pass through.
    if result.get("schema_version"):
        if not isinstance(result.get("controls"), dict):
            result["controls"] = {}
        _enrich_software(result)
        _enrich_vulnerabilities(result, now)
        result["evidence_results"] = evaluate_annex_a8(result, now)

    return result


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------
class _CheckRecorder:
    def __init__(self, device_id: Any, collected: str, now: datetime) -> None:
        self.device_id = device_id
        self.collected = collected
        self.now = now
        self.rows: list[dict] = []

    def add(self, control_id: str, name: str, expected: str, actual: Any, ok: bool | None) -> None:
        if ok is None:
            status = "unknown"
        elif ok:
            status = "pass"
        else:
            status = "fail"
        self.rows.append(
            {
                "device_id": self.device_id,
                "control_id": control_id,
                "check_name": name,
                "expected": expected,
                "actual": _fmt(actual),
                "status": status,
                "collected_at_utc": self.collected,
            }
        )

    def eq(self, control: str, name: str, value: Any, expected: Any = True) -> None:
        self.add(control, name, _fmt(expected), value, None if value is None else value == expected)

    def le(self, control: str, name: str, value: Any, limit: int, minimum: int | None = None) -> None:
        ok = None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            ok = value <= limit and (minimum is None or value >= minimum)
        rng = f"<= {limit}" if minimum is None else f"{minimum}..{limit}"
        self.add(control, name, rng, value, ok)

    def ge(self, control: str, name: str, value: Any, limit: int) -> None:
        ok = None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            ok = value >= limit
        self.add(control, name, f">= {limit}", value, ok)

    def fresh(self, control: str, name: str, ts: Any, max_days: int) -> None:
        age = _age_days(ts, self.now)
        self.add(
            control,
            name,
            f"within {max_days} days",
            ts if ts else None,
            None if age is None else age <= max_days,
        )


def _eval_disk_encryption(rec: _CheckRecorder, ep: dict) -> None:
    de = ep.get("disk_encryption") or {}
    vols = de.get("volumes") or []
    enc = de.get("enabled")
    if enc is True and vols and not all(v.get("encrypted") for v in vols):
        enc = False
    rec.add(
        "A.8.1",
        "Disk encryption enabled",
        "true (all volumes)",
        {"enabled": de.get("enabled"), "volumes": vols},
        enc,
    )


def _eval_screen_lock(rec: _CheckRecorder, ep: dict) -> None:
    sl = ep.get("screen_lock") or {}
    sl_ok = None
    if sl.get("enabled") is False:
        sl_ok = False
    elif sl.get("enabled") is True:
        t = sl.get("timeout_minutes")
        sl_ok = None if t is None else t <= POLICY["max_screen_lock_minutes"]
    rec.add("A.8.1", "Screen lock enabled", f"enabled, <= {POLICY['max_screen_lock_minutes']} min", sl, sl_ok)


def _eval_endpoint(rec: _CheckRecorder, ep: dict) -> None:
    _eval_disk_encryption(rec, ep)
    rec.eq("A.8.1", "OS automatic updates enabled", ep.get("os_auto_update_enabled"))
    rec.fresh(
        "A.8.1", "Last patch installed recently", ep.get("last_patch_date"), POLICY["max_patch_age_days"]
    )
    pending = ep.get("pending_updates")
    if pending is not None:
        critical = [u for u in pending if str(u.get("severity") or "").lower() == "critical"]
        rec.add("A.8.1", "No pending critical updates", "0", len(critical), len(critical) == 0)
    fw = ep.get("firewall") or {}
    fw_vals = [fw.get(k) for k in ("domain", "private", "public")]
    rec.add(
        "A.8.1",
        "Firewall enabled on all profiles",
        "true,true,true",
        fw,
        None if any(v is None for v in fw_vals) else all(fw_vals),
    )
    _eval_screen_lock(rec, ep)
    admins = ep.get("local_admins")
    rec.le(
        "A.8.1",
        "Local administrator count",
        None if admins is None else len(admins),
        POLICY["max_local_admins"],
    )
    rec.eq("A.8.1", "USB storage blocked", _get(ep, "usb_storage", "blocked"))
    rec.eq("A.8.1", "Remote wipe supported", ep.get("remote_wipe_supported"))


def _eval_authentication(rec: _CheckRecorder, au: dict) -> None:
    pp = au.get("password_policy") or {}
    rec.ge("A.8.5", "Minimum password length", pp.get("min_length"), POLICY["min_password_length"])
    if POLICY["require_password_complexity"]:
        rec.eq("A.8.5", "Password complexity required", pp.get("complexity_required"))
    rec.le(
        "A.8.5",
        "Account lockout threshold",
        pp.get("lockout_threshold"),
        POLICY["max_lockout_threshold"],
        minimum=1,
    )
    rec.le(
        "A.8.5",
        "Idle lock timeout (minutes)",
        au.get("idle_lock_minutes"),
        POLICY["max_idle_lock_minutes"],
        minimum=1,
    )
    rec.eq("A.8.5", "MFA enrolled", au.get("mfa_enrolled"))


def _eval_malware(rec: _CheckRecorder, mw: dict) -> None:
    rec.add(
        "A.8.7",
        "EDR / antivirus product present",
        "a product name",
        mw.get("edr_product"),
        bool(mw.get("edr_product")),
    )
    rec.eq("A.8.7", "Real-time protection enabled", mw.get("realtime_protection"))
    rec.eq("A.8.7", "Tamper protection enabled", mw.get("tamper_protection"))
    rec.fresh(
        "A.8.7",
        "Signatures updated recently",
        mw.get("signatures_last_updated_utc"),
        POLICY["max_signature_age_days"],
    )
    rec.fresh(
        "A.8.7", "Full scan run recently", mw.get("last_full_scan_utc"), POLICY["max_full_scan_age_days"]
    )
    detections = mw.get("detections_last_30d")
    if detections is not None:
        bad = [
            d
            for d in detections
            if str(d.get("action") or "").lower() in ("", "none", "not_remediated", "allowed", "unknown")
        ]
        rec.add("A.8.7", "No unremediated detections (30d)", "0", len(bad), len(bad) == 0)


def _eval_vulnerabilities(rec: _CheckRecorder, vu: dict) -> None:
    rec.fresh(
        "A.8.8",
        "Vulnerability scan run recently",
        vu.get("scan_time_utc"),
        POLICY["max_vuln_scan_age_days"],
    )
    findings = vu.get("findings")
    if findings is not None:
        breached = [f for f in findings if f.get("sla_breached") is True]
        rec.add("A.8.8", "No findings past remediation SLA", "0", len(breached), len(breached) == 0)


def _eval_configuration(rec: _CheckRecorder, cf: dict) -> None:
    rec.ge(
        "A.8.9",
        f"Baseline compliance score ({cf.get('baseline') or 'baseline'})",
        cf.get("compliance_score_percent"),
        POLICY["min_cis_score_percent"],
    )
    failed = [c.get("check_id") for c in (cf.get("checks") or []) if c.get("status") == "fail"]
    if cf.get("checks") is not None:
        rec.add("A.8.9", "No failed baseline checks", "none", failed or "none", len(failed) == 0)
    rec.eq("A.8.9", "Guest account disabled", cf.get("guest_account_disabled"))
    rec.eq("A.8.9", "RDP disabled", cf.get("rdp_enabled"), expected=False)
    rec.eq("A.8.9", "SSH disabled", cf.get("ssh_enabled"), expected=False)
    tls = cf.get("tls") or {}
    rec.eq("A.8.9", "TLS 1.0 disabled", tls.get("tls10_enabled"), expected=False)
    rec.eq("A.8.9", "TLS 1.1 disabled", tls.get("tls11_enabled"), expected=False)
    rec.eq("A.8.9", "TLS 1.2 enabled", tls.get("tls12_enabled"))


def _eval_network_and_web(rec: _CheckRecorder, controls: dict) -> None:
    nw = controls.get("A.8.20_network")
    if isinstance(nw, dict):
        wifi = [
            str(i.get("wifi_security") or "") for i in (nw.get("interfaces") or []) if i.get("wifi_security")
        ]
        weak = [w for w in wifi if w.lower().startswith(_WEAK_WIFI) or w.lower() in _WEAK_WIFI]
        rec.add("A.8.20", "No weak Wi-Fi security in use", "WPA2/WPA3", wifi or "no Wi-Fi", len(weak) == 0)
        rec.eq("A.8.20", "VPN / ZTNA active", nw.get("vpn_or_ztna_active"))

    wf = controls.get("A.8.23_web_filtering")
    if isinstance(wf, dict):
        rec.eq("A.8.23", "Web filtering enabled", wf.get("enabled"))
        rec.eq("A.8.23", "Web filtering policy applied", wf.get("policy_applied"))


def _eval_clock_and_utilities(rec: _CheckRecorder, controls: dict) -> None:
    ck = controls.get("A.8.17_clock_sync")
    if isinstance(ck, dict):
        rec.eq("A.8.17", "Clock within tolerance of NTP", ck.get("within_tolerance"))

    pu = controls.get("A.8.18_privileged_utilities")
    if isinstance(pu, dict):
        rec.eq("A.8.18", "Application allow-listing enforced", pu.get("allowlisting_enforced"))
        tools = pu.get("privileged_tools_present")
        if tools is not None:
            open_tools = [t.get("name") for t in tools if t.get("restricted") is not True]
            rec.add(
                "A.8.18",
                "Privileged tools restricted",
                "all restricted",
                open_tools or "all restricted",
                len(open_tools) == 0,
            )

    sw = controls.get("A.8.19_installed_software")
    if isinstance(sw, dict):
        n = sw.get("unapproved_count")
        rec.add("A.8.19", "No unapproved software installed", "0", n, None if n is None else n == 0)


def _eval_logging(rec: _CheckRecorder, logs: dict) -> None:
    rec.ge("A.8.15", "Log retention (days)", logs.get("retention_days"), POLICY["min_log_retention_days"])
    health = logs.get("log_source_health")
    if health is not None:
        silent = [h.get("source") for h in health if h.get("silent_over_1h") is True]
        rec.add("A.8.15", "No log source silent > 1h", "none", silent or "none", len(silent) == 0)


_CONTROL_EVALUATORS = (
    ("A.8.1_endpoint", _eval_endpoint),
    ("A.8.5_authentication", _eval_authentication),
    ("A.8.7_malware", _eval_malware),
    ("A.8.8_vulnerabilities", _eval_vulnerabilities),
    ("A.8.9_configuration", _eval_configuration),
)


def evaluate_annex_a8(payload: dict, now: datetime | None = None) -> list[dict]:
    """One evidence row per check. Rows for sections the agent didn't send at all
    are omitted; rows for sections it sent but couldn't read are 'unknown'."""
    now = now or datetime.now(UTC)
    controls = payload.get("controls") or {}
    device_id = _get(payload, "device", "device_id") or payload.get("hostname")
    collected = payload.get("collected_at") or now.strftime("%Y-%m-%dT%H:%M:%SZ")
    rec = _CheckRecorder(device_id, collected, now)

    dev = payload.get("device")
    if isinstance(dev, dict):
        rec.eq("A.8.1", "Device enrolled in MDM", dev.get("mdm_enrolled"))

    for key, evaluator in _CONTROL_EVALUATORS:
        section = controls.get(key)
        if isinstance(section, dict):
            evaluator(rec, section)

    _eval_clock_and_utilities(rec, controls)
    _eval_network_and_web(rec, controls)

    logs = payload.get("logs")
    if isinstance(logs, dict):
        _eval_logging(rec, logs)

    return rec.rows


def summarize(rows: list[dict]) -> dict:
    passed = sum(1 for r in rows if r["status"] == "pass")
    failed = sum(1 for r in rows if r["status"] == "fail")
    unknown = sum(1 for r in rows if r["status"] == "unknown")
    scored = passed + failed
    return {
        "checks": len(rows),
        "passed": passed,
        "failed": failed,
        "unknown": unknown,
        "score_percent": round(passed / scored * 100, 1) if scored else None,
    }
