"""Response shapes of the /evidence-collector/devices* endpoints.

Typed on purpose: they show up in the service's OpenAPI document (/docs, /openapi.json), so a
frontend can generate its client types from them instead of hand-writing them.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DeviceStatus = Literal["reporting", "silent", "never"]
CheckStatus = Literal["pass", "fail", "unknown"]


class _Out(BaseModel):
    """Every field is always present in a response (possibly null) - say so in the OpenAPI schema, so
    generated client types are `x: string | null`, not the misleading `x?: string | null`."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class CheckCounts(_Out):
    passed: int | None = None
    failed: int | None = None
    unknown: int | None = None


class Binding(_Out):
    """The framework control the machine's evidence is registered against (null until registered)."""

    deployment_framework_id: str | None = None
    merge_id: str | None = None
    section_id: str | None = None
    control_id: str | None = None
    deployment_point_id: str | None = None


class DeviceSummary(_Out):
    id: str
    tenant_id: str | None = Field(None, description="Organisation; null = not yet tied to one (unassigned).")
    hostname: str
    device_id: str = Field(description="Stable machine identity (Windows MachineGuid / Linux machine-id).")
    os_family: str | None = None
    os_name: str | None = None
    os_version: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    assigned_user: str | None = None
    registered_email: str | None = Field(
        None, description="Address of the invitation this machine enrolled with."
    )
    mdm_enrolled: bool | None = None
    agent_version: str | None = None
    last_boot_at: datetime | None = None
    last_checkin_at: datetime | None = None
    status: DeviceStatus = Field(
        description="reporting = sent data in the last 48h; silent = older than that; never = no report yet."
    )
    compliant: bool | None = Field(None, description="Rule-based verdict of the latest report.")
    score_percent: float | None = Field(None, description="passed / (passed + failed) of the latest report.")
    checks: CheckCounts
    binding: Binding


class Pagination(_Out):
    """Same shape every other VORA list endpoint returns."""

    currentPage: int
    totalPages: int
    totalItems: int
    itemsPerPage: int
    hasNextPage: bool
    hasPrevPage: bool


class DevicesSummaryCounts(_Out):
    total: int
    reporting: int
    silent: int
    compliant: int
    non_compliant: int


class DeviceListResponse(_Out):
    status: bool = True
    summary: DevicesSummaryCounts = Field(
        description="Counts over ALL machines matching the filters, not just this page."
    )
    devices: list[DeviceSummary]
    pagination: Pagination


class ReportSummary(_Out):
    id: str
    collected_at: datetime
    received_at: datetime
    schema_version: str | None = None
    agent_version: str | None = None
    compliant: bool | None = None
    score_percent: float | None = None
    checks: CheckCounts
    deployment_document_id: str | None = Field(
        None, description="The AI-evaluated evidence document made from this report."
    )


class CheckResult(_Out):
    control_id: str = Field(description="ISO/IEC 27001:2022 Annex A control, e.g. A.8.1")
    check_name: str
    expected: str | None = None
    actual: str | None = None
    status: CheckStatus
    collected_at: datetime


class InvitationInfo(_Out):
    id: str
    email: str
    client_name: str | None = None
    sent_at: datetime
    downloaded_at: datetime | None = None
    claimed_at: datetime | None = None


class DeviceDetailResponse(_Out):
    status: bool = True
    device: DeviceSummary
    latest_report: ReportSummary | None = None
    failing_checks: list[CheckResult] = Field(description="Checks that FAILED in the latest report.")
    invitation: InvitationInfo | None = None


class ReportListResponse(_Out):
    status: bool = True
    total: int
    reports: list[ReportSummary]
    pagination: Pagination


class ReportDetailResponse(_Out):
    status: bool = True
    report: ReportSummary
    payload: dict[str, Any] = Field(
        description="The full enriched report exactly as the agent sent it (+ server fields)."
    )


class ControlCounts(_Out):
    control_id: str
    passed: int
    failed: int
    unknown: int


class ChecksResponse(_Out):
    status: bool = True
    report_id: str | None = None
    collected_at: datetime | None = None
    counts: CheckCounts
    controls: list[ControlCounts] = Field(
        description="Per-control tallies, for section headers / progress bars."
    )
    checks: list[CheckResult]


class CheckHistoryPoint(_Out):
    report_id: str
    collected_at: datetime
    status: CheckStatus
    actual: str | None = None


class CheckHistoryResponse(_Out):
    status: bool = True
    control_id: str | None = None
    check_name: str
    history: list[CheckHistoryPoint] = Field(description="Newest first.")


class FailingCheck(_Out):
    control_id: str
    check_name: str
    failing_devices: int


class OverviewResponse(_Out):
    status: bool = True
    devices: DevicesSummaryCounts
    unknown_compliance: int = Field(description="Machines with no verdict yet.")
    average_score_percent: float | None = None
    by_os: dict[str, int]
    by_control: list[ControlCounts] = Field(description="Across every machine's LATEST report.")
    top_failing_checks: list[FailingCheck] = Field(description="The ten checks failing on the most machines.")
