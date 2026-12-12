"""Comparison runner — similarity scoring without RabbitMQ."""

from __future__ import annotations

import asyncio
import logging
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import Any

from sentence_transformers import CrossEncoder, SentenceTransformer  # type: ignore
from sqlalchemy.exc import SQLAlchemyError
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    DocumentExtraction,
    FrameworkAssignment,
    PackageComparison,
)

logger = logging.getLogger(__name__)

PERCENTAGE_SCALE = 100.0


@dataclass(frozen=True)
class ControlMatchContext:
    df_controls: list[dict[str, Any]]
    df_by_id: dict[str, int]
    fa_texts: list[str]
    df_texts: list[str]
    fa_embeddings: list[list[float]] | None
    df_embeddings: list[list[float]] | None
    min_threshold: float


@dataclass(frozen=True)
class ComparisonRun:
    df_id: str
    pkg_ver: str
    framework_assignment_id: str | None
    comparison_id: str | None


@dataclass(frozen=True)
class ComparisonResult:
    framework_assignment_id: str
    grouped: list[dict[str, Any]]
    elapsed: float


@dataclass(frozen=True)
class ComparisonSections:
    framework_assignment_id: str
    deployment_sections: list[dict[str, Any]]
    assignment_sections: list[dict[str, Any]]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime | None = None) -> str:
    return (dt or _utcnow()).isoformat()


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2}


def _string_similarity(a: str, b: str) -> float:
    a = (a or "").strip().lower()
    b = (b or "").strip().lower()
    if not a or not b:
        return 0.0
    seq = SequenceMatcher(None, a, b).ratio()
    ta, tb = _tokenize(a), _tokenize(b)
    jaccard = (len(ta & tb) / len(ta | tb)) if ta and tb else 0.0
    return round(0.6 * seq + 0.4 * jaccard, 4)


_MODEL_CACHE: dict[str, Any] = {"st": None, "ce": None}
_st_lock = asyncio.Lock()
_ce_lock = asyncio.Lock()


async def _get_embedder_async():
    if _MODEL_CACHE["st"] is not None:
        return _MODEL_CACHE["st"]

    async with _st_lock:
        if _MODEL_CACHE["st"] is not None:
            return _MODEL_CACHE["st"]
        try:
            settings = get_settings()
            model_name = settings.sentence_transformer_model
            _MODEL_CACHE["st"] = await asyncio.to_thread(SentenceTransformer, model_name)
            logger.info("Loaded sentence-transformers model %s", model_name)
        except (OSError, RuntimeError, ValueError, TypeError, ImportError) as exc:
            logger.warning("sentence-transformers unavailable, using string fallback: %s", exc)
            _MODEL_CACHE["st"] = None
    return _MODEL_CACHE["st"]


async def _get_cross_encoder_async():
    """Lazy-load CrossEncoder reranker; return None when unavailable."""
    if _MODEL_CACHE["ce"] is not None:
        return _MODEL_CACHE["ce"]

    async with _ce_lock:
        if _MODEL_CACHE["ce"] is not None:
            return _MODEL_CACHE["ce"]
        try:
            model_name = get_settings().cross_encoder_model
            _MODEL_CACHE["ce"] = await asyncio.to_thread(CrossEncoder, model_name)
            logger.info("Loaded cross-encoder model %s", model_name)
        except (OSError, RuntimeError, ValueError, TypeError, ImportError) as exc:
            logger.warning("cross-encoder unavailable, using bi-encoder only: %s", exc)
            _MODEL_CACHE["ce"] = None
    return _MODEL_CACHE["ce"]


def _sigmoid_pct(logit: float) -> float:
    return (1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, float(logit)))))) * PERCENTAGE_SCALE


async def _batch_cross_encode_scores(pairs: list[tuple[str, str]]) -> list[float] | None:
    """Score text pairs (0..100) via CrossEncoder; return None if unavailable."""
    if not pairs:
        return []
    ce_model = await _get_cross_encoder_async()
    if ce_model is None:
        return None
    try:
        logits = await asyncio.to_thread(ce_model.predict, pairs, batch_size=64)
        return [round(_sigmoid_pct(float(logit)), 2) for logit in logits]
    except (OSError, RuntimeError, ValueError, TypeError) as exc:
        logger.warning("[COMPARISON-RUNNER] Cross-encoder predict failed (%s); skipping rerank.", exc)
        return None


def _cosine(u: list[float], v: list[float]) -> float:
    dot = sum(a * b for a, b in zip(u, v))
    nu = math.sqrt(sum(a * a for a in u))
    nv = math.sqrt(sum(b * b for b in v))
    if nu == 0 or nv == 0:
        return 0.0
    return float(dot / (nu * nv))


async def _similarity(a: str, b: str) -> float:
    model = await _get_embedder_async()
    if model is None:
        return _string_similarity(a, b)
    try:
        emb = await asyncio.to_thread(model.encode, [a or "", b or ""], normalize_embeddings=True)
        return round(float(_cosine(list(emb[0]), list(emb[1]))), 4)
    except (OSError, RuntimeError, ValueError, TypeError):
        return _string_similarity(a, b)


async def _batch_encode(texts: list[str]) -> list[list[float]] | None:
    """Encode multiple texts in a single batch; return None when embeddings are unavailable."""
    model = await _get_embedder_async()
    if model is None:
        logger.warning("[COMPARISON-RUNNER] Embedder unavailable; falling back to string similarity.")
        return None
    try:
        embeddings = await asyncio.to_thread(model.encode, texts, normalize_embeddings=True)
        return [list(e) for e in embeddings]
    except (OSError, RuntimeError, ValueError, TypeError) as exc:
        logger.warning(
            "[COMPARISON-RUNNER] Batch encode failed (%s); falling back to string similarity.", exc
        )
        return None


def _batch_similarity(emb_a: list[float], embeddings_b: list[list[float]]) -> tuple[float, int]:
    """Find best match and return score + index."""
    best_score = 0.0
    best_idx = -1
    for idx, emb_b in enumerate(embeddings_b):
        score = _cosine(emb_a, emb_b)
        if score > best_score:
            best_score = score
            best_idx = idx
    return round(best_score, 4), best_idx


def _should_include_control(control: Any, is_assignment: bool) -> bool:
    if not isinstance(control, dict):
        return False
    if not is_assignment:
        return True
    return (control.get("customization") or {}).get("is_applicable", True)


def _flatten_controls(sections: list[Any], is_assignment: bool = False) -> list[dict[str, Any]]:
    flat: list[dict[str, Any]] = []
    for section in sections or []:
        if not isinstance(section, dict):
            continue
        section_name = section.get("name") or "Section"
        section_id = section.get("id")
        for control in section.get("controls") or []:
            if not _should_include_control(control, is_assignment):
                continue
            item = dict(control)
            item["_section_id"] = section_id
            item["_section_name"] = section_name
            flat.append(item)
    return flat


def _dp_list(control: dict[str, Any]) -> list[dict[str, Any]]:
    points = []
    for dp in control.get("deployment_points") or []:
        if not isinstance(dp, dict):
            continue
        points.append(
            {
                "id": str(dp.get("id") or new_id()),
                "point": dp.get("name") or dp.get("point") or "",
            }
        )
    return points


def _control_text(control: dict[str, Any]) -> str:
    name = control.get("name") or ""
    desc = control.get("description") or ""
    return f"{name} {desc}".strip()


def _extract_sections_from_controls(controls_block: Any) -> list[dict[str, Any]]:
    sections = []  # type: ignore
    if isinstance(controls_block, dict):
        sections.extend(controls_block.get("controls_data") or [])
    elif isinstance(controls_block, list):
        for item in controls_block:
            if isinstance(item, dict):
                if "controls_data" in item:
                    sections.extend(item.get("controls_data") or [])
                elif "controls" in item:
                    sections.append(item)
    return sections


async def _parse_document_extraction(session, doc: dict) -> list[dict[str, Any]]:
    ai_ref = doc.get("aiExtraction")
    if isinstance(ai_ref, str):
        extraction = await session.get(DocumentExtraction, ai_ref)
        if not extraction:
            return []
        ai = extraction.aiExtraction or {}
        if isinstance(ai, dict):
            return _extract_sections_from_controls(ai.get("controls"))
    elif isinstance(ai_ref, dict):
        return _extract_sections_from_controls(ai_ref.get("controls") or {})
    return []


async def _fallback_to_package_merge(session, pkg: dict) -> list[dict[str, Any]]:
    merge_doc_id = pkg.get("mergeDocument")
    if not merge_doc_id:
        return []

    pm = await session.get(DeploymentPackageMerge, merge_doc_id)
    if pm and isinstance(pm.controls, dict):
        return pm.controls.get("controls_data") or []
    return []


async def _get_sections_from_package(session, pkg: dict) -> list[dict[str, Any]] | None:
    merged = pkg.get("mergedControls") or {}
    if isinstance(merged, dict) and (controls := (merged.get("controls_data") or merged.get("controls"))):
        return controls

    sections: list[dict[str, Any]] = []
    for doc in pkg.get("documents") or []:
        if isinstance(doc, dict):
            sections.extend(await _parse_document_extraction(session, doc))

    if not sections:
        return await _fallback_to_package_merge(session, pkg)

    return sections


async def _load_merge_sections(session, pkg_ver: str, df: DeploymentFramework):
    for pkg in df.packages or []:
        if isinstance(pkg, dict) and pkg.get("packageVersion") == pkg_ver:
            res = await _get_sections_from_package(session, pkg)
            return res if res is not None else []
    return []


async def _load_assignment_sections(session, assignment_id: str) -> list[dict[str, Any]]:
    fa = await session.get(FrameworkAssignment, str(assignment_id))
    if not fa:
        return []
    return fa.sections or []


def _get_min_similarity_threshold() -> float:
    """Read minimum similarity threshold (0..1) from .env settings (SIMILARITY_THRESHOLD_MEDIUM)."""
    pct = float(get_settings().similarity_threshold_medium)
    return pct / PERCENTAGE_SCALE if pct > 1.0 else pct


def _normalized_control_id(control: dict[str, Any]) -> str:
    return str(control.get("id") or control.get("Control_id") or "").strip().upper()


def _build_control_id_index(df_controls: list[dict[str, Any]]) -> dict[str, int]:
    df_by_id: dict[str, int] = {}
    for idx, df_ctrl in enumerate(df_controls):
        cid = _normalized_control_id(df_ctrl)
        if cid and cid not in df_by_id:
            df_by_id[cid] = idx
    return df_by_id


def _best_string_match(target_text: str, candidate_texts: list[str]) -> tuple[float, int]:
    """Find best lexical match using _string_similarity when embeddings are unavailable."""
    best_score = 0.0
    best_idx = -1
    for idx, candidate_text in enumerate(candidate_texts):
        score = _string_similarity(target_text, candidate_text)
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_score, best_idx


def _score_control_pair(
    fa_idx: int,
    df_idx: int,
    context: ControlMatchContext,
) -> float:
    if context.fa_embeddings is not None and context.df_embeddings is not None:
        return round(_cosine(context.fa_embeddings[fa_idx], context.df_embeddings[df_idx]), 4)
    return _string_similarity(context.fa_texts[fa_idx], context.df_texts[df_idx])


def _match_single_control(
    fa_idx: int,
    fa_ctrl: dict[str, Any],
    context: ControlMatchContext,
) -> tuple[float, dict[str, Any]]:
    """Pair exact control_id unconditionally; gate semantic/string fallback by min_threshold."""
    fa_id = _normalized_control_id(fa_ctrl)
    if fa_id and fa_id in context.df_by_id:
        id_df_idx = context.df_by_id[fa_id]
        id_score = _score_control_pair(fa_idx, id_df_idx, context)
        return id_score, context.df_controls[id_df_idx]

    if context.fa_embeddings is not None and context.df_embeddings is not None:
        score, best_idx = _batch_similarity(context.fa_embeddings[fa_idx], context.df_embeddings)
    else:
        score, best_idx = _best_string_match(context.fa_texts[fa_idx], context.df_texts)

    if best_idx >= 0 and score >= context.min_threshold:
        return score, context.df_controls[best_idx]
    return 0.0, {}


async def _find_best_match_batch(
    fa_controls: list[dict[str, Any]], df_controls: list[dict[str, Any]]
) -> list[tuple[float, dict[str, Any]]]:
    """Batch encode texts and match each FA control with control_id priority and .env threshold."""
    if not fa_controls or not df_controls:
        return [(0.0, {}) for _ in fa_controls]

    min_threshold = _get_min_similarity_threshold()
    df_by_id = _build_control_id_index(df_controls)
    fa_texts = [_control_text(ctrl) for ctrl in fa_controls]
    df_texts = [_control_text(ctrl) for ctrl in df_controls]

    fa_embeddings = await _batch_encode(fa_texts)
    df_embeddings = await _batch_encode(df_texts)
    match_context = ControlMatchContext(
        df_controls=df_controls,
        df_by_id=df_by_id,
        fa_texts=fa_texts,
        df_texts=df_texts,
        fa_embeddings=fa_embeddings,
        df_embeddings=df_embeddings,
        min_threshold=min_threshold,
    )

    return [
        _match_single_control(fa_idx, fa_ctrl, match_context) for fa_idx, fa_ctrl in enumerate(fa_controls)
    ]


async def _find_best_match(
    fa_ctrl: dict[str, Any], df_controls: list[dict[str, Any]]
) -> tuple[float, dict[str, Any]]:
    """Fallback single-item wrapper for backward compatibility."""
    results = await _find_best_match_batch([fa_ctrl], df_controls)
    return results[0] if results else (0.0, {})


def _build_comparison_item(
    fa_ctrl: dict[str, Any], best_df: dict[str, Any], best_score: float
) -> dict[str, Any]:
    return {
        "deployment_framework_control_id": str(best_df.get("id") or ""),
        "deployment_framework_control_name": best_df.get("name") or "",
        "deployment_framework_control_description": best_df.get("description") or "",
        "deployment_framework_deployment_points": _dp_list(best_df),
        "assigned_framework_control_id": str(fa_ctrl.get("id") or ""),
        "assigned_framework_control_name": fa_ctrl.get("name") or "",
        "assigned_framework_control_description": fa_ctrl.get("description") or "",
        "assigned_framework_deployment_points": _dp_list(fa_ctrl),
        "comparison_score": best_score,
        "reviewComment": "",
    }


async def _build_comparison_results(df_sections: list, assignment_sections: list) -> list[dict[str, Any]]:
    """Build comparison results using batch encoding for efficiency."""
    df_controls = _flatten_controls(df_sections, is_assignment=False)
    fa_controls = _flatten_controls(assignment_sections, is_assignment=True)

    if not fa_controls or not df_controls:
        return []

    # Batch encode all controls once
    best_matches = await _find_best_match_batch(fa_controls, df_controls)

    # Build sections and items
    section_map: dict[str, dict[str, Any]] = {}
    for fa_ctrl, (best_score, best_df) in zip(fa_controls, best_matches):
        sid = str(fa_ctrl.get("_section_id") or new_id())
        if sid not in section_map:
            section_map[sid] = {
                "id": sid,
                "name": fa_ctrl.get("_section_name") or "Section",
                "controls": [],
            }

        item = _build_comparison_item(fa_ctrl, best_df, best_score)
        section_map[sid]["controls"].append(item)

    return list(section_map.values())


async def _update_package_comparison(
    session, comparison_id: str | None, comparison_payload: dict, df_id: str | None = None
) -> PackageComparison:
    logger.info("[COMPARISON-RUNNER] Updating PackageComparison record...")
    pc = None
    if comparison_id:
        pc = await session.get(PackageComparison, comparison_id)

    if pc is None:
        logger.warning("[COMPARISON-RUNNER] PackageComparison not found (id=%s), creating new", comparison_id)
        pc = PackageComparison(
            id=new_id(),
            deploymentFrameworkId=df_id,
            fileHashes=[],
            comparison=comparison_payload,
        )
        session.add(pc)
    else:
        logger.info("[COMPARISON-RUNNER] Found existing PackageComparison, updating")
        pc.comparison = comparison_payload
        if df_id:
            pc.deploymentFrameworkId = df_id
        pc.updatedAt = _utcnow()
        session.add(pc)

    await session.flush()
    logger.info("[COMPARISON-RUNNER] Updated PackageComparison: %s", pc.id)
    return pc


async def _update_df_package_comparison(session, df_id: str, pkg_ver: str, pc_id: str) -> None:
    logger.info("[COMPARISON-RUNNER] Updating deployment framework packages...")
    df = await session.get(DeploymentFramework, df_id)
    if df:
        packages = list(df.packages or [])
        for i, pkg in enumerate(packages):
            if isinstance(pkg, dict) and pkg.get("packageVersion") == pkg_ver:
                pkg = dict(pkg)
                pkg["comparison"] = pc_id
                packages[i] = pkg
                break
        df.packages = packages
        session.add(df)
        await session.flush()
        logger.info("[COMPARISON-RUNNER] Updated deployment framework packages")


async def _save_failure_status(comparison_id: str | None, exc: Exception):
    try:
        async with session_scope() as session:
            pc = None
            if comparison_id:
                pc = await session.get(PackageComparison, str(comparison_id))

            if pc:
                pc.comparison = {
                    "status": "failed",
                    "message": f"Comparison failed: {exc!s}",
                    "timestamp": _iso(),
                    "comparison_time_seconds": None,
                    "comparison_result": [],
                }
                session.add(pc)
                await session.commit()
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
        logger.exception("[COMPARISON-RUNNER-ERROR] Failed to update failure status")


async def _log_comparison_model() -> None:
    settings = get_settings()
    min_thr = _get_min_similarity_threshold()
    logger.info(
        "[COMPARISON-RUNNER] Loading Bi-Encoder model: %s (min_similarity_threshold=%.2f)",
        settings.sentence_transformer_model,
        min_thr,
    )
    model = await _get_embedder_async()
    if model:
        logger.info(
            "[COMPARISON-RUNNER] Active Bi-Encoder: %s (mode=semantic)",
            settings.sentence_transformer_model,
        )
    else:
        logger.info(
            "[COMPARISON-RUNNER] Bi-Encoder '%s' unavailable; using string similarity fallback",
            settings.sentence_transformer_model,
        )


async def _persist_comparison(
    session,
    run: ComparisonRun,
    sections: ComparisonSections,
    started: datetime,
) -> ComparisonResult:
    grouped = await _build_comparison_results(sections.deployment_sections, sections.assignment_sections)
    elapsed = (_utcnow() - started).total_seconds()
    comparison_payload = {
        "status": "completed",
        "message": "Comparison completed",
        "timestamp": _iso(),
        "comparison_time_seconds": elapsed,
        "comparison_result": grouped,
    }

    pc = await _update_package_comparison(session, run.comparison_id, comparison_payload, run.df_id)
    await _update_df_package_comparison(session, run.df_id, run.pkg_ver, pc.id)

    logger.info("[COMPARISON-RUNNER] Committing all changes to database...")
    await session.commit()
    logger.info("[COMPARISON-RUNNER] All changes committed successfully")
    await _verify_comparison(session, pc.id)
    return ComparisonResult(sections.framework_assignment_id, grouped, elapsed)


async def _verify_comparison(session, comparison_id: str) -> None:
    logger.info("[COMPARISON-RUNNER] Verifying update - fresh query from database...")
    verified_pc = await session.get(PackageComparison, comparison_id)
    if verified_pc and verified_pc.comparison:
        status_in_db = verified_pc.comparison.get("status", "unknown")
        results_count = len(verified_pc.comparison.get("comparison_result", []))
        logger.info("[COMPARISON-RUNNER] Verified in database:")
        logger.info("  Status: %s", status_in_db)
        logger.info("  Results count: %s", results_count)
    else:
        logger.warning("[COMPARISON-RUNNER] Could not verify - record not found after commit")


async def _process_comparison(run: ComparisonRun, started: datetime) -> ComparisonResult | None:
    async with session_scope() as session:
        logger.info("[COMPARISON-RUNNER] Fetching deployment framework...")
        df = await session.get(DeploymentFramework, run.df_id)
        if not df:
            logger.error("DeploymentFramework not found with id: %s", run.df_id)
            return None

        framework_assignment_id = run.framework_assignment_id or df.assignedFrameworkId or df.frameworkId
        if not framework_assignment_id:
            logger.error("No assignedFrameworkId or frameworkId found")
            return None

        logger.info("[COMPARISON-RUNNER] Resolved framework_assignment_id: %s", framework_assignment_id)
        logger.info("[COMPARISON-RUNNER] Loading deployment framework controls...")
        df_sections = await _load_merge_sections(session, run.pkg_ver, df)
        if not df_sections:
            logger.error("No merge controls found for package '%s'", run.pkg_ver)
            return None

        logger.info("[COMPARISON-RUNNER] Loaded %s deployment framework sections", len(df_sections))
        logger.info("[COMPARISON-RUNNER] Loading assignment framework controls...")
        assignment_sections = await _load_assignment_sections(session, str(framework_assignment_id))
        if not assignment_sections:
            logger.error("No assignment controls for id: %s", framework_assignment_id)
            return None

        logger.info("[COMPARISON-RUNNER] Loaded %s assignment framework sections", len(assignment_sections))
        logger.info("[COMPARISON-RUNNER] Starting similarity scoring...")
        return await _persist_comparison(
            session,
            run,
            ComparisonSections(str(framework_assignment_id), df_sections, assignment_sections),
            started,
        )


def _log_comparison_success(run: ComparisonRun, result: ComparisonResult) -> None:
    logger.info("%s", "=" * 80)
    logger.info("[COMPARISON-RUNNER-SUCCESS] Comparison complete!")
    logger.info("  Deployment Framework ID: %s", run.df_id)
    logger.info("  Package Version: %s", run.pkg_ver)
    logger.info("  Framework Assignment ID: %s", result.framework_assignment_id)
    logger.info("  Total Comparison Sections: %s", len(result.grouped))
    logger.info("  Processing Time: %.2fs", result.elapsed)
    logger.info("[COMPARISON-RUNNER-SAVED] Data saved to: PackageComparison table")
    logger.info("%s", "=" * 80)


async def run_comparison(
    df_id: str,
    pkg_ver: str,
    framework_assignment_id: str | None = None,
    comparison_id: str | None = None,
) -> None:
    run = ComparisonRun(
        df_id=str(df_id).strip(),
        pkg_ver=str(pkg_ver).strip(),
        framework_assignment_id=framework_assignment_id,
        comparison_id=comparison_id,
    )
    started = _utcnow()

    logger.info("=" * 80)
    logger.info("[COMPARISON-RUNNER] Starting comparison processing")
    logger.info("  Deployment Framework ID: %s", run.df_id)
    logger.info("  Package Version: %s", run.pkg_ver)
    logger.info("  Framework Assignment ID: %s", run.framework_assignment_id)
    logger.info("=" * 80)

    try:
        await _log_comparison_model()
        result = await _process_comparison(run, started)
        if result is not None:
            _log_comparison_success(run, result)

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.error("%s", "=" * 80)
        logger.error("[COMPARISON-RUNNER-ERROR] run_comparison failed!")
        logger.error("  Deployment Framework ID: %s", run.df_id)
        logger.error("  Package Version: %s", run.pkg_ver)
        logger.exception("  Error")
        logger.error("%s", "=" * 80)
        logger.exception("run_comparison exception traceback:")
        await _save_failure_status(run.comparison_id, exc)
