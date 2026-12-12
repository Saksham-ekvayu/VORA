import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentComplianceAnalysisResult,
    FrameworkAssignment,
    PackageGapAnalysis,
)
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import error, forbidden, not_found, paginated, server_error, success
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST
from vora_shared.security import RequestContext, get_context
from vora_shared.validators import validate_text_input

from app.helpers.common import to_naive_utc
from app.helpers.org_auditor import (
    ReviewerFeedbackPath,
    build_auditor_analytics_response,
    build_compliance_report_page,
    build_compliance_report_pdf,
    build_critical_gaps_response,
    build_extra_controls_response,
    build_overall_protection_page,
    find_deployment_point,
    get_dashboard_deployment_frameworks,
    get_latest_packages,
    get_nested,
    get_reviewer_feedback_path,
    group_analyses_by_package,
    load_auditor_analytics_sources,
    load_compliance_history_views,
    load_compliance_report_sources,
    process_gap_analyses,
    summarize_package_analysis,
)
from app.schemas.org_auditor import (
    AuditorDateRange,
    ComplianceHistoryQuery,
    ComplianceReportDownloadQuery,
    ComplianceReportListQuery,
    ComplianceTrendsQuery,
    CriticalGapsQuery,
    DeploymentComplianceChartsQuery,
    ExtraControlsQuery,
    OverallProtectionQuery,
    ReviewerFeedbackBody,
)

router = APIRouter(tags=["org-auditor-dashboard"])
logger = logging.getLogger(__name__)


@router.get("/analytics")
async def get_internal_auditor_dashboard_analytics(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[AuditorDateRange, Query()],
):
    try:
        async with session_scope() as session:
            sources = await load_auditor_analytics_sources(
                session, ctx, to_naive_utc(filters.start_date), to_naive_utc(filters.end_date)
            )
            response_data = build_auditor_analytics_response(sources)

        return success(response_data, message=msg.DASHBOARD_MESSAGES["INTERNAL_AUDITOR_ANALYTICS_SUCCESS"])

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in internal auditor dashboard analytics")
        return server_error(msg.DASHBOARD_MESSAGES["INTERNAL_AUDITOR_ANALYTICS_FAILED"])


@router.get("/compliance/report/download")
async def download_internal_auditor_compliance_report(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[ComplianceReportDownloadQuery, Query()],
):
    try:
        async with session_scope() as session:
            sources = await load_compliance_report_sources(session, ctx)
            pdf_bytes = build_compliance_report_pdf(sources, filters)
        headers = {"Content-Disposition": "attachment; filename=compliance_report.pdf"}
        return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error downloading internal auditor dashboard compliance report")
        return server_error(msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_PDF_FAILED"])


@router.get("/compliance/all")
async def get_internal_auditor_compliance_report_all(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[ComplianceReportListQuery, Query()],
):
    try:
        start_date_utc = to_naive_utc(filters.start_date)
        end_date_utc = to_naive_utc(filters.end_date)

        async with session_scope() as session:
            sources = await load_compliance_report_sources(session, ctx, start_date_utc, end_date_utc)
            response = build_compliance_report_page(sources, filters)
        return response

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in internal auditor dashboard all compliance report")
        return server_error(msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_FAILED"])


@router.get("/compliance/history")
async def get_compliance_run_history(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[ComplianceHistoryQuery, Query()],
):
    """List completed historical runs from frameworks visible to the caller."""
    try:
        async with session_scope() as session:
            frameworks = await get_dashboard_deployment_frameworks(session, ctx)
            framework_ids = [framework.id for framework in frameworks]
            parents = []
            if framework_ids:
                statement = select(DeploymentComplianceAnalysis).where(
                    DeploymentComplianceAnalysis.tenantId == ctx.tenant_id,
                    DeploymentComplianceAnalysis.deploymentFrameworkId.in_(framework_ids),
                )
                parents = list((await session.execute(statement)).scalars().all())
            views = await load_compliance_history_views(
                session,
                parents,
                to_naive_utc(filters.start_date),
                to_naive_utc(filters.end_date),
                include_result_data=False,
            )
            framework_by_id = {framework.id: framework for framework in frameworks}
            runs = [
                {
                    "resultId": view.resultId,
                    "analysisId": view.id,
                    "deploymentFrameworkId": view.deploymentFrameworkId,
                    "frameworkName": getattr(
                        framework_by_id.get(view.deploymentFrameworkId), "frameworkName", "Unknown framework"
                    ),
                    "frameworkVersion": getattr(
                        framework_by_id.get(view.deploymentFrameworkId), "frameworkVersion", ""
                    ),
                    "packageVersion": view.packageVersion,
                    "createdAt": view.createdAt.isoformat(),
                    "status": "completed",
                    "totalControls": view.totalControls,
                    "totalDeploymentPoints": view.totalDeploymentPoints,
                    "compliantCount": view.compliantCount,
                    "notCompliantCount": view.notCompliantCount,
                    "notAssessedCount": view.notAssessedCount,
                    "requiresAttentionCount": view.requiresAttentionCount,
                    "compliancePercentage": view.compliancePercentage,
                }
                for view in views
            ]
        runs.sort(key=lambda run: run["createdAt"], reverse=True)
        # Keep only the latest completed snapshot per UTC day per framework
        seen_day_fw: set[tuple[str, str]] = set()
        daily_runs = []
        for run in runs:
            pair = (run["deploymentFrameworkId"], str(run["createdAt"])[:10])
            if pair in seen_day_fw:
                continue
            seen_day_fw.add(pair)
            daily_runs.append(run)
        runs = daily_runs
        if filters.page is not None or filters.limit is not None:
            page = clamp_page(filters.page or 1)
            limit = clamp_limit(filters.limit or 20)
            total = len(runs)
            sliced = runs[(page - 1) * limit : page * limit]
            return paginated(
                sliced,
                build_pagination_meta(page, limit, total),
                message=msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_SUCCESS"],
            )
        return success(runs, message=msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_SUCCESS"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error loading compliance run history")
        return server_error(msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_FAILED"])


def _aggregate_daily_trend_points(views: list) -> list[dict]:
    """Keep the latest completed run per UTC calendar day per framework and aggregate counts."""
    latest_per_day_fw: dict[tuple[str, str], object] = {}
    for view in views:
        day_key = view.createdAt.date().isoformat()
        pair = (day_key, str(view.deploymentFrameworkId))
        prev = latest_per_day_fw.get(pair)
        if prev is None or view.createdAt > getattr(prev, "createdAt", view.createdAt):
            latest_per_day_fw[pair] = view

    by_day: dict[str, list] = {}
    for (day_key, _), view in latest_per_day_fw.items():
        by_day.setdefault(day_key, []).append(view)

    points = []
    for day_key in sorted(by_day.keys()):
        day_views = by_day[day_key]
        total_dps = sum(v.totalDeploymentPoints for v in day_views)
        compliant = sum(v.compliantCount for v in day_views)
        points.append(
            {
                "date": day_key,
                "runIds": [v.resultId for v in day_views],
                "totalDeploymentPoints": total_dps,
                "compliantCount": compliant,
                "notCompliantCount": sum(v.notCompliantCount for v in day_views),
                "notAssessedCount": sum(v.notAssessedCount for v in day_views),
                "requiresAttentionCount": sum(v.requiresAttentionCount for v in day_views),
                "compliancePercentage": round((compliant / total_dps) * 100, 2) if total_dps else 0.0,
            }
        )
    return points


@router.get("/compliance/trends")
async def get_compliance_trends(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[ComplianceTrendsQuery, Query()],
):
    """Return individual-run or daily-aggregated (latest per UTC day per framework) compliance trends."""
    try:
        async with session_scope() as session:
            frameworks = await get_dashboard_deployment_frameworks(session, ctx)
            framework_ids = [framework.id for framework in frameworks]
            parents = []
            if framework_ids:
                statement = select(DeploymentComplianceAnalysis).where(
                    DeploymentComplianceAnalysis.tenantId == ctx.tenant_id,
                    DeploymentComplianceAnalysis.deploymentFrameworkId.in_(framework_ids),
                )
                parents = list((await session.execute(statement)).scalars().all())
            views = await load_compliance_history_views(
                session,
                parents,
                to_naive_utc(filters.start_date),
                to_naive_utc(filters.end_date),
                include_result_data=False,
            )
            fw_by_id = {fw.id: fw for fw in frameworks}
            if filters.framework_filter and filters.framework_filter != "All":
                views = [
                    v
                    for v in views
                    if (
                        f"{getattr(fw_by_id.get(v.deploymentFrameworkId), 'frameworkName', 'Unknown')} - {v.packageVersion}"
                        == filters.framework_filter
                    )
                ]
        views.sort(key=lambda v: v.createdAt)
        if filters.aggregation == "daily":
            points = _aggregate_daily_trend_points(views)
        else:
            points = [
                {
                    "resultId": v.resultId,
                    "date": v.createdAt.date().isoformat(),
                    "createdAt": v.createdAt.isoformat(),
                    "deploymentFrameworkId": v.deploymentFrameworkId,
                    "frameworkName": getattr(
                        fw_by_id.get(v.deploymentFrameworkId), "frameworkName", "Unknown"
                    ),
                    "packageVersion": v.packageVersion,
                    "totalDeploymentPoints": v.totalDeploymentPoints,
                    "compliantCount": v.compliantCount,
                    "notCompliantCount": v.notCompliantCount,
                    "notAssessedCount": v.notAssessedCount,
                    "requiresAttentionCount": v.requiresAttentionCount,
                    "compliancePercentage": v.compliancePercentage,
                }
                for v in views
            ]
        return success(
            {"aggregation": filters.aggregation, "points": points},
            message=msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_SUCCESS"],
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error loading compliance trends")
        return server_error(msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_FAILED"])


def _flatten_result_data(result_data):
    flattened = {}
    for section in (result_data or {}).get("sections", []):
        section_name = section.get("section_name") or ""
        for control in section.get("controls", []):
            control_name = control.get("control_name") or ""
            for point in control.get("deployment_points", []):
                key = (section.get("section_id"), control.get("control_id"), point.get("dp_id"))
                flattened[key] = {
                    "sectionName": section_name,
                    "controlName": control_name,
                    "point": point,
                }
    return flattened


def _build_run_summary(result: DeploymentComplianceAnalysisResult) -> dict:
    return {
        "resultId": result.id,
        "createdAt": result.createdAt.isoformat() if result.createdAt else None,
        "totalControls": result.totalControls,
        "totalDeploymentPoints": result.totalDeploymentPoints,
        "compliantCount": result.compliantCount,
        "notCompliantCount": result.notCompliantCount,
        "notAssessedCount": result.notAssessedCount,
        "requiresAttentionCount": result.requiresAttentionCount,
        "compliancePercentage": round(float(result.compliancePercentage or 0.0), 2),
        "averageComplianceScore": round(float(result.averageComplianceScore or 0.0), 2),
    }


def _classify_point_change(
    before: dict | None, after: dict | None, old_status: str | None, new_status: str | None
) -> str:
    status_rank = {"not-assessed": 0, "not-compliant": 1, "compliant": 2}
    if before is None:
        return "newlyAssessed"
    if after is None:
        return "unavailable"
    if old_status == "not-assessed" and new_status != "not-assessed":
        return "newlyAssessed"
    old_rank = status_rank.get(str(old_status or ""), -1)
    new_rank = status_rank.get(str(new_status or ""), -1)
    if new_rank > old_rank:
        return "improved"
    if new_rank < old_rank:
        return "declined"
    return "unchanged"


def _extract_point_metrics(point: dict | None) -> dict:
    if not point:
        return {
            "status": None,
            "score": None,
            "match": None,
            "confidence": None,
            "relevant": None,
            "reason": None,
            "file_name": None,
        }
    llm = point.get("llm_analysis") or {}
    evidence = point.get("matched_evidence") or {}
    score = point.get("compliance_score")
    match_pct = point.get("match_percentage")
    return {
        "status": point.get("compliance_status"),
        "score": round(float(score), 2) if score is not None else None,
        "match": round(float(match_pct), 2) if match_pct is not None else None,
        "confidence": llm.get("confidence"),
        "relevant": llm.get("relevant"),
        "reason": llm.get("reason"),
        "file_name": evidence.get("file_name"),
    }


def _build_point_comparison(key: tuple, before_entry: dict | None, after_entry: dict | None) -> dict:
    before = _extract_point_metrics(before_entry["point"] if before_entry else None)
    after = _extract_point_metrics(after_entry["point"] if after_entry else None)
    change = _classify_point_change(
        before_entry["point"] if before_entry else None,
        after_entry["point"] if after_entry else None,
        before["status"],
        after["status"],
    )
    score_delta = (
        round(after["score"] - before["score"], 2)
        if before["score"] is not None and after["score"] is not None
        else None
    )
    meta_source = after_entry or before_entry or {}
    point_source = (after_entry or before_entry or {}).get("point") or {}

    return {
        "sectionId": key[0],
        "sectionName": meta_source.get("sectionName") or "",
        "controlId": key[1],
        "controlName": meta_source.get("controlName") or "",
        "dpId": key[2],
        "deploymentPoint": point_source.get("deployment_point") or "",
        "beforeStatus": before["status"],
        "afterStatus": after["status"],
        "beforeScore": before["score"],
        "afterScore": after["score"],
        "scoreDelta": score_delta,
        "beforeMatch": before["match"],
        "afterMatch": after["match"],
        "beforeConfidence": before["confidence"],
        "afterConfidence": after["confidence"],
        "beforeRelevant": before["relevant"],
        "afterRelevant": after["relevant"],
        "beforeReason": before["reason"],
        "afterReason": after["reason"],
        "beforeFileName": before["file_name"],
        "afterFileName": after["file_name"],
        "change": change,
    }


async def _load_authorized_result(session, result_id, ctx):
    frameworks = await get_dashboard_deployment_frameworks(session, ctx)
    framework_ids = [framework.id for framework in frameworks]
    if not framework_ids:
        return None
    parents = (
        (
            await session.execute(
                select(DeploymentComplianceAnalysis).where(
                    DeploymentComplianceAnalysis.tenantId == ctx.tenant_id,
                    DeploymentComplianceAnalysis.deploymentFrameworkId.in_(framework_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    parent = next(
        (
            parent
            for parent in parents
            if any(entry["resulthistoryId"] == result_id for entry in parent.resultHistory or [])
        ),
        None,
    )
    if parent is None:
        return None
    result = await session.get(DeploymentComplianceAnalysisResult, result_id)
    return (parent, result) if result and result.status == "completed" else None


@router.get("/compliance/compare")
async def compare_compliance_runs(
    ctx: Annotated[RequestContext, Depends(get_context)],
    first_result_id: Annotated[str, Query(alias="firstResultId")],
    second_result_id: Annotated[str, Query(alias="secondResultId")],
):
    """Compare two completed runs after validating both history references and caller scope."""
    try:
        async with session_scope() as session:
            first_context = await _load_authorized_result(session, first_result_id, ctx)
            second_context = await _load_authorized_result(session, second_result_id, ctx)
            if not first_context or not second_context:
                return not_found(msg.DASHBOARD_MESSAGES["COMPLIANCE_ANALYSIS_NOT_FOUND"])
            _, first_result = first_context
            _, second_result = second_context
            first_points = _flatten_result_data(first_result.resultData)
            second_points = _flatten_result_data(second_result.resultData)
        changes = {"improved": 0, "declined": 0, "unchanged": 0, "newlyAssessed": 0, "unavailable": 0}
        comparisons = []
        for key in first_points.keys() | second_points.keys():
            item = _build_point_comparison(key, first_points.get(key), second_points.get(key))
            changes[item["change"]] += 1
            comparisons.append(item)
        before_summary = _build_run_summary(first_result)
        after_summary = _build_run_summary(second_result)
        summary_delta = {
            "compliancePercentage": round(
                after_summary["compliancePercentage"] - before_summary["compliancePercentage"], 2
            ),
            "averageComplianceScore": round(
                after_summary["averageComplianceScore"] - before_summary["averageComplianceScore"], 2
            ),
            "compliantCount": after_summary["compliantCount"] - before_summary["compliantCount"],
            "notCompliantCount": after_summary["notCompliantCount"] - before_summary["notCompliantCount"],
            "notAssessedCount": after_summary["notAssessedCount"] - before_summary["notAssessedCount"],
            "requiresAttentionCount": (
                after_summary["requiresAttentionCount"] - before_summary["requiresAttentionCount"]
            ),
        }
        return success(
            {
                "firstResultId": first_result_id,
                "secondResultId": second_result_id,
                "beforeSummary": before_summary,
                "afterSummary": after_summary,
                "summaryDelta": summary_delta,
                "changes": changes,
                "deploymentPoints": comparisons,
            },
            message=msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_SUCCESS"],
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error comparing compliance runs")
        return server_error(msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_FAILED"])


@router.get("/overall-protection")
async def get_internal_auditor_overall_protection(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[OverallProtectionQuery, Query()],
):
    try:
        async with session_scope() as session:
            response = await build_overall_protection_page(session, ctx, filters)
        return response

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in overall protection")
        return server_error(msg.DASHBOARD_MESSAGES["OVERALL_PROTECTION_FAILED"])


@router.get("/critical-gaps")
async def get_internal_auditor_critical_gaps(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[CriticalGapsQuery, Query()],
):
    """Get internal auditor critical gaps for dashboard table."""
    try:
        async with session_scope() as session:
            dfs = await get_dashboard_deployment_frameworks(session, ctx)

            latest_packages, gap_analysis_ids, _ = get_latest_packages(dfs)

            gap_analyses = (
                list(
                    (
                        await session.execute(
                            select(PackageGapAnalysis).where(PackageGapAnalysis.id.in_(gap_analysis_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if gap_analysis_ids
                else []
            )

            # Build and paginate rows using helper
            data, total_items = build_critical_gaps_response(gap_analyses, latest_packages, filters)

            return paginated(
                data,
                build_pagination_meta(clamp_page(filters.page), clamp_limit(filters.limit), total_items),
                msg.DASHBOARD_MESSAGES["CRITICAL_GAPS_SUCCESS"],
            )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in critical gaps")
        return server_error(msg.DASHBOARD_MESSAGES["CRITICAL_GAPS_FAILED"])


@router.get("/extra-controls")
async def get_internal_auditor_extra_controls(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[ExtraControlsQuery, Query()],
):
    """Get internal auditor extra controls for dashboard table."""
    try:
        async with session_scope() as session:
            dfs = await get_dashboard_deployment_frameworks(session, ctx)

            latest_packages, gap_analysis_ids, _ = get_latest_packages(dfs)

            gap_analyses = (
                list(
                    (
                        await session.execute(
                            select(PackageGapAnalysis).where(PackageGapAnalysis.id.in_(gap_analysis_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if gap_analysis_ids
                else []
            )

            assignment_ids = [
                get_nested(ga.gapAnalysis or {}, "framework_assignment_id")
                for ga in gap_analyses
                if get_nested(ga.gapAnalysis or {}, "framework_assignment_id")
            ]

            assignments = (
                list(
                    (
                        await session.execute(
                            select(FrameworkAssignment).where(FrameworkAssignment.id.in_(assignment_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if assignment_ids
                else []
            )

            res = process_gap_analyses(gap_analyses, latest_packages, [], assignments)
            extra_controls_list = res[3]

            data, total_items = build_extra_controls_response(extra_controls_list, filters)

            return paginated(
                data,
                build_pagination_meta(clamp_page(filters.page), clamp_limit(filters.limit), total_items),
                msg.DASHBOARD_MESSAGES["EXTRA_CONTROLS_SUCCESS"],
            )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in extra controls")
        return server_error(msg.DASHBOARD_MESSAGES["EXTRA_CONTROLS_FAILED"])


@router.get("/deployment-compliance-charts")
async def get_deployment_compliance_charts(
    ctx: Annotated[RequestContext, Depends(get_context)],
    filters: Annotated[DeploymentComplianceChartsQuery, Query()],
):
    try:
        tenant_id = ctx.tenant_id
        start_utc = to_naive_utc(filters.start_date)
        end_utc = to_naive_utc(filters.end_date)

        async with session_scope() as session:
            frameworks = await get_dashboard_deployment_frameworks(session, ctx)
            if not frameworks:
                return success([], message=msg.DASHBOARD_MESSAGES["NO_FRAMEWORKS_FOUND"])

            data = []
            for fw in frameworks:
                analyses_stmt = (
                    select(DeploymentComplianceAnalysis)
                    .where(
                        DeploymentComplianceAnalysis.tenantId == tenant_id,
                        DeploymentComplianceAnalysis.deploymentFrameworkId == fw.id,
                    )
                    .order_by(DeploymentComplianceAnalysis.createdAt.asc())
                )
                parents = (await session.execute(analyses_stmt)).scalars().all()
                analyses = await load_compliance_history_views(session, parents)
                if filters.result_id:
                    analyses = [item for item in analyses if item.resultId == filters.result_id]
                pkg_analyses = group_analyses_by_package(
                    analyses, fw, start_utc, end_utc, filters.framework_filter
                )
                for pkg_version, p_analyses in pkg_analyses.items():
                    if p_analyses:
                        data.append(summarize_package_analysis(fw, pkg_version, p_analyses[-1]))

        return success(data, message=msg.DASHBOARD_MESSAGES["DEPLOYMENT_COMPLIANCE_CHARTS_SUCCESS"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error in deployment compliance charts")
        return server_error(msg.DASHBOARD_MESSAGES["DEPLOYMENT_COMPLIANCE_CHARTS_FAILED"])


async def _persist_reviewer_feedback(
    session,
    path: ReviewerFeedbackPath,
    ctx: RequestContext,
    feedback: ReviewerFeedbackBody,
    selected_result_id: str | None = None,
):
    stmt = select(DeploymentComplianceAnalysis).where(
        DeploymentComplianceAnalysis.id == path.analysis_id,
        DeploymentComplianceAnalysis.tenantId == ctx.tenant_id,
    )
    analysis = (await session.execute(stmt)).scalar_one_or_none()
    if not analysis:
        return not_found(msg.DASHBOARD_MESSAGES["COMPLIANCE_ANALYSIS_NOT_FOUND"])

    allowed_frameworks = await get_dashboard_deployment_frameworks(session, ctx)
    if not any(str(framework.id) == str(analysis.deploymentFrameworkId) for framework in allowed_frameworks):
        return forbidden("You are not assigned as the active Org Framework Specialist for this framework.")

    history = analysis.resultHistory or []
    if selected_result_id:
        history = [entry for entry in history if entry["resulthistoryId"] == selected_result_id]
    if not history:
        return not_found(msg.DASHBOARD_MESSAGES["DEPLOYMENT_POINT_NOT_FOUND"])
    result_id = history[-1]["resulthistoryId"]
    result = await session.get(DeploymentComplianceAnalysisResult, result_id)
    if not result or result.status != "completed":
        return not_found(msg.DASHBOARD_MESSAGES["DEPLOYMENT_POINT_NOT_FOUND"])
    results = result.resultData or {}
    dp = find_deployment_point(results.get("sections", []), path.section_id, path.control_id, path.dp_id)
    if not dp:
        return not_found(msg.DASHBOARD_MESSAGES["DEPLOYMENT_POINT_NOT_FOUND"])

    if feedback.compliance_status is not None:
        dp["compliance_status"] = feedback.compliance_status
    now_iso = utcnow().isoformat()
    dp["reviewer_feedback"] = {
        "remark": feedback.remark,
        "priority": feedback.priority,
        "reviewed_by": ctx.user.id,
        "reviewed_at": now_iso,
    }
    dp["updatedAt"] = now_iso

    result.resultData = results
    flag_modified(result, "resultData")
    return success({}, message=msg.DASHBOARD_MESSAGES["REVIEWER_FEEDBACK_SUBMITTED_SUCCESS"])


@router.post("/compliance/{analysis_id}/sections/{section_id}/controls/{control_id}/dps/{dp_id}/feedback")
async def add_reviewer_feedback(
    path: Annotated[ReviewerFeedbackPath, Depends(get_reviewer_feedback_path)],
    ctx: Annotated[RequestContext, Depends(get_context)],
    feedback: Annotated[ReviewerFeedbackBody, Body()],
    result_id: Annotated[str | None, Query(alias="resultId")] = None,
):
    if ctx.role != ROLE_ORG_FRAMEWORK_SPECIALIST or not ctx.tenant_id:
        return forbidden(
            "Only an authorized Org Framework Specialist can submit or update compliance feedback."
        )

    try:
        validate_text_input(feedback.remark, "Remark")
    except ValueError as exc:
        return error(str(exc), 400, "remark", feedback.remark)

    try:
        async with session_scope() as session:
            return await _persist_reviewer_feedback(session, path, ctx, feedback, result_id)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("Error submitting reviewer feedback")
        return server_error(msg.DASHBOARD_MESSAGES["REVIEWER_FEEDBACK_SUBMIT_FAILED"])
