"""Postgres-based compliance agent runner supporting LLM & similarity matching."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from weakref import WeakKeyDictionary

from openai import OpenAIError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentDocument,
    DeploymentFramework,
    DocumentExtraction,
    UploadedFile,
)
from vora_shared.models.deployment_package_merge import DeploymentPackageMerge

from app.services.agent_runner_decisions import (
    ComplianceAnalysisUpsert,
    ControlEvaluationRequest,
    build_final_analysis,
    mark_compliance_analysis_failed,
    process_control,
    upsert_compliance_analysis,
)
from app.services.agent_runner_evidence import (
    evaluation_settings,
    flatten_extracted_dps,
    load_evidence_context,
    resolve_deployment_document,
)
from app.services.agent_runner_support import (
    DB_SAVE_BATCH_SIZE,
    PERCENTAGE_SCALE,
    STALE_EXTRACTION_AGE_SEC,
    get_cross_encoder_model,
    get_embed_model,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ControlEvaluationRun:
    deployment_document: Any
    deployment_framework: Any
    sections: list
    evidence_contexts: list
    deployment_document_ids: list[str]
    live_package: dict[str, Any]
    content_hash: str


@dataclass(frozen=True)
class AnalysisCheckpoint:
    deployment_document: Any
    deployment_framework: Any
    completed_controls: list
    live_package: dict[str, Any]
    content_hash: str
    deployment_document_ids: list[str]
    result_id: str
    complete: bool = False


@dataclass
class ControlEvaluationState:
    control_semaphore: asyncio.Semaphore
    deployment_point_semaphore: asyncio.Semaphore
    database_lock: asyncio.Lock
    completed_controls: list
    config: dict[str, Any]
    embeddings: dict[str, Any]
    unsaved_controls: int = 0
    result_id: str = ""


async def _mark_uploaded_file(file_id: str | None) -> None:
    if not file_id:
        return
    async with session_scope() as session:
        uploaded = await session.get(UploadedFile, str(file_id))
        if not uploaded:
            return
        meta = dict(uploaded.meta or {})
        meta.update({"status": "processed", "processed_at": datetime.now(UTC).isoformat()})
        uploaded.meta = meta
        flag_modified(uploaded, "meta")
        session.add(uploaded)
        await session.commit()
        logger.info("[COMPLIANCE-TASK] Marked UploadedFile '%s' as processed in database.", file_id)


RUNNING_FRAMEWORK_EVALUATIONS: set[str] = set()
RERUN_REQUESTED_FRAMEWORKS: set[str] = set()
_FRAMEWORK_STATE_LOCK = threading.Lock()
_LOOP_FRAMEWORK_LOCKS: WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, asyncio.Lock]] = (
    WeakKeyDictionary()
)
_LOOP_SERIAL_LOCKS: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = WeakKeyDictionary()


def _get_framework_exec_lock(df_id: str) -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    with _FRAMEWORK_STATE_LOCK:
        locks = _LOOP_FRAMEWORK_LOCKS.get(loop)
        if locks is None:
            locks = {}
            _LOOP_FRAMEWORK_LOCKS[loop] = locks
        lock = locks.get(df_id)
        if lock is None:
            lock = asyncio.Lock()
            locks[df_id] = lock
        return lock


def _get_serial_eval_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    with _FRAMEWORK_STATE_LOCK:
        lock = _LOOP_SERIAL_LOCKS.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            _LOOP_SERIAL_LOCKS[loop] = lock
        return lock


def _try_acquire_framework_slot(df_id: str) -> bool:
    with _FRAMEWORK_STATE_LOCK:
        if df_id in RUNNING_FRAMEWORK_EVALUATIONS:
            RERUN_REQUESTED_FRAMEWORKS.add(df_id)
            return False
        RUNNING_FRAMEWORK_EVALUATIONS.add(df_id)
        return True


def _pop_rerun_requested(df_id: str) -> bool:
    with _FRAMEWORK_STATE_LOCK:
        if df_id in RERUN_REQUESTED_FRAMEWORKS:
            RERUN_REQUESTED_FRAMEWORKS.discard(df_id)
            return True
        return False


def _release_framework_slot(df_id: str | None) -> None:
    if not df_id:
        return
    with _FRAMEWORK_STATE_LOCK:
        RUNNING_FRAMEWORK_EVALUATIONS.discard(df_id)


async def _run_serialized_framework_eval(session, dd, df) -> None:
    """Serialize framework evaluations on CPU/GPU and guarantee mutual exclusion per df_id."""
    df_id = str(df.id)
    async with _get_serial_eval_lock(), _get_framework_exec_lock(df_id):
        await _execute_consolidated_evaluation(session, dd, df)


async def _run_compliance_evaluation(dd_id: str) -> None:
    """Evaluate compliance across ALL deployment documents for a framework version in a single consolidated run."""
    logger.info("[COMPLIANCE-TASK] Started compliance check for DeploymentDocument: %s", dd_id)
    acquired_df_id: str | None = None
    try:
        async with session_scope() as session:
            dd = await resolve_deployment_document(session, dd_id)
            if not dd:
                logger.error(
                    "[COMPLIANCE-TASK] Deployment Document (or matching extraction file) not found for: %s",
                    dd_id,
                )
                return
            df = await session.get(DeploymentFramework, dd.deploymentFrameworkId)
            if not df:
                logger.error("[COMPLIANCE-TASK] Deployment Framework not found: %s", dd.deploymentFrameworkId)
                return

            candidate_df_id = str(df.id)
            if not _try_acquire_framework_slot(candidate_df_id):
                logger.info(
                    "[COMPLIANCE-TASK] [QUEUED-RERUN] Evaluation running for framework %s; "
                    "queued refresh on completion.",
                    candidate_df_id,
                )
                return

            acquired_df_id = candidate_df_id
            await _run_serialized_framework_eval(session, dd, df)

        while acquired_df_id and _pop_rerun_requested(acquired_df_id):
            logger.info(
                "[COMPLIANCE-TASK] [DEBOUNCED-RERUN] Running queued refresh for framework %s...",
                acquired_df_id,
            )
            async with session_scope() as refresh_session:
                ref_dd = await resolve_deployment_document(refresh_session, dd_id)
                ref_df = await refresh_session.get(DeploymentFramework, acquired_df_id)
                if ref_dd and ref_df:
                    await _run_serialized_framework_eval(refresh_session, ref_dd, ref_df)
    except (SQLAlchemyError, OpenAIError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("[COMPLIANCE-TASK] Compliance check failed for dd_id %s", dd_id)
    finally:
        _release_framework_slot(acquired_df_id)


def _is_extraction_ready(ext: DocumentExtraction | None) -> bool:
    if ext is None or not ext.aiExtraction:
        return False
    status = str((ext.aiExtraction or {}).get("status") or "").lower()
    return status in {"extracted", "completed", "failed", "error"} or bool(flatten_extracted_dps(ext))


async def _has_pending_extractions(session, all_dds: list) -> int:
    """Count active sibling document extractions still running so only the last doc triggers evaluation."""
    file_hashes = [
        doc.document.get("fileHash") for doc in all_dds if doc.document and doc.document.get("fileHash")
    ]
    if not file_hashes:
        return 0
    exts = (
        (
            await session.execute(
                select(DocumentExtraction).where(DocumentExtraction.fileHash.in_(file_hashes))
            )
        )
        .scalars()
        .all()
    )
    by_hash = {ext.fileHash: ext for ext in exts if ext.fileHash}
    now = datetime.now(UTC)
    pending = 0
    for doc in all_dds:
        fh = (doc.document or {}).get("fileHash")
        if not fh:
            continue
        ext = by_hash.get(fh)
        if _is_extraction_ready(ext):
            continue
        created_at = (ext.createdAt if ext else None) or getattr(doc, "createdAt", None)
        if created_at is None or (now - created_at).total_seconds() < STALE_EXTRACTION_AGE_SEC:
            pending += 1
    return pending


async def _build_extraction_sigs(session, all_dds: list) -> list[str]:
    file_hashes = sorted(
        {doc.document.get("fileHash") for doc in all_dds if doc.document and doc.document.get("fileHash")}
    )
    if not file_hashes:
        return []
    exts = (
        (
            await session.execute(
                select(DocumentExtraction).where(DocumentExtraction.fileHash.in_(file_hashes))
            )
        )
        .scalars()
        .all()
    )
    by_hash = {ext.fileHash: ext for ext in exts if ext.fileHash}
    return [f"{fh}:{len(flatten_extracted_dps(by_hash.get(fh)))}" for fh in file_hashes]


def _compute_framework_content_hash(
    df, merge_id: str, all_dds: list, extraction_sigs: list[str] | None = None
) -> tuple[str, str, list[str]]:
    all_dd_ids = [doc.id for doc in all_dds]
    all_file_hashes = sorted(
        [doc.document.get("fileHash") for doc in all_dds if doc.document and doc.document.get("fileHash")]
    )
    fw_ver = df.frameworkVersion or df.currentPackageVersion or "1.0.0"
    hash_input = {
        "df_id": df.id,
        "fw_ver": fw_ver,
        "merge_id": merge_id,
        "file_hashes": all_file_hashes,
        "extraction_sigs": extraction_sigs or [],
    }
    content_hash = hashlib.sha256(json.dumps(hash_input, sort_keys=True).encode()).hexdigest()
    return content_hash, fw_ver, all_dd_ids


async def _log_compliance_models_and_thresholds(config: dict[str, Any]) -> None:
    """Preload CrossEncoder and log active models and .env compliance thresholds."""
    settings = get_settings()
    ce_model = await get_cross_encoder_model()
    ce_state = "loaded" if ce_model is not None else "unavailable(bi-encoder-only)"
    sim_full = float(config.get("score_high", 0.95)) * PERCENTAGE_SCALE
    logger.info(
        "[COMPLIANCE-TASK] Active Models | Embedder=%s | CrossEncoder=%s (%s) | LLM=%s | API=%s",
        settings.sentence_transformer_model,
        settings.cross_encoder_model,
        ce_state,
        config.get("model_name"),
        config.get("openai_base") or "default",
    )
    logger.info(
        "[COMPLIANCE-TASK] Thresholds | SemanticSearch>=%.1f%% | NotAssessed<%.1f%% | Medium=%.1f%% | High=%.1f%% | FastTrack>=%.1f%%",
        float(config.get("sim_semantic_min", 50.0)),
        float(config.get("sim_low", 40.0)),
        float(config.get("sim_medium", 60.0)),
        float(config.get("sim_high", 80.0)),
        sim_full,
    )


async def _pre_encode_target_dps(controls_with_sections: list[tuple[Any, Any]]) -> dict[str, Any]:
    """Batch-encode all unique framework DP texts once per run to avoid repeated single-DP encodes."""
    unique_texts = list(
        dict.fromkeys(
            dp["name"]
            for _, control in controls_with_sections
            for dp in (control.get("deployment_points") or [])
            if dp.get("id") and dp.get("name")
        )
    )
    if not unique_texts:
        return {}
    try:
        embeddings = await asyncio.to_thread(
            get_embed_model().encode, unique_texts, convert_to_tensor=True, show_progress_bar=False
        )
        return dict(zip(unique_texts, embeddings, strict=False))
    except (OSError, RuntimeError, ValueError, TypeError, AttributeError):
        logger.exception("[COMPLIANCE-TASK] Failed batch pre-encoding target DPs; falling back per-DP.")
        return {}


async def _flush_analysis_checkpoint(session, checkpoint: AnalysisCheckpoint) -> None:
    analysis_results = build_final_analysis(checkpoint.completed_controls)
    await upsert_compliance_analysis(
        ComplianceAnalysisUpsert(
            session=session,
            deployment_document=checkpoint.deployment_document,
            deployment_framework=checkpoint.deployment_framework,
            package_version=checkpoint.live_package.get("packageVersion", "1.0.0"),
            content_hash=checkpoint.content_hash,
            analysis_results=analysis_results,
            deployment_document_ids=checkpoint.deployment_document_ids,
            result_id=checkpoint.result_id,
            complete=checkpoint.complete,
        )
    )
    await session.commit()


def _control_items(sections: list) -> list:
    return [(section, control) for section in sections for control in section.get("controls") or []]


def _log_evaluation_totals(evaluation: ControlEvaluationRun, control_items: list) -> None:
    total_dps_count = sum(len(control.get("deployment_points") or []) for _, control in control_items)
    logger.info(
        "[COMPLIANCE-TASK] Consolidated Evaluation Totals - Documents: %s, Controls: %s, DPs: %s, Sections: %s",
        len(evaluation.deployment_document_ids),
        len(control_items),
        total_dps_count,
        len(evaluation.sections),
    )


async def _prepare_control_evaluation_state(
    control_items: list,
) -> ControlEvaluationState:
    control_semaphore = asyncio.Semaphore(5)
    deployment_point_semaphore = asyncio.Semaphore(10)
    config = evaluation_settings()
    embeddings, _ = await asyncio.gather(
        _pre_encode_target_dps(control_items),
        _log_compliance_models_and_thresholds(config),
    )
    return ControlEvaluationState(
        control_semaphore=control_semaphore,
        deployment_point_semaphore=deployment_point_semaphore,
        database_lock=asyncio.Lock(),
        completed_controls=[],
        config=config,
        embeddings=embeddings,
    )


async def _process_and_checkpoint_control(
    session: Any,
    evaluation: ControlEvaluationRun,
    state: ControlEvaluationState,
    item: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    section, control = item
    processed_control, records = await process_control(
        ControlEvaluationRequest(
            control=control,
            control_semaphore=state.control_semaphore,
            deployment_point_semaphore=state.deployment_point_semaphore,
            context_or_contexts=evaluation.evidence_contexts,
            config=state.config,
            framework=evaluation.deployment_framework,
            embeddings=state.embeddings,
        )
    )
    if not records:
        return

    async with state.database_lock:
        state.completed_controls.append((section, processed_control, records))
        state.unsaved_controls += 1
        if state.unsaved_controls >= DB_SAVE_BATCH_SIZE:
            await _flush_analysis_checkpoint(
                session,
                AnalysisCheckpoint(
                    deployment_document=evaluation.deployment_document,
                    deployment_framework=evaluation.deployment_framework,
                    completed_controls=state.completed_controls,
                    live_package=evaluation.live_package,
                    content_hash=evaluation.content_hash,
                    deployment_document_ids=evaluation.deployment_document_ids,
                    result_id=state.result_id,
                ),
            )
            state.unsaved_controls = 0


async def _run_controls_evaluation(session, evaluation: ControlEvaluationRun) -> None:
    control_items = _control_items(evaluation.sections)
    _log_evaluation_totals(evaluation, control_items)
    state = await _prepare_control_evaluation_state(control_items)
    state.result_id = new_id()
    try:
        await _flush_analysis_checkpoint(
            session,
            AnalysisCheckpoint(
                deployment_document=evaluation.deployment_document,
                deployment_framework=evaluation.deployment_framework,
                completed_controls=[],
                live_package=evaluation.live_package,
                content_hash=evaluation.content_hash,
                deployment_document_ids=evaluation.deployment_document_ids,
                result_id=state.result_id,
            ),
        )
        await asyncio.gather(
            *(_process_and_checkpoint_control(session, evaluation, state, item) for item in control_items)
        )
        if not state.completed_controls:
            raise RuntimeError("Compliance evaluation generated no completed control results")
        await _flush_analysis_checkpoint(
            session,
            AnalysisCheckpoint(
                deployment_document=evaluation.deployment_document,
                deployment_framework=evaluation.deployment_framework,
                completed_controls=state.completed_controls,
                live_package=evaluation.live_package,
                content_hash=evaluation.content_hash,
                deployment_document_ids=evaluation.deployment_document_ids,
                result_id=state.result_id,
                complete=True,
            ),
        )
    except Exception:
        await session.rollback()
        await mark_compliance_analysis_failed(
            session,
            state.result_id,
            evaluation.deployment_framework.id,
            evaluation.live_package.get("packageVersion", "1.0.0"),
        )
        raise


def _find_live_package(df) -> dict[str, Any] | None:
    for pkg in df.packages:
        if pkg.get("status") == "live" and pkg.get("type") == "deployed":
            return pkg
    return None


async def _check_existing_evaluation(session, df_id: str, pkg_ver: str, content_hash: str) -> bool:
    existing = (
        await session.execute(
            select(DeploymentComplianceAnalysis).where(
                DeploymentComplianceAnalysis.deploymentFrameworkId == df_id,
                DeploymentComplianceAnalysis.packageVersion == pkg_ver,
            )
        )
    ).scalar_one_or_none()
    return bool(existing and existing.status == "processed" and existing.contentHash == content_hash)


async def _load_all_evidence_contexts(session, all_dds: list) -> list:
    contexts = []
    for doc in all_dds:
        ctx = await load_evidence_context(session, doc)
        if ctx:
            contexts.append(ctx)
    return contexts


def _extract_merge_sections(merge_record) -> list:
    sections = merge_record.controls or []
    if isinstance(sections, dict):
        return sections.get("controls_data") or sections.get("controls") or sections.get("sections") or []
    return sections


async def _execute_consolidated_evaluation(session, dd, df) -> None:
    live_package = _find_live_package(df)
    if not live_package:
        logger.error("[COMPLIANCE-TASK] No live/deployed package found for DF %s", df.id)
        return

    merge_id = live_package.get("mergeDocument")
    if not merge_id:
        logger.error("[COMPLIANCE-TASK] No mergeDocument found in live package for DF %s", df.id)
        return

    merge_record = await session.get(DeploymentPackageMerge, merge_id)
    if not merge_record:
        logger.error("[COMPLIANCE-TASK] DeploymentPackageMerge not found: %s", merge_id)
        return

    all_dds = (
        (
            await session.execute(
                select(DeploymentDocument).where(DeploymentDocument.deploymentFrameworkId == df.id)
            )
        )
        .scalars()
        .all()
    ) or [dd]
    evaluation_run = await _prepare_consolidated_evaluation(
        session, dd, df, (live_package, merge_record), all_dds
    )
    if not evaluation_run:
        return

    await _run_controls_evaluation(session, evaluation_run)

    logger.info("[COMPLIANCE-TASK] All controls committed to database successfully.")
    for doc in all_dds:
        if doc.document and doc.document.get("fileId"):
            await _mark_uploaded_file(doc.document.get("fileId"))
    logger.info(
        "[COMPLIANCE-TASK] Consolidated compliance evaluation completed successfully for DF %s", df.id
    )


async def _prepare_consolidated_evaluation(
    session, dd, df, package_bundle: tuple[dict[str, Any], Any], all_dds: list
) -> ControlEvaluationRun | None:
    live_package, merge_record = package_bundle
    merge_id = live_package["mergeDocument"]
    pending_count = await _has_pending_extractions(session, all_dds)
    if pending_count > 0:
        logger.info(
            "[COMPLIANCE-TASK] Deferring evaluation: %s/%s sibling extraction(s) still active; "
            "last doc will trigger consolidated run.",
            pending_count,
            len(all_dds),
        )
        return None

    content_hash, fw_ver, all_dd_ids = _compute_framework_content_hash(
        df, merge_id, all_dds, await _build_extraction_sigs(session, all_dds)
    )

    if await _check_existing_evaluation(
        session, df.id, live_package.get("packageVersion", "1.0.0"), content_hash
    ):
        logger.info(
            "[COMPLIANCE-TASK] Skipping evaluation. Found existing consolidated results for framework version: %s with matching content_hash",
            fw_ver,
        )
        return None

    all_contexts = await _load_all_evidence_contexts(session, all_dds)
    if not all_contexts:
        logger.error("[COMPLIANCE-TASK] Could not load evidence context for any document in DF %s", df.id)
        return None

    sections = _extract_merge_sections(merge_record)
    if not sections:
        logger.error("[COMPLIANCE-TASK] No valid controls found in DeploymentPackageMerge %s", merge_id)
        return None

    return ControlEvaluationRun(
        deployment_document=dd,
        deployment_framework=df,
        sections=sections,
        evidence_contexts=all_contexts,
        deployment_document_ids=all_dd_ids,
        live_package=live_package,
        content_hash=content_hash,
    )


async def evaluate_compliance_task(dd_id: str) -> None:
    """Evaluate a deployment document in the background."""
    await _run_compliance_evaluation(dd_id)
