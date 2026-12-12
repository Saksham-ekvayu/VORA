"""Request models for org-auditor dashboard routes."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AuditorDateRange(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start_date: datetime | None = Field(default=None, alias="startDate")
    end_date: datetime | None = Field(default=None, alias="endDate")


class ComplianceReportDownloadQuery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    search: str = ""
    status_filter: str = Field(default="All", alias="statusFilter")
    framework_filter: str = Field(default="All", alias="frameworkFilter")
    feedback_priority_filter: str = Field(default="All", alias="feedbackPriorityFilter")
    confidence_filter: str = Field(default="All", alias="confidenceFilter")
    result_id: str | None = Field(default=None, alias="resultId")


class ComplianceReportListQuery(AuditorDateRange):
    page: int = 1
    limit: int = 10
    search: str = ""
    status_filter: str = Field(default="All", alias="statusFilter")
    framework_filter: str = Field(default="All", alias="frameworkFilter")
    feedback_priority_filter: str = Field(default="All", alias="feedbackPriorityFilter")
    confidence_filter: str = Field(default="All", alias="confidenceFilter")
    result_id: str | None = Field(default=None, alias="resultId")


class OverallProtectionQuery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    page: int = 1
    limit: int = 10
    search: str = ""
    status_filter: str = Field(default="", alias="statusFilter")
    sort_by: str = Field(default="framework", alias="sortBy")
    sort_order: str = Field(default="asc", alias="sortOrder")


class CriticalGapsQuery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    page: int = 1
    limit: int = 10
    search: str = ""
    severity_filter: str = Field(default="", alias="severityFilter")
    sort_by: str = Field(default="failingPct", alias="sortBy")
    sort_order: str = Field(default="desc", alias="sortOrder")


class ExtraControlsQuery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    page: int = 1
    limit: int = 10
    search: str = ""
    sort_by: str = Field(default="createdAt", alias="sortBy")
    sort_order: str = Field(default="desc", alias="sortOrder")


class DeploymentComplianceChartsQuery(AuditorDateRange):
    framework_filter: str = Field(default="All", alias="frameworkFilter")
    result_id: str | None = Field(default=None, alias="resultId")


class ComplianceHistoryQuery(AuditorDateRange):
    page: int | None = Field(default=None, ge=1)
    limit: int | None = Field(default=None, ge=1, le=100)


class ComplianceTrendsQuery(AuditorDateRange):
    framework_filter: str = Field(default="All", alias="frameworkFilter")
    aggregation: Literal["run", "daily"] = "daily"


class ReviewerFeedbackBody(BaseModel):
    remark: str
    priority: str
    compliance_status: str | None = None
