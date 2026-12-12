"""Compliance decision helpers used by the compliance evaluation runner."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from vora_shared.config import get_settings
from vora_shared.ids import new_id
from vora_shared.models import DeploymentComplianceAnalysis, DeploymentComplianceAnalysisResult

from app.services.agent_runner_evidence import EvidenceSearchRequest, collect_best_evidence
from app.services.agent_runner_support import (
    LLM_CONTEXT_EXCERPT_CHARS,
    LLM_EXCERPT_LEAD_CHARS,
    LLMAnalysisRequest,
    LLMControlContext,
    RecommendationOptions,
    analyze_with_llm_async,
    compute_dp_compliance_score,
    generate_recommendation,
    get_agent_name_for_control,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EvidenceCandidate:
    evidence: Any
    similarity: float
    matched_item: dict[str, Any] | None = None


@dataclass(frozen=True)
class ComplianceDecisionRequest:
    evidence: EvidenceCandidate
    deployment_point: str
    control_id: str
    control: dict[str, Any]
    agent_name: str
    config: dict[str, Any]


@dataclass(frozen=True)
class DeploymentPointEvaluationRequest:
    deployment_point: dict[str, Any]
    control: dict[str, Any]
    agent_name: str
    context_or_contexts: Any
    config: dict[str, Any]
    embeddings: dict[str, Any] | None = None


@dataclass(frozen=True)
class ComplianceAnalysisUpsert:
    session: Any
    deployment_document: Any
    deployment_framework: Any
    package_version: str
    content_hash: str
    analysis_results: dict[str, Any]
    result_id: str
    deployment_document_ids: list[str] | None = None
    complete: bool = False


@dataclass(frozen=True)
class ControlEvaluationRequest:
    control: dict[str, Any]
    control_semaphore: asyncio.Semaphore
    deployment_point_semaphore: asyncio.Semaphore
    context_or_contexts: Any
    config: dict[str, Any]
    framework: Any
    embeddings: dict[str, Any] | None = None


def _resolve_compliance_thresholds(config: dict) -> tuple[float, float, float, float]:
    settings = get_settings()
    return (
        float(config["sim_high"]) if config.get("sim_high") is not None else settings.compliance_sim_high,
        (
            float(config["sim_medium"])
            if config.get("sim_medium") is not None
            else settings.compliance_sim_medium
        ),
        float(config["sim_low"]) if config.get("sim_low") is not None else settings.compliance_sim_low,
        (
            float(config["score_high"])
            if config.get("score_high") is not None
            else settings.compliance_score_high
        )
        * 100.0,
    )


def _classify_llm_outcome(
    similarity: float,
    relevant: bool,
    llm_conf: str,
    sim_medium: float,
    sim_high: float,
) -> tuple[str, str]:
    if similarity < sim_medium:
        return "not-compliant", "low"
    if similarity >= sim_high:
        return ("compliant", "high") if relevant else ("not-compliant", "low")
    conf = "medium" if llm_conf == "high" else llm_conf
    return ("compliant" if relevant else "not-compliant"), conf


def _build_llm_evidence_text(best_evidence: Any, matched_item: dict[str, Any] | None) -> str:
    """Include a centered control description window alongside matched DP summary for LLM checks."""
    primary = str(best_evidence or "").strip()
    ctrl_desc = (
        str(matched_item.get("control_description") or "").strip() if isinstance(matched_item, dict) else ""
    )
    if not ctrl_desc or ctrl_desc.lower() in primary.lower():
        return primary
    pos = ctrl_desc.lower().find(primary[:40].lower()) if primary else -1
    if pos >= 0:
        start = max(0, pos - LLM_EXCERPT_LEAD_CHARS)
        excerpt = ctrl_desc[start : start + LLM_CONTEXT_EXCERPT_CHARS].strip()
    else:
        excerpt = ctrl_desc[:LLM_CONTEXT_EXCERPT_CHARS].strip()
    return f"Matched Point: {primary}\n\nControl Evidence Details:\n{excerpt}"


async def _decide_compliance(request: ComplianceDecisionRequest) -> tuple[str, str, str, str, bool]:
    sim_high, sim_medium, sim_low, sim_full = _resolve_compliance_thresholds(request.config)
    similarity = request.evidence.similarity

    if similarity >= sim_full:
        reason = (
            f"High confidence evidence match ({similarity:.1f}% similarity) found " "in deployment document."
        )
        rec = generate_recommendation(
            confidence="high",
            dp_text=request.deployment_point,
            reason=reason,
            options=RecommendationOptions(
                relevant=True,
                similarity=similarity,
                sim_high=sim_high,
                sim_medium=sim_medium,
                sim_low=sim_low,
                sim_full=sim_full,
            ),
        )
        return "compliant", reason, "high", rec, True

    if similarity < sim_low or not request.evidence.evidence:
        reason = "No matching evidence found in the uploaded deployment document(s)."
        rec = generate_recommendation(
            confidence="low",
            dp_text=request.deployment_point,
            reason=reason,
            options=RecommendationOptions(
                relevant=False,
                similarity=similarity,
                sim_high=sim_high,
                sim_medium=sim_medium,
                sim_low=sim_low,
                sim_full=sim_full,
            ),
        )
        return "not-assessed", reason, "low", rec, False

    llm_evidence = _build_llm_evidence_text(request.evidence.evidence, request.evidence.matched_item)
    logger.debug(
        "[COMPLIANCE-TASK] [LLM-CALL] Invoking Qwen LLM for borderline control %s | DP: %s (Similarity: %.1f%%)",
        request.control_id,
        request.deployment_point,
        similarity,
    )
    result = await analyze_with_llm_async(
        LLMAnalysisRequest(
            openai_key=request.config["openai_key"],
            openai_base=request.config["openai_base"],
            model_name=request.config["model_name"],
            text=llm_evidence,
            control=LLMControlContext(
                control_id=request.control_id,
                control_name=request.control.get("name") or "",
                control_description=request.control.get("description", ""),
                deployment_point=request.deployment_point,
                agent_name=request.agent_name,
            ),
        )
    )
    relevant = bool(result.get("relevant", False))
    reason = result.get("reason", "No reason provided")
    llm_conf = str(result.get("confidence", "low")).lower().strip()
    status, conf = _classify_llm_outcome(similarity, relevant, llm_conf, sim_medium, sim_high)
    if relevant and status != "compliant":
        relevant = False
        reason = (
            f"Matched evidence ({similarity:.1f}% similarity) is below the {sim_medium:.0f}% "
            "verification threshold and does not sufficiently substantiate the full requirement."
        )
    rec = generate_recommendation(
        confidence=conf,
        dp_text=request.deployment_point,
        reason=reason,
        options=RecommendationOptions(
            relevant=status == "compliant",
            similarity=similarity,
            sim_high=sim_high,
            sim_medium=sim_medium,
            sim_low=sim_low,
            sim_full=sim_full,
        ),
    )
    return status, reason, conf, rec, relevant


async def _evaluate_dp(request: DeploymentPointEvaluationRequest) -> dict[str, Any] | None:
    dp_id = request.deployment_point.get("id")
    dp_text = request.deployment_point.get("name")
    if not dp_id or not dp_text:
        return None
    control_id = request.control.get("id")

    all_contexts = (
        request.context_or_contexts
        if isinstance(request.context_or_contexts, list)
        else [request.context_or_contexts]
    )
    logger.debug(
        "[COMPLIANCE-TASK] [DP-CHECK] Target Requirement: %s | '%s' across %s documents",
        dp_id,
        dp_text,
        len(all_contexts),
    )

    best_evidence, similarity, best_matched_item, _best_match_type = await collect_best_evidence(
        EvidenceSearchRequest(
            contexts=all_contexts,
            deployment_point_id=dp_id,
            deployment_point=dp_text,
            control_id=str(control_id or ""),
            similarity_low=request.config["sim_low"],
            semantic_similarity_min=request.config["sim_semantic_min"],
            target_embedding=request.embeddings.get(dp_text) if request.embeddings else None,
        )
    )

    decision = await _decide_compliance(
        ComplianceDecisionRequest(
            evidence=EvidenceCandidate(
                evidence=best_evidence,
                similarity=similarity,
                matched_item=best_matched_item,
            ),
            deployment_point=dp_text,
            control_id=str(control_id or ""),
            control=request.control,
            agent_name=request.agent_name,
            config=request.config,
        )
    )
    return _build_dp_record(
        dp_id,
        dp_text,
        request,
        DeploymentPointMatch(
            decision=decision,
            similarity=similarity,
            matched_item=best_matched_item,
        ),
    )


@dataclass(frozen=True)
class DeploymentPointMatch:
    decision: tuple[str, str, str, str, bool]
    similarity: float
    matched_item: dict[str, Any] | None


def _build_dp_record(
    dp_id: str,
    dp_text: str,
    request: DeploymentPointEvaluationRequest,
    match: DeploymentPointMatch,
) -> dict[str, Any]:
    status, reason, confidence, recommendation, relevant = match.decision
    return {
        "dp_id": dp_id,
        "deployment_point": dp_text,
        "llm_analysis": {
            "relevant": relevant,
            "reason": reason,
            "agent_name": request.agent_name,
            "confidence": confidence,
            "recommendation": recommendation,
        },
        "match_percentage": match.similarity,
        "compliance_score": compute_dp_compliance_score(status, match.similarity, request.config),
        "compliance_status": status,
        "processedAt": datetime.now(UTC).isoformat(),
        "updatedAt": datetime.now(UTC).isoformat(),
        "matched_evidence": (
            {
                "dp_id": match.matched_item.get("id"),
                "dp_name": match.matched_item.get("name"),
                "control_id": match.matched_item.get("control_id"),
                "control_name": match.matched_item.get("control_name"),
                "section_id": match.matched_item.get("section_id"),
                "section_name": match.matched_item.get("section_name"),
                "document_id": match.matched_item.get("document_id"),
                "file_name": match.matched_item.get("file_name"),
                "file_path": match.matched_item.get("file_path"),
                "file_source": match.matched_item.get("file_source"),
            }
            if match.matched_item
            else None
        ),
    }


def build_final_analysis(all_control_results: list) -> dict:
    """Build complete analysis_results JSON from all evaluated controls."""
    sections_map: dict[str, Any] = {}
    for section, ctrl, records in all_control_results:
        if not records:
            continue
        sec_id = section.get("id") or "default"
        if sec_id not in sections_map:
            sections_map[sec_id] = {
                "section_id": sec_id,
                "section_name": section.get("name") or "Compliance Controls",
                "controls": [],
            }
        sections_map[sec_id]["controls"].append(
            {"control_id": ctrl.get("id"), "control_name": ctrl.get("name"), "deployment_points": records}
        )

    return {
        "sections": list(sections_map.values()),
    }


def _requires_attention(point: dict[str, Any]) -> bool:
    llm_analysis = point.get("llm_analysis") or {}
    confidence = str(llm_analysis.get("confidence") or "").lower()
    recommendation = str(llm_analysis.get("recommendation") or "").lower()
    return (
        confidence in ("low", "medium")
        or point.get("compliance_status") == "not-compliant"
        or any(
            phrase in recommendation for phrase in ("action required", "needs review", "requires attention")
        )
    )


async def _resolve_daily_child(
    session: Any,
    parent: DeploymentComplianceAnalysis,
    result_id: str,
    analysis_results: dict[str, Any],
    now: datetime,
) -> tuple[DeploymentComplianceAnalysisResult, bool]:
    """Return today's existing child row (if any) or create a new daily snapshot row."""
    today_prefix = now.date().isoformat()
    history = list(parent.resultHistory or [])
    today_idx = next(
        (
            idx
            for idx in range(len(history) - 1, -1, -1)
            if str(history[idx].get("createdAt") or "").startswith(today_prefix)
        ),
        None,
    )
    target_id = history[today_idx]["resulthistoryId"] if today_idx is not None else result_id
    child = await session.get(DeploymentComplianceAnalysisResult, target_id)
    if child is None:
        child = DeploymentComplianceAnalysisResult(
            id=result_id,
            status="processing",
            isImmutable=False,
            resultData=analysis_results,
            createdAt=now,
            updatedAt=now,
        )
        session.add(child)
        parent.resultHistory = [
            *history,
            {"resulthistoryId": child.id, "createdAt": now.isoformat()},
        ]
        return child, False

    # Same-day re-run updates today's single snapshot; only exact duplicate checkpoint on completed row is skipped.
    if target_id == result_id and (child.isImmutable or child.status == "completed"):
        return child, True

    child.resultData = analysis_results
    child.status = "processing"
    child.isImmutable = False
    child.createdAt = now
    child.updatedAt = now
    if today_idx is not None:
        history[today_idx] = {"resulthistoryId": child.id, "createdAt": now.isoformat()}
        parent.resultHistory = history
    return child, False


async def upsert_compliance_analysis(
    request: ComplianceAnalysisUpsert,
) -> None:
    """Persist a daily run snapshot (1 latest per UTC day) and update parent history atomically."""
    now = datetime.now(UTC)
    session = request.session
    dd = request.deployment_document
    df = request.deployment_framework
    fw_ver = df.frameworkVersion or df.currentPackageVersion or "1.0.0"

    doc_ids_list = request.deployment_document_ids or ([dd.id] if hasattr(dd, "id") else [])

    await session.execute(
        pg_insert(DeploymentComplianceAnalysis)
        .values(
            id=new_id(),
            tenantId=getattr(df, "tenantId", getattr(dd, "tenantId", "unknown")),
            deploymentDocumentIds=doc_ids_list,
            deploymentFrameworkId=df.id,
            packageVersion=request.package_version,
            status="processing",
            contentHash=request.content_hash,
            resultHistory=[],
            createdAt=now,
            updatedAt=now,
        )
        .on_conflict_do_nothing(index_elements=["deploymentFrameworkId", "packageVersion"])
    )
    parent = (
        await session.execute(
            select(DeploymentComplianceAnalysis)
            .where(
                DeploymentComplianceAnalysis.deploymentFrameworkId == df.id,
                DeploymentComplianceAnalysis.packageVersion == request.package_version,
            )
            .with_for_update()
        )
    ).scalar_one()
    child, should_skip = await _resolve_daily_child(
        session, parent, request.result_id, request.analysis_results, now
    )
    if should_skip:
        logger.info("[COMPLIANCE-TASK] Ignoring duplicate write to immutable result %s", child.id)
        return
    sections = request.analysis_results.get("sections", [])
    controls = [control for section in sections for control in section.get("controls", [])]
    dps = [dp for control in controls for dp in control.get("deployment_points", [])]
    statuses = [dp.get("compliance_status") for dp in dps]
    child.totalControls = len(controls)
    child.totalDeploymentPoints = len(dps)
    child.compliantCount = statuses.count("compliant")
    child.notCompliantCount = statuses.count("not-compliant")
    child.notAssessedCount = statuses.count("not-assessed")
    child.requiresAttentionCount = sum(_requires_attention(dp) for dp in dps)
    child.compliancePercentage = (child.compliantCount / len(dps) * 100) if dps else 0.0
    scores = [float(dp.get("compliance_score") or 0) for dp in dps]
    child.averageComplianceScore = sum(scores) / len(scores) if scores else 0.0
    if request.complete:
        child.status = "completed"
        child.isImmutable = True
        parent.status = "processed"
    else:
        parent.status = "processing"
    parent.deploymentDocumentIds = doc_ids_list
    parent.contentHash = request.content_hash
    parent.updatedAt = now
    total_controls = len(controls)
    logger.info(
        "[COMPLIANCE-TASK] [DATABASE-SAVE] Saved compliance result: content_hash=%s | framework_version=%s | controls=%s",
        request.content_hash,
        fw_ver,
        total_controls,
    )


async def mark_compliance_analysis_failed(
    session: Any,
    result_id: str,
    deployment_framework_id: str,
    package_version: str,
) -> None:
    """Mark an incomplete run failed while retaining its history reference and partial snapshot."""
    child = await session.get(DeploymentComplianceAnalysisResult, result_id)
    if child is None:
        return
    parent = (
        await session.execute(
            select(DeploymentComplianceAnalysis)
            .where(
                DeploymentComplianceAnalysis.deploymentFrameworkId == deployment_framework_id,
                DeploymentComplianceAnalysis.packageVersion == package_version,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if child.isImmutable or child.status == "completed":
        return
    child.status = "failed"
    child.isImmutable = False
    child.updatedAt = datetime.now(UTC)
    if parent:
        parent.status = "error"
        parent.updatedAt = datetime.now(UTC)
    await session.commit()


async def process_control(request: ControlEvaluationRequest):
    """Evaluate a single control and return (control, records) — no DB writes here."""
    async with request.control_semaphore:
        control = request.control
        control_id, dps = control.get("id"), control.get("deployment_points") or []
        logger.debug(
            "[COMPLIANCE-TASK] [CONTROL-START] Evaluating Control: %s - '%s' | Total Target DPs: %s",
            control_id,
            control.get("name"),
            len(dps),
        )
        if not control_id or not dps:
            logger.warning(
                "[COMPLIANCE-TASK] [CONTROL-SKIP] Skipping %s - No deployment points configured.", control_id
            )
            return control, []
        agent = get_agent_name_for_control(control_id, request.framework.frameworkCode)
        logger.debug("[COMPLIANCE-TASK] [CONTROL-AGENT] Mapped to Agent: '%s'", agent)

        async def _bounded_evaluate_dp(dp):
            async with request.deployment_point_semaphore:
                return await _evaluate_dp(
                    DeploymentPointEvaluationRequest(
                        deployment_point=dp,
                        control=control,
                        agent_name=agent,
                        context_or_contexts=request.context_or_contexts,
                        config=request.config,
                        embeddings=request.embeddings,
                    )
                )

        results = await asyncio.gather(*(_bounded_evaluate_dp(dp) for dp in dps))
        records = [item for item in results if item]
        logger.debug(
            "[COMPLIANCE-TASK] [DATABASE-SAVE] Saved Control: %s with %s DPs", control_id, len(records)
        )
        return control, records
