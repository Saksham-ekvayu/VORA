"""Deployment gap runner — uses comparison results + controls; no RabbitMQ."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    FrameworkAssignment,
    GapThresholdConfig,
    PackageComparison,
    PackageGapAnalysis,
)

from app.services.comparison_runner import (
    PERCENTAGE_SCALE,
    _batch_cross_encode_scores,
    _batch_encode,
    _cosine,
    _get_cross_encoder_async,
    _get_embedder_async,
    _string_similarity,
)

logger = logging.getLogger(__name__)

FULL_GAP_SCORE = 1.0


@dataclass(frozen=True)
class DpScoreContext:
    af_texts: list[str]
    df_texts: list[str]
    af_embeddings: list[list[float]] | None
    df_embeddings: list[list[float]] | None


@dataclass(frozen=True)
class DpMatchContext:
    comparison_score: float
    df_control_name: str
    thresholds: dict[str, Any]


@dataclass(frozen=True)
class ControlItem:
    assigned_dps: list[dict[str, Any]]
    raw_deployment_dps: list[dict[str, Any]]
    comparison_score: float
    assignment_control: dict[str, Any]
    deployment_control: dict[str, Any] | None


@dataclass(frozen=True)
class GapAnalysisSaveData:
    df_id: str
    framework_assignment_id: str
    pkg_ver: str
    gap_id: str | None
    gap_results: list[dict[str, Any]]


@dataclass(frozen=True)
class GapRun:
    df_id: str
    pkg_ver: str
    framework_assignment_id: str | None
    gap_id: str | None


@dataclass(frozen=True)
class GapRunResult:
    framework_assignment_id: str
    gap_results: list[dict[str, Any]]
    gap_analysis_id: str
    elapsed: float


def _get_thresholds() -> dict[str, float]:
    """Get thresholds from .env settings (HIGH / MEDIUM / GAP_MIN_DP_THRESHOLD)."""
    settings = get_settings()
    return {
        "implemented": float(settings.similarity_threshold_high),
        "partially_implemented": float(settings.similarity_threshold_medium),
        "min_dp": float(settings.gap_min_dp_threshold),
    }


DEFAULT_THRESHOLDS = _get_thresholds()


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime | None = None) -> str:
    return (dt or _utcnow()).isoformat()


async def _load_gap_config(session) -> dict[str, Any]:
    """Load gap analysis configuration from database or .env defaults."""
    thresholds = dict(_get_thresholds())

    # Try to load from new GapThresholdConfig table first
    config = (
        await session.execute(select(GapThresholdConfig).where(GapThresholdConfig.is_active))
    ).scalar_one_or_none()

    if config:
        # Update high/medium thresholds from DB while keeping .env min_dp threshold
        thresholds["implemented"] = float(config.implemented_threshold)
        thresholds["partially_implemented"] = float(config.partially_implemented_threshold)
        logger.info(
            "[GAP-CONFIG] Loaded thresholds: high=%s, medium=%s",
            config.implemented_threshold,
            config.partially_implemented_threshold,
        )

    return thresholds


async def _log_gap_models_and_thresholds(thresholds: dict[str, Any]) -> None:
    """Preload scoring models and log active Bi-Encoder, Cross-Encoder, and thresholds."""
    settings = get_settings()
    bi_model, ce_model = await asyncio.gather(_get_embedder_async(), _get_cross_encoder_async())
    bi_state = "loaded" if bi_model is not None else "fallback(string-similarity)"
    ce_state = "loaded" if ce_model is not None else "unavailable(bi-encoder-only)"
    high_thr = float(thresholds.get("implemented", settings.similarity_threshold_high))
    med_thr = float(thresholds.get("partially_implemented", settings.similarity_threshold_medium))
    min_dp_thr = float(thresholds.get("min_dp", settings.gap_min_dp_threshold))
    logger.info(
        "[GAP-RUNNER] Active Models | Bi-Encoder=%s (%s) | Cross-Encoder=%s (%s)",
        settings.sentence_transformer_model,
        bi_state,
        settings.cross_encoder_model,
        ce_state,
    )
    logger.info(
        "[GAP-RUNNER] Thresholds | Implemented >= %.1f%% | Partially-Implemented >= %.1f%% "
        "| Not-Implemented > %.1f%% | Not-Assessed <= %.1f%%",
        high_thr,
        med_thr,
        min_dp_thr,
        min_dp_thr,
    )


def _status_for_score(score: float, thresholds: dict[str, Any]) -> str:
    env_defaults = _get_thresholds()
    implemented_t = float(thresholds.get("implemented", env_defaults["implemented"]))
    partial_t = float(thresholds.get("partially_implemented", env_defaults["partially_implemented"]))
    min_dp_t = float(thresholds.get("min_dp", env_defaults["min_dp"]))
    # Scores from comparison are 0..1; accept either 0..1 or 0..100
    pct = score * PERCENTAGE_SCALE if score <= 1.0 else score
    if pct >= implemented_t:
        return "implemented"
    if pct >= partial_t:
        return "partially-implemented"
    if pct <= min_dp_t:
        return "not-assessed"
    return "not-implemented"


def _get_comparison_id(df: DeploymentFramework, pkg_ver: str) -> str | None:
    for pkg in df.packages or []:
        if isinstance(pkg, dict) and pkg.get("packageVersion") == pkg_ver:
            comp_id = pkg.get("comparison")
            return str(comp_id) if comp_id else None
    return None


async def _poll_package_comparison(
    session, comparison_id: str, max_attempts: int = 45
) -> list[dict[str, Any]]:
    for attempt in range(max_attempts):
        pc = await session.get(PackageComparison, comparison_id)
        if not pc:
            break
        comp_data = pc.comparison or {}
        status = comp_data.get("status", "")
        if status == "completed":
            result = comp_data.get("comparison_result") or []
            if result:
                logger.info(
                    "[GAP-RUNNER] Successfully loaded completed comparison results on attempt %s", attempt + 1
                )
                return result
            break
        if status == "failed":
            logger.error("[GAP-RUNNER] Comparison task failed, aborting wait: %s", comp_data.get("message"))
            break
        logger.info(
            "[GAP-RUNNER] Comparison is in status '%s' (attempt %s/%s). Waiting...",
            status,
            attempt + 1,
            max_attempts,
        )
        await asyncio.sleep(1.0)
        await session.refresh(pc)
    return []


async def _load_comparison_grouped(session, df: DeploymentFramework, pkg_ver: str) -> list[dict[str, Any]]:
    comparison_id = _get_comparison_id(df, pkg_ver)
    if not comparison_id:
        return []
    return await _poll_package_comparison(session, comparison_id)


async def _load_assignment_controls(session, assignment_id: str) -> list[dict[str, Any]]:
    fa = await session.get(FrameworkAssignment, str(assignment_id))
    if not fa:
        return []
    return fa.sections or []


async def _fetch_from_package_merge(session, merge_doc_id: str) -> list[dict[str, Any]]:
    if not merge_doc_id:
        return []
    logger.info("[GAP-RUNNER] Trying to load from DeploymentPackageMerge: %s", merge_doc_id)
    pm = await session.get(DeploymentPackageMerge, merge_doc_id)
    if pm and isinstance(pm.controls, dict):
        controls = pm.controls.get("controls_data") or []
        logger.info("[GAP-RUNNER]  Loaded %s sections from DeploymentPackageMerge", len(controls))
        return controls
    logger.warning("[GAP-RUNNER]   DeploymentPackageMerge not found or invalid: %s", merge_doc_id)
    return []


async def _load_merged_controls(session, df: DeploymentFramework, pkg_ver: str) -> list[dict[str, Any]]:
    merge_doc_id = None  # type: ignore
    merged_controls_from_pkg = []  # type: ignore

    for pkg in df.packages or []:
        if isinstance(pkg, dict) and pkg.get("packageVersion") == pkg_ver:
            merge_doc_id = pkg.get("mergeDocument")
            merged_pkg_controls = pkg.get("mergedControls")
            if isinstance(merged_pkg_controls, dict):
                merged_controls_from_pkg = merged_pkg_controls.get("controls_data") or []
                logger.info(
                    "[GAP-RUNNER]  Loaded %s sections from package.mergedControls",
                    len(merged_controls_from_pkg),
                )
            else:
                logger.info(
                    "[GAP-RUNNER]   No mergedControls in package (type: %s)", type(merged_pkg_controls)
                )
            break

    if not merged_controls_from_pkg:  # type: ignore
        merged_controls_from_pkg = await _fetch_from_package_merge(session, merge_doc_id)  # type: ignore

    return merged_controls_from_pkg


def _extract_controls_from_section(section: dict) -> list[dict]:
    controls = []
    if isinstance(section, dict):
        for ctrl in section.get("controls") or []:
            if isinstance(ctrl, dict):
                controls.append(ctrl)
    return controls


def _build_merged_control_map(merge_controls: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    merged_control_map = {}
    for section in merge_controls:
        for ctrl in _extract_controls_from_section(section):
            ctrl_id = str(ctrl.get("id") or ctrl.get("Control_id") or "").strip().upper()
            if ctrl_id:
                merged_control_map[f"id:{ctrl_id}"] = ctrl
            ctrl_name = (ctrl.get("name") or "").strip().lower()
            if ctrl_name:
                merged_control_map[f"name:{ctrl_name}"] = ctrl

            dps_count = len(ctrl.get("deployment_points") or [])
            logger.info(
                "[GAP-RUNNER] 📌 Indexed control ID='%s', Name='%s' with %s DPs",
                ctrl_id,
                ctrl_name,
                dps_count,
            )
    return merged_control_map


def _extract_merged_dps(matched_merged: dict) -> list[dict[str, str]]:
    raw_dps = matched_merged.get("deployment_points") or []
    return [
        {"id": str(dp.get("id") or new_id()), "point": dp.get("name") or ""}
        for dp in raw_dps
        if isinstance(dp, dict)
    ]


def _match_merged_control(ctrl: dict, merged_control_map: dict) -> dict | None:
    ctrl_id = str(ctrl.get("id") or ctrl.get("Control_id") or "").strip().upper()
    ctrl_name_lower = (ctrl.get("name") or "").strip().lower()
    if f"id:{ctrl_id}" in merged_control_map:
        logger.info("[GAP-RUNNER]  Matched by ID '%s'", ctrl_id)
        return merged_control_map[f"id:{ctrl_id}"]
    if f"name:{ctrl_name_lower}" in merged_control_map:
        logger.info("[GAP-RUNNER]  Matched by Name '%s'", ctrl_name_lower)
        return merged_control_map[f"name:{ctrl_name_lower}"]
    logger.info("[GAP-RUNNER]   No match for ID '%s' or Name '%s'", ctrl_id, ctrl_name_lower)
    return None


def _matched_control_fields(matched: dict | None) -> tuple[str, str, str, list]:
    if not matched:
        return "", "", "", []
    return (
        str(matched.get("id") or ""),
        matched.get("name") or "",
        matched.get("description") or "",
        _extract_merged_dps(matched),
    )


def _format_assigned_dps(ctrl: dict) -> list[dict[str, str]]:
    return [
        {"id": str(dp.get("id") or new_id()), "point": dp.get("name") or ""}
        for dp in (ctrl.get("deployment_points") or [])
        if isinstance(dp, dict)
    ]


def _process_assignment_control_for_synthesis(ctrl: dict, merged_control_map: dict) -> dict | None:
    if not isinstance(ctrl, dict):
        return None

    matched = _match_merged_control(ctrl, merged_control_map)
    df_control_id, df_control_name, df_control_description, merged_dps = _matched_control_fields(matched)

    return {
        "assigned_framework_control_id": str(ctrl.get("id") or ""),
        "assigned_framework_control_name": ctrl.get("name") or "",
        "assigned_framework_control_description": ctrl.get("description") or "",
        "assigned_framework_deployment_points": _format_assigned_dps(ctrl),
        "deployment_framework_control_id": df_control_id,
        "deployment_framework_control_name": df_control_name,
        "deployment_framework_control_description": df_control_description,
        "deployment_framework_deployment_points": merged_dps,
        "comparison_score": 1.0 if df_control_id else 0.0,
    }


def _process_section_controls(section: dict, merged_control_map: dict) -> list[dict[str, Any]]:
    items = []
    for ctrl in section.get("controls") or []:
        customization = ctrl.get("customization") or {}
        if not customization.get("is_applicable", True):
            continue
        processed = _process_assignment_control_for_synthesis(ctrl, merged_control_map)
        if processed:
            items.append(processed)
    return items


async def _synthesize_comparison_sections(
    session, df: DeploymentFramework, pkg_ver: str, assignment_sections: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    merge_controls = await _load_merged_controls(session, df, pkg_ver)
    logger.info("[GAP-RUNNER] Total merged controls loaded: %s", len(merge_controls))

    if not assignment_sections and not merge_controls:
        return []

    merged_control_map = _build_merged_control_map(merge_controls)
    logger.info("[GAP-RUNNER]  Built index of %s merged controls", len(merged_control_map))

    comparison_sections = []
    for section in assignment_sections or []:
        if not isinstance(section, dict):
            continue

        items = _process_section_controls(section, merged_control_map)
        comparison_sections.append(
            {
                "id": section.get("id") or new_id(),
                "name": section.get("name") or "Section",
                "controls": items,
            }
        )
    return comparison_sections


def _score_dp_pair(
    af_idx: int,
    df_idx: int,
    context: DpScoreContext,
) -> float:
    if context.af_embeddings is not None and context.df_embeddings is not None:
        raw = _cosine(context.af_embeddings[af_idx], context.df_embeddings[df_idx])
    else:
        raw = _string_similarity(context.af_texts[af_idx], context.df_texts[df_idx])
    pct = raw * PERCENTAGE_SCALE if raw <= 1.0 else raw
    return round(pct, 2)


def _build_dp_score_grid(
    af_texts: list[str],
    df_texts: list[str],
    af_embeddings: list[list[float]] | None,
    df_embeddings: list[list[float]] | None,
) -> list[list[float]]:
    """Build N x M similarity matrix (0..100), falling back to _string_similarity when needed."""
    if af_embeddings is None or df_embeddings is None:
        logger.warning(
            "[GAP-RUNNER] Embeddings unavailable; using string similarity fallback for DP matching."
        )
    score_context = DpScoreContext(af_texts, df_texts, af_embeddings, df_embeddings)
    return [[_score_dp_pair(i, j, score_context) for j in range(len(df_texts))] for i in range(len(af_texts))]


async def _rerank_grid_with_cross_encoder(
    score_grid: list[list[float]],
    af_texts: list[str],
    df_texts: list[str],
) -> list[list[float]]:
    """Combine Bi-Encoder grid with Cross-Encoder scores using max(bi, ce) per DP pair."""
    if not score_grid or not df_texts:
        return score_grid
    pairs = [(a_txt, d_txt) for a_txt in af_texts for d_txt in df_texts]
    ce_scores = await _batch_cross_encode_scores(pairs)
    if not ce_scores or len(ce_scores) != len(pairs):
        return score_grid

    cols = len(df_texts)
    return [
        [round(max(row[j], ce_scores[i * cols + j]), 2) for j in range(cols)]
        for i, row in enumerate(score_grid)
    ]


def _best_match_pairs(score_grid: list[list[float]]) -> dict[int, tuple[float, int]]:
    """Select the highest-scoring deployment DP for each assigned DP row."""
    matched: dict[int, tuple[float, int]] = {}
    for af_idx, row in enumerate(score_grid):
        if not row:
            continue
        best_j = max(range(len(row)), key=row.__getitem__)
        matched[af_idx] = (round(float(row[best_j]), 2), best_j)
    return matched


async def _match_dps_best(
    assigned_dps: list[dict[str, Any]], deployment_dps: list[dict[str, Any]]
) -> list[tuple[dict[str, Any], float, str, str]]:
    """Match each assigned DP to its best deployment DP using Bi-Encoder + Cross-Encoder."""
    valid_af_dps = [dp for dp in assigned_dps if isinstance(dp, dict)]
    valid_df_dps = [dp for dp in deployment_dps if isinstance(dp, dict) and (dp.get("point") or "").strip()]

    if not valid_af_dps:
        return []
    if not valid_df_dps:
        return [(af_dp, 0.0, "", "") for af_dp in valid_af_dps]

    af_texts = [dp.get("point") or "" for dp in valid_af_dps]
    df_texts = [dp.get("point") or "" for dp in valid_df_dps]

    af_embeddings = await _batch_encode(af_texts)
    df_embeddings = await _batch_encode(df_texts)

    score_grid = _build_dp_score_grid(af_texts, df_texts, af_embeddings, df_embeddings)
    score_grid = await _rerank_grid_with_cross_encoder(score_grid, af_texts, df_texts)
    matched_pairs = _best_match_pairs(score_grid)

    results = []
    for i, af_dp in enumerate(valid_af_dps):
        if i not in matched_pairs:
            results.append((af_dp, 0.0, "", ""))
            continue
        score_pct, j = matched_pairs[i]
        results.append(
            (af_dp, score_pct, str(valid_df_dps[j].get("id") or ""), valid_df_dps[j].get("point") or "")
        )
    return results


def _not_assessed_dp_match(af_dp: dict[str, Any], comparison_score: float) -> dict[str, Any]:
    return {
        "assignment_dp": {"id": str(af_dp.get("id") or ""), "point": af_dp.get("point") or ""},
        "deployment_dp": None,
        "implementation_status": "not-assessed",
        "gap_score": FULL_GAP_SCORE,
        "comparison_score": comparison_score,
        "similarity_score": 0.0,
        "reviewComment": "",
    }


def _build_dp_match_result(
    af_dp: dict[str, Any],
    best_dp_score: float,
    best_df_dp_id: str,
    best_df_dp_text: str,
    context: DpMatchContext,
) -> dict[str, Any]:
    """Build DP gap record; classify matched-control DPs directly via configured thresholds."""
    af_dp_id = str(af_dp.get("id") or "")
    af_dp_text = af_dp.get("point") or ""

    if not best_df_dp_id:
        logger.info("  [DP-NOT-ASSESSED] AF DP '%s' (%s...) -> no DF DPs", af_dp_id, af_dp_text[:50])
        return _not_assessed_dp_match(af_dp, context.comparison_score)

    impl_status = _status_for_score(best_dp_score / PERCENTAGE_SCALE, context.thresholds)
    logger.info(
        "  [DP-MATCH] AF DP '%s' (%s...) matched with DF Control '%s' DP '%s' (%s...) | Score: %s%% | Status: %s",
        af_dp_id,
        af_dp_text[:50],
        context.df_control_name,
        best_df_dp_id,
        best_df_dp_text[:50],
        best_dp_score,
        impl_status,
    )
    return {
        "assignment_dp": {"id": af_dp_id, "point": af_dp_text},
        "deployment_dp": {"id": best_df_dp_id, "point": best_df_dp_text},
        "implementation_status": impl_status,
        "gap_score": round(max(0.0, PERCENTAGE_SCALE - best_dp_score) / PERCENTAGE_SCALE, 4),
        "comparison_score": context.comparison_score,
        "similarity_score": round(best_dp_score, 2),
        "reviewComment": "",
    }


async def _process_control_item(item: dict, section_id: str, section_name: str, thresholds: dict) -> dict:
    control = _prepare_control_item(item, section_id, section_name)
    if not control.deployment_control or not control.raw_deployment_dps:
        return {
            "assignment_control": control.assignment_control,
            "deployment_control": control.deployment_control,
            "dp_matches": [
                _not_assessed_dp_match(af_dp, control.comparison_score) for af_dp in control.assigned_dps
            ],
        }

    logger.info("[GAP-RUNNER] DP comparison for control: %s", control.assignment_control["name"])
    logger.info(
        "  Assigned DPs: %s, Deployment DPs: %s",
        len(control.assigned_dps),
        len(control.raw_deployment_dps),
    )

    matches = await _match_dps_best(control.assigned_dps, control.raw_deployment_dps)
    match_context = DpMatchContext(control.comparison_score, control.deployment_control["name"], thresholds)
    dp_matches = [
        _build_dp_match_result(af_dp, score, df_dp_id, df_dp_text, match_context)
        for af_dp, score, df_dp_id, df_dp_text in matches
    ]

    return {
        "assignment_control": control.assignment_control,
        "deployment_control": control.deployment_control,
        "dp_matches": dp_matches,
    }


def _prepare_control_item(item: dict, section_id: str, section_name: str) -> ControlItem:
    assigned_id = str(item.get("assigned_framework_control_id", ""))
    assigned_name = str(item.get("assigned_framework_control_name", ""))
    assigned_desc = str(item.get("assigned_framework_control_description", ""))
    df_control_id = str(item.get("deployment_framework_control_id", ""))
    return ControlItem(
        assigned_dps=item.get("assigned_framework_deployment_points")
        or [{"id": new_id(), "point": "General"}],
        raw_deployment_dps=item.get("deployment_framework_deployment_points") or [],
        comparison_score=float(item.get("comparison_score") or 0) if df_control_id else 0.0,
        assignment_control={
            "id": assigned_id,
            "name": assigned_name,
            "section_id": section_id,
            "section_name": section_name,
            "description": assigned_desc,
        },
        deployment_control=(
            {
                "id": df_control_id,
                "name": str(item.get("deployment_framework_control_name", "")),
            }
            if df_control_id
            else None
        ),
    )


async def _calculate_gap_results(
    comparison_sections: list[dict[str, Any]], thresholds: dict[str, Any]
) -> list[dict[str, Any]]:
    """Calculate gap results with DP-to-DP semantic similarity comparison."""
    logger.info("[GAP-RUNNER] Processing comparison sections for gap analysis...")
    logger.info("[GAP-RUNNER] Running DP-to-DP semantic similarity comparison...")

    gap_results = []

    for section in comparison_sections:
        if not isinstance(section, dict):
            continue
        section_id = section.get("id") or ""
        section_name = section.get("name") or ""

        for item in section.get("controls") or []:
            if not isinstance(item, dict):
                continue

            control_match = await _process_control_item(item, section_id, section_name, thresholds)
            if control_match:
                gap_results.append(control_match)

    logger.info("[GAP-RUNNER] Completed DP-to-DP comparisons: %s controls processed", len(gap_results))
    return gap_results


async def _save_gap_analysis_result(session, save_data: GapAnalysisSaveData) -> PackageGapAnalysis:
    logger.info("[GAP-RUNNER] Saving gap analysis result...")
    gap_payload = {
        "status": "completed",
        "message": "Gap analysis completed",
        "timestamp": _iso(),
        "deployment_gap_results": save_data.gap_results,
        "deployment_framework_id": save_data.df_id,
        "framework_assignment_id": str(save_data.framework_assignment_id),
        "package_version": save_data.pkg_ver,
    }

    pga = None
    if save_data.gap_id:
        pga = await session.get(PackageGapAnalysis, save_data.gap_id)
        if pga:
            logger.info("[GAP-RUNNER] Found PackageGapAnalysis by gap_id, updating")
            pga.gapAnalysis = gap_payload
            pga.deploymentFrameworkId = save_data.df_id
            pga.updatedAt = _utcnow()
            session.add(pga)
        else:
            logger.warning("[GAP-RUNNER] PackageGapAnalysis with gap_id=%s not found", save_data.gap_id)

    if not pga:
        logger.warning("[GAP-RUNNER] No PackageGapAnalysis found, creating new")
        pga = PackageGapAnalysis(
            id=new_id(), deploymentFrameworkId=save_data.df_id, fileHashes=[], gapAnalysis=gap_payload
        )
        session.add(pga)

    await session.flush()
    logger.info("[GAP-RUNNER] Updated PackageGapAnalysis: %s", pga.id)

    logger.info("[GAP-RUNNER] Updating deployment framework packages...")
    df = await session.get(DeploymentFramework, save_data.df_id)
    if df:
        packages = list(df.packages or [])
        for i, pkg in enumerate(packages):
            if isinstance(pkg, dict) and pkg.get("packageVersion") == save_data.pkg_ver:
                pkg = dict(pkg)
                pkg["gapAnalysis"] = pga.id
                packages[i] = pkg
                break
        df.packages = packages
        session.add(df)
        await session.flush()
        logger.info("[GAP-RUNNER] Updated deployment framework packages")
    return pga


async def _save_failure_status(gap_id: str | None, exc: Exception):
    try:
        async with session_scope() as session:
            if gap_id:
                pga = await session.get(PackageGapAnalysis, str(gap_id))
                if pga:
                    pga.gapAnalysis = {
                        "status": "failed",
                        "message": f"Gap analysis failed: {exc!s}",
                        "timestamp": _iso(),
                        "deployment_gap_results": [],
                    }
                    session.add(pga)
                    await session.commit()
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
        logger.exception("[GAP-RUNNER-ERROR] Failed to update failure status")


async def _load_gap_run_sections(session, run: GapRun, df: DeploymentFramework, fa_id: str):
    comparison_sections = await _load_comparison_grouped(session, df, run.pkg_ver)
    logger.info("[GAP-RUNNER] Loaded %s comparison sections", len(comparison_sections))
    if comparison_sections:
        return comparison_sections

    logger.info("[GAP-RUNNER] Synthesizing comparison sections from latest merge...")
    assignment_sections = await _load_assignment_controls(session, fa_id)
    comparison_sections = await _synthesize_comparison_sections(session, df, run.pkg_ver, assignment_sections)
    if not comparison_sections:
        logger.error("No comparison results or controls available for gap analysis")
    return comparison_sections


async def _process_gap_run(run: GapRun, started: datetime) -> GapRunResult | None:
    async with session_scope() as session:
        logger.info("[GAP-RUNNER] Loading deployment framework...")
        df = await session.get(DeploymentFramework, run.df_id)
        if not df:
            logger.error("DeploymentFramework not found with id: %s", run.df_id)
            return None

        fa_id = run.framework_assignment_id or df.assignedFrameworkId or df.frameworkId
        if not fa_id:
            logger.error("No assignedFrameworkId or frameworkId found")
            return None

        framework_assignment_id = str(fa_id)
        logger.info("[GAP-RUNNER] Resolved framework_assignment_id: %s", fa_id)
        logger.info("[GAP-RUNNER] Loading gap configuration...")
        thresholds = await _load_gap_config(session)
        await _log_gap_models_and_thresholds(thresholds)

        logger.info("[GAP-RUNNER] Loading comparison results...")
        comparison_sections = await _load_gap_run_sections(session, run, df, framework_assignment_id)
        if not comparison_sections:
            return None

        logger.info("[GAP-RUNNER] Starting DP-to-DP matching...")
        gap_results = await _calculate_gap_results(comparison_sections, thresholds)
        save_data = GapAnalysisSaveData(
            run.df_id, framework_assignment_id, run.pkg_ver, run.gap_id, gap_results
        )
        pga = await _save_gap_analysis_result(session, save_data)
        await _commit_and_verify_gap(session, pga)
        elapsed = (_utcnow() - started).total_seconds()
        return GapRunResult(framework_assignment_id, gap_results, str(pga.id), elapsed)


async def _commit_and_verify_gap(session, pga: PackageGapAnalysis) -> None:
    logger.info("[GAP-RUNNER] Committing all changes to database...")
    await session.commit()
    logger.info("[GAP-RUNNER] All changes committed successfully")
    logger.info("[GAP-RUNNER] Verifying update - fresh query from database...")
    verified_pga = await session.get(PackageGapAnalysis, pga.id)
    if verified_pga and verified_pga.gapAnalysis:
        status_in_db = verified_pga.gapAnalysis.get("status", "unknown")
        results_count = len(verified_pga.gapAnalysis.get("deployment_gap_results", []))
        logger.info("[GAP-RUNNER] Verified in database:")
        logger.info("  Status: %s", status_in_db)
        logger.info("  Results count: %s", results_count)
    else:
        logger.warning("[GAP-RUNNER] Could not verify - record not found after commit")


def _log_gap_success(run: GapRun, result: GapRunResult) -> None:
    logger.info("%s", "=" * 80)
    logger.info("[GAP-RUNNER-SUCCESS] Gap analysis complete!")
    logger.info("  Deployment Framework ID: %s", run.df_id)
    logger.info("  Package Version: %s", run.pkg_ver)
    logger.info("  Framework Assignment ID: %s", result.framework_assignment_id)
    logger.info("  Total Gap Results: %s", len(result.gap_results))
    logger.info("  Processing Time: %.2fs", result.elapsed)
    logger.info("[GAP-RUNNER-SAVED] Data saved to: PackageGapAnalysis table")
    logger.info("%s", "=" * 80)


async def run_gap(
    df_id: str, pkg_ver: str, framework_assignment_id: str | None = None, gap_id: str | None = None
) -> None:
    """
    Run gap analysis processing.

    Args:
        df_id: Deployment framework ID
        pkg_ver: Package version
        framework_assignment_id: Framework assignment ID
        gap_id: The specific PackageGapAnalysis record ID created by POST endpoint
    """
    run = GapRun(
        df_id=str(df_id).strip(),
        pkg_ver=str(pkg_ver).strip(),
        framework_assignment_id=framework_assignment_id,
        gap_id=str(gap_id).strip() if gap_id else None,
    )
    started = _utcnow()

    logger.info("=" * 80)
    logger.info("[GAP-RUNNER] Starting gap analysis processing")
    logger.info("  Deployment Framework ID: %s", run.df_id)
    logger.info("  Package Version: %s", run.pkg_ver)
    logger.info("  Framework Assignment ID: %s", run.framework_assignment_id)
    logger.info("=" * 80)

    try:
        result = await _process_gap_run(run, started)
        if result is not None:
            _log_gap_success(run, result)

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.error("%s", "=" * 80)
        logger.error("[GAP-RUNNER-ERROR] run_gap failed!")
        logger.error("  Deployment Framework ID: %s", run.df_id)
        logger.error("  Package Version: %s", run.pkg_ver)
        logger.exception("  Error")
        logger.error("%s", "=" * 80)
        logger.exception("run_gap exception traceback:")
        await _save_failure_status(run.gap_id, exc)
