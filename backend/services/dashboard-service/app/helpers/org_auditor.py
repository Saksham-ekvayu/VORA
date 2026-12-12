"""Refactored helpers"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from types import SimpleNamespace
from typing import Any

from fastapi import Path
from sqlalchemy import desc, select
from sqlalchemy.orm import defer
from vora_shared import messages as msg
from vora_shared.data_format import format_user_ref
from vora_shared.data_format import get_attr_or_key as _get
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentComplianceAnalysisResult,
    DeploymentFramework,
    DeploymentPackageMerge,
    FrameworkAssignment,
    PackageGapAnalysis,
    User,
)
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import paginated
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST

from app.helpers.common import COMPLIANT, FULLY_IMPLEMENTED, IMPLEMENTED, PASSED, apply_date_filters
from app.helpers.org_framework_specialist import get_org_framework_specialist_deployment_frameworks
from app.reports.compliance_report_pdf import generate_compliance_report_pdf
from app.schemas.org_auditor import (
    ComplianceReportListQuery,
    CriticalGapsQuery,
    ExtraControlsQuery,
    OverallProtectionQuery,
)

UNKNOWN_FRAMEWORK = "Unknown Framework"

MAX_ACTIVE_GAPS = 50


@dataclass(frozen=True)
class ComplianceReportSources:
    evidence_outputs: list[Any]
    frameworks: list[DeploymentFramework]
    users_by_id: dict[str, Any]


@dataclass(frozen=True)
class ComplianceReportOptions:
    filters: Any
    include_stats: bool
    users_by_id: dict[str, Any]


@dataclass(frozen=True)
class ReviewerFeedbackPath:
    analysis_id: str
    section_id: str
    control_id: str
    dp_id: str


@dataclass(frozen=True)
class AuditorAnalyticsSources:
    latest_packages: list[dict]
    gap_analyses: list[PackageGapAnalysis]
    merges: list[DeploymentPackageMerge]
    assignments: list[FrameworkAssignment]
    historical_gap_analyses: list[PackageGapAnalysis]


def get_reviewer_feedback_path(
    analysis_id: str = Path(...),
    section_id: str = Path(...),
    control_id: str = Path(...),
    dp_id: str = Path(...),
) -> ReviewerFeedbackPath:
    return ReviewerFeedbackPath(analysis_id, section_id, control_id, dp_id)


async def load_compliance_report_sources(
    session, ctx, start_date: datetime | None = None, end_date: datetime | None = None
) -> ComplianceReportSources:
    scoped_frameworks = await get_dashboard_deployment_frameworks(session, ctx)
    evidence_statement = (
        select(DeploymentComplianceAnalysis)
        .where(
            DeploymentComplianceAnalysis.tenantId == ctx.tenant_id,
            DeploymentComplianceAnalysis.deploymentFrameworkId.in_(
                [framework.id for framework in scoped_frameworks]
            ),
        )
        .order_by(desc(DeploymentComplianceAnalysis.createdAt))
    )
    parents = list((await session.execute(evidence_statement)).scalars().all()) if scoped_frameworks else []
    evidence_outputs = await load_compliance_history_views(session, parents, start_date, end_date)
    frameworks = await _load_frameworks_for_compliance_report(session, evidence_outputs)
    users_by_id = await _load_compliance_report_users(session, ctx.tenant_id)
    return ComplianceReportSources(evidence_outputs, frameworks, users_by_id)


async def load_compliance_history_views(
    session,
    parents,
    start_date=None,
    end_date=None,
    include_result_data: bool = True,
):
    history = [(parent, entry) for parent in parents for entry in (parent.resultHistory or [])]
    result_ids = [entry["resulthistoryId"] for _, entry in history]
    if not result_ids:
        return []
    stmt = select(DeploymentComplianceAnalysisResult).where(
        DeploymentComplianceAnalysisResult.id.in_(result_ids),
        DeploymentComplianceAnalysisResult.status == "completed",
    )
    if not include_result_data:
        stmt = stmt.options(defer(DeploymentComplianceAnalysisResult.resultData))
    results = (await session.execute(stmt)).scalars().all()
    by_id = {result.id: result for result in results}
    views = []
    for parent, entry in history:
        result = by_id.get(entry["resulthistoryId"])
        result_created = result.createdAt.replace(tzinfo=None) if result else None
        if (
            not result
            or (start_date and result_created < start_date)
            or (end_date and result_created > end_date)
        ):
            continue
        views.append(
            SimpleNamespace(
                id=parent.id,
                tenantId=parent.tenantId,
                deploymentFrameworkId=parent.deploymentFrameworkId,
                packageVersion=parent.packageVersion,
                deploymentDocumentIds=parent.deploymentDocumentIds,
                resultId=result.id,
                resultData=result.resultData if include_result_data else None,
                createdAt=result.createdAt,
                updatedAt=result.updatedAt,
                status=result.status,
                totalControls=result.totalControls,
                totalDeploymentPoints=result.totalDeploymentPoints,
                compliantCount=result.compliantCount,
                notCompliantCount=result.notCompliantCount,
                notAssessedCount=result.notAssessedCount,
                requiresAttentionCount=result.requiresAttentionCount,
                compliancePercentage=result.compliancePercentage,
            )
        )
    return views


async def _load_frameworks_for_compliance_report(session, evidence_outputs):
    framework_ids = list({output.deploymentFrameworkId for output in evidence_outputs})
    if not framework_ids:
        return []
    statement = select(DeploymentFramework).where(DeploymentFramework.id.in_(framework_ids))
    return list((await session.execute(statement)).scalars().all())


async def _load_compliance_report_users(session, tenant_id: str) -> dict[str, Any]:
    statement = select(User).where(User.tenantId == tenant_id)
    result = await session.execute(statement)
    return {str(user.id): user for user in result.scalars().all()}


def build_compliance_report_page(sources: ComplianceReportSources, filters: ComplianceReportListQuery) -> Any:
    report_data, available_frameworks, stats = _extract_compliance_report_data(
        sources,
        ComplianceReportOptions(filters, True, sources.users_by_id),
    )
    page_number = clamp_page(filters.page)
    page_limit = clamp_limit(filters.limit)
    total_items = len(report_data)
    start_index = (page_number - 1) * page_limit
    paged_reports = report_data[start_index : start_index + page_limit]
    response_data = {
        "complianceReports": paged_reports,
        "availableFrameworks": _format_available_frameworks(available_frameworks),
        "stats": stats,
    }
    return paginated(
        response_data,
        build_pagination_meta(page_number, page_limit, total_items),
        msg.DASHBOARD_MESSAGES["COMPLIANCE_REPORT_ALL_SUCCESS"],
    )


def build_compliance_report_pdf(sources: ComplianceReportSources, filters) -> bytes:
    report_data, _, _ = _extract_compliance_report_data(
        sources,
        ComplianceReportOptions(filters, False, sources.users_by_id),
    )
    return generate_compliance_report_pdf(report_data)


async def build_overall_protection_page(session, ctx, filters: OverallProtectionQuery) -> Any:
    frameworks = await get_dashboard_deployment_frameworks(session, ctx)
    latest_packages, gap_ids, merge_ids = get_latest_packages(frameworks)
    gap_analyses = await _load_auditor_records(session, PackageGapAnalysis, gap_ids)
    merges = await _load_auditor_records(session, DeploymentPackageMerge, merge_ids)
    protection_summary = _calculate_overall_protection(gap_analyses, latest_packages)
    rows = build_overall_protection_rows(protection_summary["framework_health"], latest_packages, merges)
    rows = filter_and_sort_rows(
        rows, filters.search, filters.status_filter, filters.sort_by, filters.sort_order
    )
    page_number = clamp_page(filters.page)
    page_limit = clamp_limit(filters.limit)
    total_rows = len(rows)
    start_index = (page_number - 1) * page_limit
    data = {
        "frameworks": rows[start_index : start_index + page_limit],
        "stats": {
            "score": protection_summary["score"],
            "controlsEvaluated": protection_summary["total_controls"],
            "deploymentPoints": sum(dp["count"] for dp in process_deployment_points(merges, latest_packages)),
        },
    }
    return paginated(
        data,
        build_pagination_meta(page_number, page_limit, total_rows),
        msg.DASHBOARD_MESSAGES["OVERALL_PROTECTION_SUCCESS"],
    )


def _calculate_overall_protection(gap_analyses, latest_packages) -> dict[str, Any]:
    analysis_summary = process_gap_analyses(gap_analyses, latest_packages, [], [])
    total_controls = analysis_summary[0]
    framework_health = analysis_summary[6]
    total_dps = analysis_summary[7]
    implemented_dps = analysis_summary[8]
    return {
        "score": round((implemented_dps / total_dps) * 100) if total_dps > 0 else 0,
        "total_controls": total_controls,
        "framework_health": framework_health,
    }


async def get_dashboard_deployment_frameworks(session, ctx) -> list[DeploymentFramework]:
    """Return tenant frameworks, restricting specialists to their active assignments."""
    if ctx.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        return await get_org_framework_specialist_deployment_frameworks(session, ctx)
    statement = select(DeploymentFramework).where(DeploymentFramework.tenantId == ctx.tenant_id)
    return list((await session.execute(statement)).scalars().all())


async def _load_auditor_records(session, model, record_ids: list[str], historical: bool = False) -> list:
    if not record_ids:
        return []
    statement = select(model).where(model.id.in_(record_ids))
    if historical:
        statement = statement.order_by(desc(model.createdAt))
    return list((await session.execute(statement)).scalars().all())


async def load_auditor_analytics_sources(
    session, ctx, start_date: datetime | None, end_date: datetime | None
) -> AuditorAnalyticsSources:
    scoped_frameworks = await get_dashboard_deployment_frameworks(session, ctx)
    if scoped_frameworks:
        statement = select(DeploymentFramework).where(
            DeploymentFramework.id.in_([framework.id for framework in scoped_frameworks])
        )
        statement = apply_date_filters(statement, DeploymentFramework, start_date, end_date)
        frameworks = list((await session.execute(statement)).scalars().all())
    else:
        frameworks = []

    latest_packages, gap_ids, merge_ids = get_latest_packages(frameworks)
    gap_analyses = await _load_auditor_records(session, PackageGapAnalysis, gap_ids)
    merges = await _load_auditor_records(session, DeploymentPackageMerge, merge_ids)
    assignment_ids = [
        get_nested(analysis.gapAnalysis or {}, "framework_assignment_id")
        for analysis in gap_analyses
        if get_nested(analysis.gapAnalysis or {}, "framework_assignment_id")
    ]
    assignments = await _load_auditor_records(session, FrameworkAssignment, assignment_ids)
    historical_ids = [
        get_nested(package, "gapAnalysis")
        for framework in frameworks
        for package in (framework.packages or [])
        if get_nested(package, "gapAnalysis")
    ]
    historical_gap_analyses = await _load_auditor_records(
        session, PackageGapAnalysis, historical_ids, historical=True
    )
    return AuditorAnalyticsSources(
        latest_packages, gap_analyses, merges, assignments, historical_gap_analyses
    )


def build_auditor_analytics_response(sources: AuditorAnalyticsSources) -> dict:
    (
        total_controls,
        passing_controls,
        extra_controls,
        _,
        critical_gaps,
        active_gaps,
        framework_health,
        total_dps,
        implemented_dps,
        _,
    ) = process_gap_analyses(
        sources.gap_analyses,
        sources.latest_packages,
        sources.historical_gap_analyses,
        sources.assignments,
        active_gaps_limit=MAX_ACTIVE_GAPS,
    )
    overall_protection = round((implemented_dps / total_dps) * 100) if total_dps > 0 else 0
    return {
        "overallProtection": overall_protection,
        "criticalGaps": critical_gaps,
        "controlPassing": f"{passing_controls}/{total_controls}",
        "extraControls": extra_controls,
        "frameworkHealth": framework_health,
        "activeGaps": active_gaps,
        "deploymentPoints": process_deployment_points(sources.merges, sources.latest_packages),
    }


def extract_custom_controls(
    fw_assignment_id: str | None, assignments: list[FrameworkAssignment]
) -> dict[str, bool]:
    """Parse custom controls map from FrameworkAssignment."""
    custom_controls: dict[str, bool] = {}
    if not fw_assignment_id:
        return custom_controls

    assignment = next((a for a in assignments if str(a.id) == str(fw_assignment_id)), None)
    if not assignment:
        return custom_controls

    sections = getattr(assignment, "sections", None) or []
    for sec in sections:
        for ctrl in _get(sec, "controls") or []:
            ctrl_id = _get(ctrl, "id")
            if ctrl_id:
                is_custom = _get(_get(ctrl, "customization") or {}, "source") == "custom"
                custom_controls[ctrl_id] = is_custom

    return custom_controls


def extract_actual_implemented(gap_results: list[Any]) -> dict[str, int]:
    """Extract actual implemented counts from current gapAnalysis."""
    actual_implemented = {}
    for result in gap_results:
        assignment_control = _get(result, "assignment_control")
        if not assignment_control:
            continue

        ctrl_id = _get(assignment_control, "id")
        if not ctrl_id:
            continue

        if ctrl_id not in actual_implemented:
            actual_implemented[ctrl_id] = 0

        dp_matches = _get(result, "dp_matches") or []
        for dp in dp_matches:
            status = str(_get(dp, "implementation_status") or "").lower()
            if status in [IMPLEMENTED, COMPLIANT, PASSED, FULLY_IMPLEMENTED]:
                actual_implemented[ctrl_id] += 1

    return actual_implemented


def extract_historical_implemented(
    df_id: str, current_created_at: datetime | None, historical_gap_analyses: list[Any]
) -> dict[str, int] | None:
    """Extract implemented counts from historical gapAnalysis for trend calculation. Returns None if no history exists."""
    if not df_id or not current_created_at:
        return None

    for hga in historical_gap_analyses:
        hga_df_id = _get(hga.gapAnalysis or {}, "deployment_framework_id")
        if hga_df_id == df_id and hga.createdAt and hga.createdAt < current_created_at:
            hga_results = _get(hga.gapAnalysis or {}, "deployment_gap_results") or []
            return extract_actual_implemented(hga_results)

    return None


def _create_active_gap(
    ctrl_id: str,
    expected: dict,
    req_dps: int,
    impl_dps: int,
    ga: Any,
    fw_id: str,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
) -> dict:
    failing_percentage = 100
    if req_dps > 0:
        failing_percentage = max(0, min(100, round(((req_dps - impl_dps) / req_dps) * 100)))

    return {
        "id": ctrl_id,
        "frameworkId": fw_id,
        "framework": fw_name,
        "version": fw_version,
        "packageVersion": pkg_version,
        "control": expected["name"],
        "sectionId": expected.get("sectionId", ""),
        "description": expected["description"],
        "dps": req_dps,
        "failing": failing_percentage,
        "lastNC": ga.createdAt.isoformat() if ga and ga.createdAt else None,
    }


def calculate_fw_weight_score_from_merge(merge_doc: Any) -> float:
    if not merge_doc:
        return 0.0

    fw_weight_score = 0.0
    count = 0
    controls_data = get_nested(merge_doc.controls or {}, "controls_data") or []

    for section in controls_data:
        for control in get_nested(section, "controls") or []:
            for dp in get_nested(control, "deployment_points") or []:
                fw_weight_score += float(get_nested(dp, "weightage") or 0.0)
                count += 1

    if count == 0:
        return 0.0

    avg_weightage = fw_weight_score / count
    # Scale 0-10 to 0-100%
    return round(avg_weightage * 10, 2)


def build_overall_protection_rows(
    framework_health: list[dict], latest_packages: list[dict], merges: list[Any]
) -> list[dict]:
    """Transform framework health into table rows with dynamic weight and status."""
    rows = []

    for fw in framework_health:
        fw_id = fw.get("id")
        lp = next((lp for lp in latest_packages if str(lp["df"].id) == fw_id), None)
        ws = 0.0
        pkg_version = ""
        if lp:
            merge_id = str(get_nested(lp["pkg"], "mergeDocument") or "")
            merge_doc = next((m for m in merges if str(m.id) == merge_id), None)
            ws = calculate_fw_weight_score_from_merge(merge_doc)
            pkg_version = str(get_nested(lp["pkg"], "packageVersion") or "")

        rows.append(
            {
                "id": fw.get("id"),
                "version": fw.get("version", ""),
                "framework": fw.get("name", ""),
                "packageVersion": pkg_version,
                "weightage": ws,
                "totalDps": fw.get("total_dps", 0),
                "implemented": fw.get("implemented", 0),
                "notImplemented": fw.get("notImplemented", 0),
                "partiallyImplemented": fw.get("partiallyImplemented", 0),
                "notAssessed": fw.get("notAssessed", 0),
            }
        )
    return rows


def _map_ga_to_framework_info(latest_packages: list[dict]) -> dict[str, dict[str, str]]:
    ga_to_fw: dict[str, dict[str, str]] = {}
    for item in latest_packages:
        df = item.get("df")
        pkg = item.get("pkg")
        if not (df and pkg):
            continue
        ga_id = get_nested(pkg, "gapAnalysis")
        if not ga_id:
            continue
        ga_to_fw[str(ga_id)] = {
            "id": str(getattr(df, "id", "")),
            "frameworkVersion": getattr(df, "frameworkVersion", "") or getattr(df, "version", ""),
            "frameworkName": getattr(df, "frameworkName", "") or getattr(df, "name", ""),
            "packageVersion": get_nested(pkg, "packageVersion") or "",
        }
    return ga_to_fw


def _classify_gap_severity(gap_score_raw: float) -> str:
    if gap_score_raw >= 0.7:
        return "high"
    if gap_score_raw >= 0.3:
        return "medium"
    return "low"


def _build_critical_gap_item(
    fw_info: dict[str, str], assignment_control: dict[str, Any], match: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    gap_score_raw = match.get("gap_score", 0.0)
    sev = _classify_gap_severity(gap_score_raw)
    assignment_dp = match.get("assignment_dp", {})
    gap_score_pct = max(0, min(100, round((gap_score_raw or 0.0) * 100)))
    item = {
        "id": fw_info["id"],
        "frameworkVersion": fw_info["frameworkVersion"],
        "frameworkName": fw_info["frameworkName"],
        "packageVersion": fw_info["packageVersion"],
        "sectionId": assignment_control.get("section_id", ""),
        "ctrlId": assignment_control.get("id", ""),
        "controlName": assignment_control.get("name", ""),
        "dpId": assignment_dp.get("id", ""),
        "dpName": assignment_dp.get("point", "") or assignment_dp.get("name", ""),
        "severity": sev,
        "gap_score": f"{gap_score_pct}%",
        "gap_score_raw": gap_score_raw,
    }
    return item, sev


def _collect_result_critical_gaps(
    fw_info: dict[str, str], result: dict[str, Any], formatted: list[dict], counts: dict[str, int]
) -> None:
    assignment_control = result.get("assignment_control", {})
    for match in result.get("dp_matches", []):
        if match.get("implementation_status", "") != "not-implemented":
            continue
        item, sev = _build_critical_gap_item(fw_info, assignment_control, match)
        counts[sev] += 1
        formatted.append(item)


def _collect_critical_gap_items(
    gap_analyses: list[Any], ga_to_fw: dict[str, dict[str, str]]
) -> tuple[list[dict], dict[str, int]]:
    formatted: list[dict] = []
    counts = {"high": 0, "medium": 0, "low": 0}

    for ga in gap_analyses:
        fw_info = ga_to_fw.get(str(ga.id))
        if not fw_info:
            continue
        deployment_gap_results = (ga.gapAnalysis or {}).get("deployment_gap_results", [])
        for result in deployment_gap_results:
            _collect_result_critical_gaps(fw_info, result, formatted, counts)
    return formatted, counts


def _filter_and_sort_critical_gaps(
    formatted: list[dict], severity_filter: str, search: str, sort_by: str, sort_order: str
) -> list[dict]:
    items = formatted
    if severity_filter:
        s_filter = severity_filter.lower()
        items = [f for f in items if f["severity"].lower() == s_filter]
    if search:
        q = search.lower()
        items = [
            f
            for f in items
            if q in f["ctrlId"].lower()
            or q in f["controlName"].lower()
            or q in f["frameworkName"].lower()
            or q in f["frameworkVersion"].lower()
            or q in f["dpName"].lower()
        ]
    if sort_by:
        actual_sort_key = "gap_score_raw" if sort_by == "gap_score" else sort_by
        items.sort(
            key=lambda x: (
                x.get(actual_sort_key, 0)
                if isinstance(x.get(actual_sort_key), (int, float))
                else x.get(actual_sort_key, "")
            ),
            reverse=(sort_order == "desc"),
        )
    return items


def build_critical_gaps_response(
    gap_analyses: list[Any],
    latest_packages: list[dict],
    filters: CriticalGapsQuery,
) -> tuple:
    ga_to_fw = _map_ga_to_framework_info(latest_packages)
    formatted, counts = _collect_critical_gap_items(gap_analyses, ga_to_fw)
    filtered = _filter_and_sort_critical_gaps(
        formatted,
        filters.severity_filter,
        filters.search,
        filters.sort_by,
        filters.sort_order,
    )

    total = len(filtered)
    safe_page = clamp_page(filters.page)
    safe_limit = clamp_limit(filters.limit)
    start = (safe_page - 1) * safe_limit

    results = []
    for f in filtered[start : start + safe_limit]:
        f_copy = dict(f)
        f_copy.pop("gap_score_raw", None)
        results.append(f_copy)

    return {
        "results": results,
        "stats": {"priorities": counts},
    }, total


def build_extra_controls_response(extra_controls: list[dict], filters: ExtraControlsQuery) -> tuple:
    formatted = list(extra_controls)

    if filters.search:
        q = filters.search.lower()
        formatted = [
            f
            for f in formatted
            if q in str(f.get("ctrlId", "")).lower()
            or q in str(f.get("control", "")).lower()
            or q in str(f.get("frameworkName", "")).lower()
        ]

    if filters.sort_by:
        reverse = filters.sort_order == "desc"
        formatted.sort(
            key=lambda x: (
                x.get(filters.sort_by, 0)
                if isinstance(x.get(filters.sort_by), (int, float))
                else str(x.get(filters.sort_by, ""))
            ),
            reverse=reverse,
        )

    total = len(formatted)

    safe_page = clamp_page(filters.page)
    safe_limit = clamp_limit(filters.limit)
    start = (safe_page - 1) * safe_limit
    end = start + safe_limit

    return formatted[start:end], total


def filter_and_sort_rows(
    rows: list[dict], search: str, status_filter: str, sort_by: str, sort_order: str
) -> list[dict]:
    """Apply search, status filter, and sorting to rows."""
    if search:
        s = search.lower()
        rows = [r for r in rows if s in r.get("framework", "").lower() or s in r.get("version", "").lower()]

    if status_filter:
        rows = [r for r in rows if r.get("status") == status_filter]

    if sort_by:
        reverse = sort_order == "desc"
        rows.sort(
            key=lambda x: (
                x.get(sort_by, 0) if isinstance(x.get(sort_by), (int, float)) else x.get(sort_by, "")
            ),
            reverse=reverse,
        )

    return rows


def get_nested(obj: Any, key: str, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def get_latest_packages(dfs: list[DeploymentFramework]) -> tuple[list[dict], list[str], list[str]]:
    """Extract latest packages, gap analysis IDs, and merge document IDs."""
    latest_packages = []
    gap_analysis_ids = []
    merge_doc_ids = []

    for df in dfs:
        if not df.packages:
            continue

        latest_pkg = max(df.packages, key=lambda p: get_nested(p, "createdAt") or "")

        latest_packages.append({"df": df, "pkg": latest_pkg})

        gap_analysis = get_nested(latest_pkg, "gapAnalysis")
        if gap_analysis:
            gap_analysis_ids.append(str(gap_analysis))

        merge_doc = get_nested(latest_pkg, "mergeDocument")
        if merge_doc:
            merge_doc_ids.append(str(merge_doc))

    return latest_packages, gap_analysis_ids, merge_doc_ids


def calculate_fw_health_and_trend(
    fw_implemented_dps: int,
    fw_total_dps: int,
    prev_actual_implemented: Any,
    fw_prev_implemented_dps: int,
) -> tuple[float, float, bool]:
    """Calculate framework health and trend values."""
    fw_health = 0
    fw_prev_health = 0
    if fw_total_dps > 0:
        fw_health = round((fw_implemented_dps / fw_total_dps) * 100)
        if prev_actual_implemented is not None:
            fw_prev_health = round((fw_prev_implemented_dps / fw_total_dps) * 100)
        else:
            fw_prev_health = fw_health

    trend_val = fw_health - fw_prev_health
    trend_up = trend_val >= 0
    trend_abs = abs(trend_val)

    return fw_health, trend_abs, trend_up


def _count_dp_match_statuses(dp_matches: list[Any]) -> tuple[int, int, int, int, int]:
    impl = not_impl = partial = not_assessed = crit = 0
    for dp in dp_matches:
        status = str(_get(dp, "implementation_status") or "").lower()
        if status in (IMPLEMENTED, COMPLIANT, PASSED, FULLY_IMPLEMENTED):
            impl += 1
        elif status == "not-implemented":
            crit += 1
            not_impl += 1
        elif status == "partially-implemented":
            partial += 1
        else:
            not_assessed += 1
    return impl, not_impl, partial, not_assessed, crit


def _build_extra_control_entry(
    fw_id: str,
    ctrl_id: str,
    expected: dict,
    fw_version: str,
    fw_name: str,
    pkg_version: str,
    req_dps: int,
) -> dict:
    return {
        "id": fw_id,
        "ctrlId": ctrl_id,
        "control": expected["name"],
        "frameworkVersion": fw_version,
        "frameworkName": fw_name,
        "packageVersion": pkg_version,
        "sectionId": expected["sectionId"],
        "deploymentPoints": req_dps,
    }


def _can_append_active_gap(req_dps: int, impl_dps: int, active_gaps: list[dict], limit: int | None) -> bool:
    if 0 < req_dps <= impl_dps:
        return False
    return limit is None or len(active_gaps) < limit


def _iter_unique_gap_controls(gap_results: list[Any]):
    seen: set[str] = set()
    for result in gap_results:
        ctrl = _get(result, "assignment_control") or {}
        ctrl_id = _get(ctrl, "id")
        if not ctrl_id or ctrl_id in seen:
            continue
        seen.add(ctrl_id)
        yield result, ctrl, ctrl_id


def _evaluate_controls_from_gap(
    gap_results: list[Any],
    custom_controls: dict[str, bool],
    prev_actual_implemented: dict[str, int] | None,
    ga: Any,
    fw_id: str,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    active_gaps_limit: int | None = None,
) -> dict[str, Any]:
    """Framework Health metrics computed ONLY from PackageGapAnalysis (no merge doc)."""
    total_controls = passing_controls = total_dps = implemented_dps = 0
    prev_implemented_dps = extra_controls = critical_gaps = 0
    extra_controls_list: list[dict] = []
    active_gaps: list[dict] = []
    implemented_count = not_implemented_count = partially_implemented_count = not_assessed_count = 0

    for result, ctrl, ctrl_id in _iter_unique_gap_controls(gap_results):
        dp_matches = _get(result, "dp_matches") or []
        req_dps = len(dp_matches)
        impl_dps, not_impl, partial, not_assessed, crit = _count_dp_match_statuses(dp_matches)
        implemented_count += impl_dps
        not_implemented_count += not_impl
        partially_implemented_count += partial
        not_assessed_count += not_assessed
        critical_gaps += crit

        total_controls += 1
        total_dps += req_dps
        implemented_dps += impl_dps
        prev_implemented_dps += min((prev_actual_implemented or {}).get(ctrl_id, 0), req_dps)

        expected = {
            "name": _get(ctrl, "name") or ctrl_id,
            "description": _get(ctrl, "description", "") or "",
            "sectionId": _get(ctrl, "section_id", "") or "",
            "required_dps": req_dps,
            "is_extra": custom_controls.get(ctrl_id, False),
        }
        if expected["is_extra"]:
            extra_controls += 1
            extra_controls_list.append(
                _build_extra_control_entry(
                    fw_id, ctrl_id, expected, fw_version, fw_name, pkg_version, req_dps
                )
            )

        if 0 < req_dps <= impl_dps:
            passing_controls += 1
        if _can_append_active_gap(req_dps, impl_dps, active_gaps, active_gaps_limit):
            active_gaps.append(
                _create_active_gap(
                    ctrl_id, expected, req_dps, impl_dps, ga, fw_id, fw_name, fw_version, pkg_version
                )
            )

    return {
        "total_controls": total_controls,
        "passing_controls": passing_controls,
        "total_dps": total_dps,
        "implemented_dps": implemented_dps,
        "previous_dps": prev_implemented_dps,
        "extra_controls": extra_controls,
        "extra_controls_list": extra_controls_list,
        "critical_gaps": critical_gaps,
        "active_gaps": active_gaps,
        "implemented": implemented_count,
        "notImplemented": not_implemented_count,
        "partiallyImplemented": partially_implemented_count,
        "notAssessed": not_assessed_count,
    }


def _process_gap_analysis_package(
    lp: dict,
    gap_analyses: list[PackageGapAnalysis],
    historical_gap_analyses: list[PackageGapAnalysis],
    assignments: list[FrameworkAssignment],
    active_gaps_limit: int | None = None,
) -> dict[str, Any] | None:
    ga_id = str(get_nested(lp["pkg"], "gapAnalysis"))
    ga = next((g for g in gap_analyses if str(g.id) == ga_id), None)
    if not ga:
        return None

    gap_data = ga.gapAnalysis or {}
    df = lp["df"]
    fw_name = df.frameworkName or UNKNOWN_FRAMEWORK
    fw_version = df.frameworkVersion or ""
    pkg_version = str(get_nested(lp["pkg"], "packageVersion") or "")

    custom_controls = extract_custom_controls(get_nested(gap_data, "framework_assignment_id"), assignments)
    gap_results = get_nested(gap_data, "deployment_gap_results") or []
    previous_implemented = extract_historical_implemented(
        get_nested(gap_data, "deployment_framework_id"), ga.createdAt, historical_gap_analyses
    )

    m = _evaluate_controls_from_gap(
        gap_results,
        custom_controls,
        previous_implemented,
        ga,
        str(df.id),
        fw_name,
        fw_version,
        pkg_version,
        active_gaps_limit,
    )
    fw_health, trend_abs, trend_up = calculate_fw_health_and_trend(
        m["implemented_dps"], m["total_dps"], previous_implemented, m["previous_dps"]
    )
    m["framework_health"] = {
        "id": str(df.id),
        "name": fw_name,
        "version": fw_version,
        "packageVersion": pkg_version,
        "readiness": fw_health,
        "total_dps": m["total_dps"],
        "implemented_dps": m["implemented_dps"],
        "trend": trend_abs,
        "trendUp": trend_up,
        "implemented": m.get("implemented", 0),
        "notImplemented": m.get("notImplemented", 0),
        "partiallyImplemented": m.get("partiallyImplemented", 0),
        "notAssessed": m.get("notAssessed", 0),
    }
    return m


def process_gap_analyses(
    gap_analyses: list[PackageGapAnalysis],
    latest_packages: list[dict],
    historical_gap_analyses: list[PackageGapAnalysis],
    assignments: list[FrameworkAssignment],
    active_gaps_limit: int | None = None,
) -> tuple:
    """Extract and calculate gap analysis metrics."""
    totals = [0, 0, 0, [], 0, [], [], 0, 0, 0]
    for lp in latest_packages:
        package = _process_gap_analysis_package(
            lp,
            gap_analyses,
            historical_gap_analyses,
            assignments,  # type: ignore
            (active_gaps_limit - len(totals[5]) if active_gaps_limit is not None else None),  # type: ignore
        )
        if package is None:
            continue
        totals[0] += package["total_controls"]
        totals[1] += package["passing_controls"]  # type: ignore
        totals[2] += package["extra_controls"]
        totals[3].extend(package["extra_controls_list"])  # type: ignore
        totals[4] += package["critical_gaps"]  # type: ignore
        totals[5].extend(package["active_gaps"])  # type: ignore
        totals[6].append(package["framework_health"])  # type: ignore
        totals[7] += package["total_dps"]
        totals[8] += package["implemented_dps"]
        totals[9] += package["previous_dps"]
    return tuple(totals)


def _format_reviewer_feedback(feedback: dict | None, users_map: dict | None) -> dict | None:
    if not feedback:
        return None

    # We create a shallow copy to not modify the SQLAlchemy dict directly
    formatted = feedback.copy()
    user_id = formatted.get("reviewed_by")

    # Check if the reviewed_by is a string/ID, and format it using the users_map
    if isinstance(user_id, str):
        user_obj = users_map.get(user_id) if users_map else None
        formatted["reviewed_by"] = format_user_ref(user_obj, user_id)

    return formatted


def _build_compliance_report_record(
    ev: Any,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    control: dict,
    dp: dict,
    section: dict,
    users_map: dict | None = None,
) -> dict:
    """Build a single compliance report record with all required fields."""
    llm_analysis = dp.get("llm_analysis") or {}
    matched_evidence = dp.get("matched_evidence") or {}
    dp_status = dp.get("compliance_status") or "Unknown"
    raw_score = dp.get("compliance_score")
    compliance_score = round(float(raw_score), 2) if raw_score is not None else None
    relevant = bool(llm_analysis["relevant"]) if "relevant" in llm_analysis else None

    return {
        "id": f"{ev.id}_{dp.get('dp_id', '')}_{control.get('control_id', '')}",
        "tenantId": ev.tenantId,
        "status": dp_status,
        "framework": fw_name,
        "version": fw_version,
        "packageVersion": pkg_version,
        "section": matched_evidence.get("section_name") or section.get("section_name", "Unknown"),
        "analysisId": str(ev.id),
        "resultId": ev.resultId,
        "sectionId": section.get("section_id", ""),
        "controlId": control.get("control_id", ""),
        "control": control.get("control_name", ""),
        "dpId": dp.get("dp_id", ""),
        "deploymentPoint": dp.get("deployment_point") or "",
        "description": dp.get("deployment_point") or "",
        "match": f"{int(dp.get('match_percentage', 0))}%",
        "complianceScore": compliance_score,
        "relevant": relevant,
        "confidence": str(llm_analysis.get("confidence", "Unknown")).capitalize(),
        "aiRecommendation": llm_analysis.get("recommendation", ""),
        "recommendation": llm_analysis.get("recommendation", ""),
        "reason": llm_analysis.get("reason", ""),
        "agentName": llm_analysis.get("agent_name", ""),
        "reviewerFeedback": _format_reviewer_feedback(dp.get("reviewer_feedback"), users_map),
        "documentDpId": matched_evidence.get("dp_id", ""),
        "documentDpName": matched_evidence.get("dp_name", ""),
        "matchedSection": matched_evidence.get("section_id", ""),
        "matchedSectionName": matched_evidence.get("section_name", ""),
        "matchedControl": matched_evidence.get("control_id", ""),
        "matchedControlName": matched_evidence.get("control_name", ""),
        "createdAt": ev.createdAt.isoformat() if ev.createdAt else None,
        "timestamp": ev.createdAt.isoformat() if ev.createdAt else None,
        "updatedAt": dp.get("updatedAt") or None,
    }


def _format_available_frameworks(available_frameworks_dict: dict) -> list[dict]:
    """
    Convert the collected framework keys into standardized framework objects, sorted by latest date.
    """
    frameworks = []
    for item, dt in available_frameworks_dict.items():
        if isinstance(item, tuple):
            name, version, pkg = item
        else:
            parts = str(item).split(" - ")
            if len(parts) < 2:
                continue
            name, version, pkg = parts[0], "", parts[-1]
        frameworks.append(
            {"framework": name, "frameworkVersion": version, "packageVersion": pkg, "_sort_date": dt}
        )
    # Sort descending by date
    frameworks.sort(key=lambda f: f["_sort_date"].isoformat() if f["_sort_date"] else "", reverse=True)

    # Clean up the temporary sort field
    for f in frameworks:
        del f["_sort_date"]

    return frameworks


def _to_float(value: Any) -> float:
    try:
        return float(str(value if value is not None else 0).replace("%", ""))
    except (TypeError, ValueError):
        return 0.0


def _is_dp_requires_attention(dp_status: str, llm_analysis: dict) -> bool:
    recommendation_lower = str(llm_analysis.get("recommendation", "")).lower()
    confidence_lower = str(llm_analysis.get("confidence", "Unknown")).lower()
    return (
        confidence_lower in ("low", "medium")
        or "action required" in recommendation_lower
        or "needs review" in recommendation_lower
        or "requires attention" in recommendation_lower
        or dp_status.lower() == "not-compliant"
    )


def _update_compliance_stats(stats: dict | None, dp_status: str, is_requires_attention: bool) -> None:
    if stats is None:
        return
    stats["totalRecords"] += 1
    status_lower = dp_status.lower()
    if status_lower == "compliant":
        stats["compliant"] += 1
    elif status_lower == "not-compliant":
        stats["nonCompliant"] += 1
    elif status_lower == "not-assessed":
        stats["notAssessed"] += 1
    if is_requires_attention:
        stats["requiresAttention"] += 1


def _str_val(value: object) -> str:
    return "" if value is None else str(value)


def _collect_dp_searchable_texts(
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    dp_status: str,
    section: dict,
    control: dict,
    dp: dict,
) -> tuple[str, ...]:
    matched = dp.get("matched_evidence") or {}
    llm = dp.get("llm_analysis") or {}
    feedback = dp.get("reviewer_feedback") or {}
    return (
        fw_name,
        fw_version,
        pkg_version,
        dp_status,
        _str_val(section.get("section_id")),
        _str_val(section.get("section_name")),
        _str_val(control.get("control_id")),
        _str_val(control.get("control_name")),
        _str_val(dp.get("dp_id")),
        _str_val(dp.get("deployment_point")),
        _str_val(dp.get("match_percentage")),
        _str_val(dp.get("compliance_score")),
        _str_val(matched.get("dp_id")),
        _str_val(matched.get("dp_name")),
        _str_val(matched.get("section_name")),
        _str_val(matched.get("control_id")),
        _str_val(matched.get("control_name")),
        _str_val(matched.get("file_name")),
        _str_val(llm.get("confidence")),
        _str_val(llm.get("relevant")),
        _str_val(llm.get("reason")),
        _str_val(llm.get("recommendation")),
        _str_val(llm.get("agent_name")),
        _str_val(feedback.get("remark")),
        _str_val(feedback.get("priority")),
    )


def _matches_dp_search(
    search: str,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    dp_status: str,
    section: dict,
    control: dict,
    dp: dict,
) -> bool:
    if not search:
        return True
    q = search.lower()
    searchable = _collect_dp_searchable_texts(
        fw_name, fw_version, pkg_version, dp_status, section, control, dp
    )
    return any(q in text.lower() for text in searchable if text)


def _matches_status_filter(dp_status: str, is_requires_attention: bool, status_filter: str) -> bool:
    if not status_filter or status_filter.lower() == "all":
        return True
    s_lower = status_filter.lower()
    if s_lower in ("requires attention", "requires-attention"):
        return is_requires_attention
    return dp_status.lower() == s_lower


def _matches_dp_filters(
    dp_status: str,
    llm_analysis: dict,
    dp: dict,
    is_requires_attention: bool,
    status_filter: str,
    feedback_priority_filter: str,
    confidence_filter: str,
) -> bool:
    if not _matches_status_filter(dp_status, is_requires_attention, status_filter):
        return False
    if feedback_priority_filter and feedback_priority_filter.lower() != "all":
        feedback_priority = ((dp.get("reviewer_feedback") or {}).get("priority") or "").lower()
        if feedback_priority != feedback_priority_filter.lower():
            return False
    if confidence_filter and confidence_filter.lower() != "all":
        confidence_value = str(llm_analysis.get("confidence", "Unknown")).lower()
        return confidence_value == confidence_filter.lower()
    return True


def _update_available_frameworks(
    available_frameworks: dict,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    created_at: Any,
) -> None:
    key = (fw_name, fw_version, pkg_version)
    existing = available_frameworks.get(key)
    if key not in available_frameworks or (created_at and (not existing or created_at > existing)):
        available_frameworks[key] = created_at


def _iter_report_dps(analysis_results: dict | None):
    for section in (analysis_results or {}).get("sections") or []:
        for control in section.get("controls") or []:
            for dp in control.get("deployment_points") or []:
                yield section, control, dp


def _collect_ev_report_records(
    ev: Any,
    fw_name: str,
    fw_version: str,
    pkg_version: str,
    search: str,
    status_filter: str,
    feedback_priority_filter: str,
    confidence_filter: str,
    stats: dict | None,
    users_map: dict | None,
) -> list[dict]:
    records: list[dict] = []
    for section, control, dp in _iter_report_dps(ev.resultData):
        dp_status = dp.get("compliance_status") or "Unknown"
        if not _matches_dp_search(search, fw_name, fw_version, pkg_version, dp_status, section, control, dp):
            continue
        llm_analysis = dp.get("llm_analysis") or {}
        is_requires_attention = _is_dp_requires_attention(dp_status, llm_analysis)
        _update_compliance_stats(stats, dp_status, is_requires_attention)
        if not _matches_dp_filters(
            dp_status,
            llm_analysis,
            dp,
            is_requires_attention,
            status_filter,
            feedback_priority_filter,
            confidence_filter,
        ):
            continue
        records.append(
            _build_compliance_report_record(
                ev, fw_name, fw_version, pkg_version, control, dp, section, users_map
            )
        )
    return records


def _extract_compliance_report_data(
    sources: ComplianceReportSources,
    options: ComplianceReportOptions,
) -> tuple[list[dict], dict, dict | None]:
    """
    Extract and filter compliance report data from evidence outputs.

    Returns:
        tuple of (filtered_data, available_frameworks, stats or None)
    """
    df_map = {framework.id: framework for framework in sources.frameworks}
    db_data = []
    available_frameworks: dict = {}
    stats = (
        {"totalRecords": 0, "compliant": 0, "nonCompliant": 0, "notAssessed": 0, "requiresAttention": 0}
        if options.include_stats
        else None
    )

    for ev in sources.evidence_outputs:
        if options.filters.result_id and ev.resultId != options.filters.result_id:
            continue
        df = df_map.get(ev.deploymentFrameworkId)
        fw_name = (df.frameworkName if df else None) or "Unknown"
        fw_version = (df.frameworkVersion if df else None) or "Unknown"
        pkg_version = ev.packageVersion or ""
        _update_available_frameworks(available_frameworks, fw_name, fw_version, pkg_version, ev.createdAt)

        if (
            options.filters.framework_filter
            and options.filters.framework_filter != "All"
            and options.filters.framework_filter
            not in (f"{fw_name} - {pkg_version}", f"{fw_name} - {fw_version} - {pkg_version}")
        ):
            continue

        db_data.extend(
            _collect_ev_report_records(
                ev,
                fw_name,
                fw_version,
                pkg_version,
                options.filters.search,
                options.filters.status_filter,
                options.filters.feedback_priority_filter,
                options.filters.confidence_filter,
                stats,
                options.users_by_id,
            )
        )

    return db_data, available_frameworks, stats


def _get_dp_count_for_merge(pm: DeploymentPackageMerge) -> int:
    controls = pm.controls or {}
    controls_data = get_nested(controls, "controls_data") or []
    dp_count = 0
    for section in controls_data:
        for control in get_nested(section, "controls") or []:
            dp_count += len(get_nested(control, "deployment_points") or [])
    return dp_count


def process_deployment_points(
    merges: list[DeploymentPackageMerge], latest_packages: list[dict]
) -> list[dict]:
    """Aggregate configured deployment points per framework."""
    deployment_points = []
    for lp in latest_packages:
        df = lp["df"]
        pkg = lp["pkg"]
        fw_name = df.frameworkName or UNKNOWN_FRAMEWORK
        fw_version = df.frameworkVersion or ""

        merge_id = str(get_nested(pkg, "mergeDocument"))

        pm = next((m for m in merges if str(m.id) == merge_id), None)
        dp_count = _get_dp_count_for_merge(pm) if pm else 0

        deployment_points.append(
            {
                "id": str(df.id),
                "name": fw_name,
                "version": fw_version,
                "packageVersion": get_nested(pkg, "packageVersion") or "",
                "count": dp_count,
            }
        )

    return deployment_points


def group_reports_by_framework(reports: list[dict]) -> list[dict]:
    """Group flat compliance report rows by framework/version/package and control."""
    grouped_fw: dict[tuple[Any, ...], dict[str, Any]] = {}
    for r in reports:
        fw_key = (r.get("framework"), r.get("version"), r.get("packageVersion"))
        if fw_key not in grouped_fw:
            grouped_fw[fw_key] = {
                "framework": fw_key[0],
                "version": fw_key[1],
                "packageVersion": fw_key[2],
                "_controls": {},
            }

        control_id = r.get("control_id")
        control_name = r.get("control_name")
        if control_id not in grouped_fw[fw_key]["_controls"]:
            grouped_fw[fw_key]["_controls"][control_id] = {
                "deployment_framework_control": {"id": control_id, "name": control_name},
                "records": [],
            }

        clean_r = {
            k: v
            for k, v in r.items()
            if k not in ["framework", "version", "packageVersion", "control_id", "control_name"]
        }
        grouped_fw[fw_key]["_controls"][control_id]["records"].append(clean_r)

    result = []
    for fw in grouped_fw.values():
        fw["reports"] = list(fw["_controls"].values())
        del fw["_controls"]
        result.append(fw)
    return result


def group_analyses_by_package(
    analyses: list[Any],
    fw: DeploymentFramework,
    start_utc: datetime | None,
    end_utc: datetime | None,
    framework_filter: str,
) -> dict[str, list[Any]]:
    """Filter and group compliance analyses by package version."""
    pkg_analyses: dict[str, list[Any]] = {}
    fw_name = fw.frameworkName or "Unknown"
    fw_version = fw.frameworkVersion or "Unknown"
    for analysis in analyses:
        dt = analysis.createdAt.replace(tzinfo=None)
        if (start_utc and dt < start_utc) or (end_utc and dt > end_utc):
            continue
        pkg_version = analysis.packageVersion or "1.0.0"
        if (
            framework_filter
            and framework_filter != "All"
            and framework_filter
            not in (f"{fw_name} - {pkg_version}", f"{fw_name} - {fw_version} - {pkg_version}")
        ):
            continue
        pkg_analyses.setdefault(pkg_version, []).append(analysis)
    return pkg_analyses


def summarize_package_analysis(fw: DeploymentFramework, pkg_version: str, analysis: Any) -> dict[str, Any]:
    """Summarize deployment point compliance counts and score for a package analysis."""
    sections = (analysis.resultData or {}).get("sections", [])
    total_dps = compliant_dps = non_compliant_dps = not_assessed_dps = 0
    for sec in sections:
        for ctrl in sec.get("controls", []):
            for dp in ctrl.get("deployment_points", []):
                total_dps += 1
                status = dp.get("compliance_status", "").lower()
                if status == "compliant":
                    compliant_dps += 1
                elif status == "not-compliant":
                    non_compliant_dps += 1
                elif status == "not-assessed":
                    not_assessed_dps += 1
    score = round((compliant_dps / total_dps) * 100) if total_dps > 0 else 0
    return {
        "name": fw.frameworkName,
        "frameworkVersion": fw.frameworkVersion,
        "packageVersion": pkg_version,
        "totalDps": total_dps,
        "compliant": compliant_dps,
        "nonCompliant": non_compliant_dps,
        "notAssessed": not_assessed_dps,
        "score": score,
        "date": analysis.createdAt.isoformat(),
    }


def _find_dp_in_section(section: dict, control_id: str, dp_id: str) -> dict | None:
    for ctrl in section.get("controls", []):
        if ctrl.get("control_id") != control_id:
            continue
        for dp in ctrl.get("deployment_points", []):
            if dp.get("dp_id") == dp_id:
                return dp
    return None


def find_deployment_point(sections: list[dict], section_id: str, control_id: str, dp_id: str) -> dict | None:
    """Locate a deployment point dictionary within nested compliance analysis sections."""
    for sec in sections:
        if sec.get("section_id") == section_id:
            return _find_dp_in_section(sec, control_id, dp_id)
    return None
