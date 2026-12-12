"""Human-readable run report for the live logs (GET /evidence-collector/live-logs).

Every scheduler run writes a step-by-step block that technical and
non-technical readers can follow, showing all processing done in the run:

    [1/5] DOCUMENT FETCH -> [2/5] DOCUMENT STATUS -> [3/5] EXTRACTION
    -> [4/5] EXTRACTION COMPLETED -> [5/5] COMPLIANCE EVALUATION

Extraction and compliance evaluation run in the background in other services,
so a block shows where every document stands at that moment; the next run
shows the progress. When nothing changed since the previous block, a single
"no changes" line is written instead of repeating the whole block every run
(after a restart the first run always writes the full block).
Technical details (ids, raw responses, stack traces) stay in the service log.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.utils.live_logs import add_live_log

LINE = "=" * 60
SEP = "-" * 60

EXTRACTION_TEXT = {
    "done": "✓ extraction completed",
    "in_progress": "→ extraction in progress",
    "not_started": "→ waiting for extraction",
    "failed": "✗ extraction failed (retried automatically)",
}

# framework id -> signature of the last reported state
_last_reported: dict[str, tuple] = {}
# one-off notices already shown (e.g. "no LIVE framework")
_notices_shown: set[str] = set()


@dataclass
class FrameworkRun:
    """What happened to the collected files of one framework in one run."""

    location: str = ""  # common folder of the fetched files
    sources: list[str] = field(default_factory=list)  # "local: 9 files"
    source_errors: list[str] = field(default_factory=list)
    fetched: int = 0
    existing: list[str] = field(default_factory=list)
    new: list[str] = field(default_factory=list)
    converted: dict[str, str] = field(default_factory=dict)  # file -> how it was converted
    skipped: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def notice(message: str) -> None:
    """Show a one-line notice once, not on every run."""
    if message not in _notices_shown:
        _notices_shown.add(message)
        add_live_log(f"{_now()}  {message}")


def _build_fetch_lines(version: str, run: FrameworkRun) -> list[str]:
    lines = [LINE, "DOCUMENT PROCESSING STARTED", f"Version   : v{version}"]
    if run.location:
        lines.append(f"Location  : {run.location}")
    lines += [
        f"Time      : {_now()}",
        LINE,
        "",
        "[1/5] DOCUMENT FETCH",
        "→ Checking configured document locations...",
    ]
    lines += [f"✓ Fetched from {s}" for s in run.sources]
    lines += [f"✗ Could not read {e}" for e in run.source_errors]
    lines += [
        "",
        f"✓ Total documents fetched  : {run.fetched}",
        f"✓ New documents            : {len(run.new)}",
        f"✓ Existing documents       : {len(run.existing)}",
    ]
    if run.skipped:
        lines.append(f"• Skipped documents        : {len(run.skipped)}")
    if run.failed:
        lines.append(f"✗ Failed documents         : {len(run.failed)}")
    return lines


def _build_status_lines(run: FrameworkRun) -> list[str]:
    lines = ["", SEP, "[2/5] DOCUMENT STATUS"]
    if run.existing:
        lines.append(f"✓ {len(run.existing)} existing documents already processed earlier:")
        lines += [f"    - {name}" for name in run.existing]
    if run.new:
        lines.append(f"✓ {len(run.new)} new documents detected and processed:")
        for name in run.new:
            lines.append(f"    - {name}")
            if name in run.converted:
                lines.append(f"        ✓ {run.converted[name]}")
            lines.extend(["        ✓ saved as deployment document", "        ✓ sent for AI extraction"])
    else:
        lines.append("✓ No new documents")
    if run.skipped:
        lines.append(f"• {len(run.skipped)} documents skipped (no readable text):")
        lines += [f"    - {s}" for s in run.skipped]
    if run.failed:
        lines.append(f"✗ {len(run.failed)} documents could not be processed (retried on the next run):")
        lines += [f"    - {f}" for f in run.failed]
    return lines


def _build_extraction_lines(
    files: list[dict], extraction: dict, documents: int, extraction_pending: int, extraction_complete: bool
) -> list[str]:
    lines = ["", SEP, "[3/5] EXTRACTION", "→ Checking extraction status...", ""]
    lines += [f"    - {f['name']:<40} {EXTRACTION_TEXT[f['extraction']]}" for f in files]
    lines += ["", f"✓ Extraction completed   : {extraction['done']} documents"]
    if extraction_pending:
        lines.extend(
            [
                f"→ Extraction in progress : {extraction_pending} documents",
                "  Please wait for extraction to complete.",
            ]
        )
    if extraction["failed"]:
        lines.append(f"✗ Extraction failed      : {extraction['failed']} documents (retried automatically)")
    lines += ["", SEP, "[4/5] EXTRACTION COMPLETED"]
    if extraction_complete:
        lines += [
            "✓ Extraction completed successfully",
            f"✓ Total documents ready for compliance evaluation : {documents}",
        ]
    else:
        lines.append(f"→ Waiting for extraction of {documents - extraction['done']} of {documents} documents")
    return lines


def _build_compliance_lines(
    files: list[dict], compliance: dict, documents: int, extraction_complete: bool, compliance_complete: bool
) -> list[str]:
    lines = ["", SEP, "[5/5] COMPLIANCE EVALUATION"]
    if not extraction_complete:
        lines.append("→ Starts automatically when extraction is completed")
        return lines

    lines += [
        "→ Compliance Service started",
        "→ Deployment Points are being evaluated",
        "→ Agent is evaluating documents for:",
        "   • COMPLIANT",
        "   • NOT-COMPLIANT",
        "",
    ]
    lines += [
        f"    - {f['name']:<40} {'✓ evaluated' if f['evaluated'] else '→ evaluation in progress'}"
        for f in files
    ]
    lines.append("")
    if compliance_complete:
        lines += [
            "✓ Compliance evaluation completed",
            f"✓ Final compliance results generated ({compliance['evaluated']}/{documents} documents)",
        ]
    else:
        lines.append(
            f"→ Compliance evaluation in progress... ({compliance['evaluated']}/{documents} documents evaluated)"
        )
    if compliance["last_run"]:
        lines.append(f"✓ Last evaluated : {_fmt(compliance['last_run'])}")
    return lines


def report(framework: dict, run: FrameworkRun, status: dict) -> None:
    version = framework["package_version"]
    files = status["files"]
    extraction = status["extraction"]
    compliance = status["compliance"]
    documents = status["documents"]

    extraction_pending = extraction["in_progress"] + extraction["not_started"]
    extraction_complete = documents > 0 and extraction_pending == 0 and extraction["failed"] == 0
    compliance_complete = extraction_complete and compliance["evaluated"] >= documents

    signature = (
        tuple(run.sources),
        tuple(run.source_errors),
        tuple(run.new),
        tuple(run.skipped),
        tuple(run.failed),
        tuple((f["name"], f["extraction"], f["evaluated"]) for f in files),
        compliance["last_run"],
    )
    key = framework["framework_id"]
    if _last_reported.get(key) == signature:
        state = "complete" if compliance_complete else "in progress"
        where = f"{run.location} " if run.location else ""
        add_live_log(
            f"{_now()}  {where}v{version}: no changes since last check ({documents} documents, processing {state})"
        )
        return
    _last_reported[key] = signature

    lines = [
        *_build_fetch_lines(version, run),
        *_build_status_lines(run),
        *_build_extraction_lines(files, extraction, documents, extraction_pending, extraction_complete),
        *_build_compliance_lines(files, compliance, documents, extraction_complete, compliance_complete),
    ]
    if run.failed or run.source_errors or extraction["failed"]:
        final = "ATTENTION NEEDED"
    else:
        final = "SUCCESS" if compliance_complete else "IN PROGRESS"
    lines += [
        "",
        LINE,
        "DOCUMENT PROCESSING COMPLETED" if final == "SUCCESS" else "DOCUMENT PROCESSING STATUS",
        f"Documents : {documents}",
        f"Status    : {final}",
        LINE,
    ]
    for line in lines:
        add_live_log(line)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def _fmt(when: datetime | None) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC") if when else "-"
