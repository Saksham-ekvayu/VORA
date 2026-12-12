import asyncio
import logging
import posixpath

from sqlalchemy.exc import SQLAlchemyError
from vora_shared.database import session_scope

from app.collectors.collector_manager import collect_files
from app.collectors.file_converter import prepare_for_extraction
from app.db.queries import (
    get_deployment_document_by_hash,
    get_framework_merge,
    get_framework_pipeline_status,
    get_live_frameworks,
    get_pending_or_failed_extractions,
    get_tenant_evidence_collector_access,
    is_processed,
    mark_processed,
    save_deployment_document,
    update_document_ai_extraction,
)
from app.pipeline.helpers import count_deployment_points, extract_deployment_points, group_paths_by_source
from app.services.ai_extractor import trigger_ai_extraction, trigger_evaluation
from app.services.downloader import download_file
from app.utils import run_report

logger = logging.getLogger(__name__)

# Live logs (GET /evidence-collector/live-logs) get only the readable run report
# from app.utils.run_report; the technical details below go to the service log.

_stuck_extraction_logged: set[str] = set()

# Outcomes of process_collected_file
EXISTING = "existing"  # already processed in an earlier run
NEW = "new"  # saved and sent for AI extraction in this run
SKIPPED = "skipped"  # no readable text (binary), not sent for extraction
FAILED = "failed"  # could not be saved / sent; retried on the next run


async def find_deployment_bindings(db, source: str, path: str) -> list[dict]:
    """
    Same lookup the scheduler uses (LIVE frameworks -> merge document ->
    deployment points), but for a single (source, path) pair instead of
    processing every configured path. Returns one entry per LIVE framework that has a
    matching point - the framework plus the matched point's section / control /
    deployment-point ids. The scheduler evaluates every LIVE framework, so a pushed
    machine must reach all of them, not just the first. (The same hostname can exist in
    several organisations; picking the right one is endpoint_store.select_bindings' job.)
    """
    bindings: list[dict] = []

    for framework in await get_live_frameworks(db):
        merge_id = framework.get("merge_document")
        if not merge_id:
            continue

        merge_data = await get_framework_merge(db, merge_id)
        if not merge_data:
            continue

        for dp in extract_deployment_points(merge_data["controls"]):
            if dp["source"] == source and dp["path"] == path:
                bindings.append(
                    {
                        "framework": framework,
                        "section_id": dp["section_id"],
                        "control_id": dp["control_id"],
                        "dp_id": dp["dp_id"],
                    }
                )
                break  # one binding per framework is enough; the evidence covers the whole machine

    return bindings


async def find_deployment_binding(db, source: str, path: str) -> dict | None:
    """First match of find_deployment_bindings, or None."""
    bindings = await find_deployment_bindings(db, source, path)
    return bindings[0] if bindings else None


async def find_framework_for_deployment_point(db, source: str, path: str) -> dict | None:
    """
    Framework-only view of find_deployment_binding. Used by the push-ingest
    endpoint to find which framework a given machine's hostname is configured
    under, so a pushed status goes through the exact same
    save_deployment_document -> trigger_ai_extraction path as scheduler-pulled files.
    """
    binding = await find_deployment_binding(db, source, path)
    return binding["framework"] if binding else None


async def process_collected_file(db, framework: dict, f: dict) -> tuple[str, str]:
    """
    Save one collected file as a deployment document and send it for AI
    extraction/compliance evaluation. This is the single place that logic
    lives - both the scheduler's per-source pipeline and the push-ingest
    endpoint (for agent-pushed remote status) call this, so a file/status
    is always evaluated the same way regardless of how it arrived.

    Returns (outcome, note): outcome is EXISTING, NEW, SKIPPED or FAILED,
    note says why (skipped/failed) or how the file was converted to text.
    """
    path = f["file_path"]

    if await is_processed(db, path, framework["framework_id"]):
        return EXISTING, ""

    try:
        logger.info("Processing: %s", path)

        if path.startswith("s3://"):
            local_path = await asyncio.to_thread(download_file, path)
        else:
            local_path = path

        saved_path = f.get("saved_path") or local_path

        # Any format: files the AI extraction can't read directly (.log, .pptx,
        # .doc, images, ...) are converted to text; binaries without text are
        # skipped and marked processed so they are not retried every run.
        extract_path, note = await asyncio.to_thread(prepare_for_extraction, saved_path)
        if extract_path is None:
            logger.info("Skipped %s: %s", path, note)
            await mark_processed(db, path, framework["framework_id"])
            return SKIPPED, note
        if note:
            logger.info("%s: %s", path, note)
        saved_path = extract_path

        try:
            deployment_document, extraction_status = await save_deployment_document(
                db=db,
                framework=framework,
                file_path=saved_path,
                file_source=path,
                uploaded_by="system-pipeline",
            )
            document_id = deployment_document.id
            logger.info("Deployment document id: %s", document_id)
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as e:
            logger.exception("Failed to save deployment document")
            return FAILED, f"could not save document: {e}"

        try:
            if extraction_status == "pending":
                ai_response = await asyncio.to_thread(trigger_ai_extraction, document_id)
                logger.info("AI Extraction Response: %s", ai_response)
            elif extraction_status == "extracted":
                eval_response = await asyncio.to_thread(trigger_evaluation, document_id)
                logger.info("AI Evaluation Response: %s", eval_response)
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as e:
            logger.exception("AI extraction or evaluation failed")
            return FAILED, f"could not start AI extraction or evaluation: {e}"

        await mark_processed(db, path, framework["framework_id"])
        return NEW, note or ""

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as e:
        logger.exception("Error processing %s", path)
        return FAILED, str(e)


async def run_pipeline(framework_id: str | None = None, *, retry_extractions: bool = True):
    await _run_pipeline(framework_id=framework_id)
    if retry_extractions:
        await _retry_pending_or_failed_extractions(framework_id=framework_id)


async def _retry_single_extraction(db, item: dict, framework_id: str | None = None) -> None:
    file_hash = item["file_hash"]
    file_name = item.get("original_file_name") or file_hash
    status = item["status"]

    deployment_document = await get_deployment_document_by_hash(db, file_hash)
    if not deployment_document:
        logger.info("No matching deployment_document found for hash of '%s', skipping", file_name)
        return
    if framework_id is not None and str(deployment_document.deploymentFrameworkId) != str(framework_id):
        return

    if file_hash not in _stuck_extraction_logged:
        logger.info("File '%s' is still '%s', retrying AI extraction", file_name, status)
        _stuck_extraction_logged.add(file_hash)

    document_id = deployment_document.id
    try:
        ai_response = await asyncio.to_thread(trigger_ai_extraction, document_id)
        logger.info("Retry AI Extraction Response for '%s': %s", file_name, ai_response)
        extraction_id = (ai_response or {}).get("data", {}).get("extraction_id")
        if extraction_id:
            await update_document_ai_extraction(db, document_id, extraction_id)
            logger.info("Stored AI extraction id on document: %s", extraction_id)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Retry AI extraction failed for '%s'", file_name)


async def _retry_pending_or_failed_extractions(framework_id: str | None = None):
    """Look at document_extractions for anything still 'pending' or 'failed' and retry AI extraction."""
    async with session_scope() as db:
        stuck_extractions = await get_pending_or_failed_extractions(db)
        if not stuck_extractions:
            _stuck_extraction_logged.clear()
            return

        current_hashes = {item["file_hash"] for item in stuck_extractions}
        _stuck_extraction_logged.difference_update(_stuck_extraction_logged - current_hashes)

        for item in stuck_extractions:
            await _retry_single_extraction(db, item, framework_id=framework_id)


async def _is_candidate_active(db, candidate: dict) -> bool:
    access = await get_tenant_evidence_collector_access(db, candidate.get("tenant_id"))
    fw_summary = next(
        (
            fw
            for fw in access.get("frameworks", [])
            if str(fw.get("frameworkId")) == str(candidate["framework_id"])
        ),
        None,
    )
    return fw_summary is None or bool(fw_summary.get("isActive"))


async def _run_pipeline(framework_id: str | None = None):
    async with session_scope() as db:
        live_frameworks = await get_live_frameworks(db)
        if framework_id is not None:
            live_frameworks = [
                fw for fw in live_frameworks if str(fw.get("framework_id")) == str(framework_id)
            ]

        if not live_frameworks:
            logger.info("No matching LIVE deployment framework found (framework_id=%s)", framework_id)
            run_report.notice("Waiting: no matching LIVE deployment framework found")
            return

        usable_candidates = []

        for candidate in live_frameworks:
            name = candidate["framework_name"]
            if not await _is_candidate_active(db, candidate):
                logger.warning("Skipping '%s': assignment or subscription is no longer active", name)
                run_report.notice(f"Skipped: framework '{name}' assignment/subscription is inactive")
                continue
            candidate_merge_id = candidate.get("merge_document")

            if not candidate_merge_id:
                logger.info("LIVE package for '%s' has no merge document", name)
                run_report.notice(f"Waiting: framework '{name}' has no merge document yet")
                continue

            candidate_merge_data = await get_framework_merge(db, candidate_merge_id)

            if not candidate_merge_data:
                logger.info("Merge document not found: %s", candidate_merge_id)
                run_report.notice(f"Waiting: merge document of framework '{name}' not found")
                continue

            candidate_paths_by_source = group_paths_by_source(candidate_merge_data["controls"])
            candidate_total_points = count_deployment_points(candidate_merge_data["controls"])
            candidate_configured = sum(len(paths) for paths in candidate_paths_by_source.values())
            candidate_not_configured = candidate_total_points - candidate_configured

            logger.info(
                "LIVE framework found for '%s' v%s: %s/%s deployment points have path+source configured (%s NOT configured)",
                name,
                candidate["package_version"],
                candidate_configured,
                candidate_total_points,
                candidate_not_configured,
            )

            if candidate_paths_by_source:
                usable_candidates.append(
                    {
                        "framework": candidate,
                        "merge_id": candidate_merge_id,
                        "merge_data": candidate_merge_data,
                        "paths_by_source": candidate_paths_by_source,
                    }
                )
            else:
                run_report.notice(
                    f"Waiting: framework '{name}' has no deployment points with a source and path configured"
                )

        if not usable_candidates:
            logger.info("No LIVE deployment framework has any deployment points with path+source")
            return

    logger.info(
        "%s/%s LIVE framework(s) have usable deployment points, processing each one",
        len(usable_candidates),
        len(live_frameworks),
    )

    # STEP 2: Process every usable LIVE framework in turn, each with its own
    # framework/merge context so files are saved under the correct tenant,
    # framework code/version, etc.
    for candidate in usable_candidates:
        await _process_framework_candidate(candidate)


async def _collect_deduped_files(paths_by_source: dict, run: run_report.FrameworkRun) -> list[dict]:
    files = []
    for source, source_paths in paths_by_source.items():
        try:
            source_files = await asyncio.to_thread(collect_files, source, {"paths": source_paths})
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as e:
            logger.exception("Failed to collect files for source: %s", source)
            run.source_errors.append(f"{source}: {e}")
            continue

        logger.info("Fetched %s files for source: %s", len(source_files), source)
        run.sources.append(f"{source}: {len(source_files)} files")
        files.extend(source_files)

    seen_paths: set[str] = set()
    deduped_files = []
    for f in files:
        p = f["file_path"]
        if p not in seen_paths:
            seen_paths.add(p)
            deduped_files.append(f)

    if len(deduped_files) != len(files):
        logger.info("Removed %s duplicate file path(s) before processing", len(files) - len(deduped_files))
    return deduped_files


def _record_file_outcome(run: run_report.FrameworkRun, name: str, outcome: str, note: str | None) -> None:
    if outcome == EXISTING:
        run.existing.append(name)
    elif outcome == NEW:
        run.new.append(name)
        if note:
            run.converted[name] = note
    elif outcome == SKIPPED:
        run.skipped.append(f"{name} ({note})")
    else:
        run.failed.append(f"{name} ({note})")


async def _process_framework_candidate(candidate: dict):
    framework = candidate["framework"]
    paths_by_source = candidate["paths_by_source"]
    run = run_report.FrameworkRun()

    logger.info(
        "Processing LIVE framework '%s' v%s", framework["framework_name"], framework["package_version"]
    )

    files = await _collect_deduped_files(paths_by_source, run)
    run.fetched = len(files)
    run.location = _common_folder([f["file_path"] for f in files])

    async with session_scope() as db:
        for f in files:
            outcome, note = await process_collected_file(db, framework, f)
            _record_file_outcome(run, _file_name(f["file_path"]), outcome, note)

        status = await get_framework_pipeline_status(db, framework["framework_id"])

    run_report.report(framework, run, status)


def _file_name(path: str) -> str:
    return path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def _common_folder(paths: list[str]) -> str:
    folders = [p.replace("\\", "/").rsplit("/", 1)[0] for p in paths if "/" in p.replace("\\", "/")]
    if not folders:
        return ""
    common = posixpath.commonpath(folders) if all(f.startswith("/") for f in folders) else ""
    return common if common and common != "/" else ", ".join(sorted(set(folders)))
