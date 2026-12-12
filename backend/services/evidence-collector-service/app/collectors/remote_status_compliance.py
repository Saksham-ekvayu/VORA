import os

from app.collectors.annex_a8_evaluator import evaluate_annex_a8, summarize


def _append_annex_a8_checks(payload: dict, checks: list[dict]) -> dict | None:
    if not payload.get("schema_version"):
        return None
    rows = payload.get("evidence_results") or evaluate_annex_a8(payload)
    for row in rows:
        if row["status"] == "unknown":
            continue
        checks.append(
            {
                "name": f"{row['control_id']} {row['check_name']}",
                "passed": row["status"] == "pass",
                "detail": {"expected": row["expected"], "actual": row["actual"]},
            }
        )
    return {
        **summarize(rows),
        "unknown_checks": [r["check_name"] for r in rows if r["status"] == "unknown"],
    }


def evaluate_compliance(payload: dict, evidence_status: dict | None = None) -> dict:
    """Evaluate baseline firewall/AV/patch checks and optional Annex A.8 checks."""
    firewall = payload.get("firewall") or []
    firewall_ok = bool(firewall) and all(p.get("enabled") for p in firewall)

    antivirus = payload.get("antivirus") or {}
    antivirus_ok = bool(antivirus.get("enabled")) and bool(antivirus.get("real_time_protection"))

    patch = payload.get("patch") or {}
    pending = patch.get("pending_update_count")
    max_pending = int(os.getenv("MAX_PENDING_UPDATES", "5"))
    patch_ok = pending is not None and pending <= max_pending

    has_extraction = bool(evidence_status and evidence_status.get("has_extraction"))
    checks = [
        {"name": "firewall_all_profiles_enabled", "passed": firewall_ok, "detail": firewall},
        {"name": "antivirus_active", "passed": antivirus_ok, "detail": antivirus},
        {
            "name": "patch_up_to_date",
            "passed": patch_ok,
            "detail": {"pending_update_count": pending, "max_allowed": max_pending},
        },
        {
            "name": "document_evidence_recorded",
            "passed": has_extraction,
            "detail": evidence_status
            or {"reason": "no deployment document / AI extraction found for this host yet"},
        },
    ]

    annex_a8 = _append_annex_a8_checks(payload, checks)
    failed = [c["name"] for c in checks if not c["passed"]]

    return {
        "compliant": not failed,
        "annex_a8": annex_a8,
        "checks": checks,
        "flag": {
            "raised": bool(failed),
            "message": (
                "This machine does not meet your organization's compliance framework." if failed else None
            ),
            "failed_checks": failed,
        },
    }
