"""Deployment compliance analysis table."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, TypedDict

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


# ═══════════════════════════════════════════════════════════════════════════
# Typed structures for resultHistory JSONB
# ═══════════════════════════════════════════════════════════════════════════


class ResultHistoryEntry(TypedDict):
    """Reference to a historical compliance analysis result."""

    resulthistoryId: str
    createdAt: str


# ═══════════════════════════════════════════════════════════════════════════
# Typed structures for resultData JSONB
# ═══════════════════════════════════════════════════════════════════════════


class LLMAnalysis(TypedDict):
    """LLM analysis result for a deployment point."""

    relevant: bool
    reason: str
    agent_name: str
    confidence: str
    recommendation: str


class MatchedEvidence(TypedDict, total=False):
    """Evidence matched from the uploaded deployment document."""

    section_id: str | None
    section_name: str | None

    control_id: str | None
    control_name: str | None

    dp_id: str | None
    dp_name: str | None

    document_id: str | None
    file_name: str | None
    file_path: str | None
    file_source: str | None


class ReviewerFeedback(TypedDict, total=False):
    """Reviewer feedback for a deployment point."""

    remark: str
    priority: Literal["low", "medium", "high", "critical"]
    reviewed_by: str
    reviewed_at: str


class DeploymentPointAnalysis(TypedDict, total=False):
    """Analysis result for a single deployment point."""

    dp_id: str
    deployment_point: str

    llm_analysis: LLMAnalysis

    match_percentage: float
    compliance_score: float

    compliance_status: Literal[
        "compliant",
        "not-compliant",
        "not-assessed",
    ]

    processedAt: str | None
    updatedAt: str | None

    matched_evidence: MatchedEvidence | None

    reviewer_feedback: ReviewerFeedback | None


class ControlAnalysis(TypedDict):
    """Analysis results for a single framework control."""

    control_id: str
    control_name: str
    deployment_points: list[DeploymentPointAnalysis]


class SectionAnalysis(TypedDict):
    """Analysis results for a single framework section."""

    section_id: str
    section_name: str
    controls: list[ControlAnalysis]


class DeploymentComplianceResultData(TypedDict):
    """Complete compliance analysis result stored in resultData JSONB."""

    sections: list[SectionAnalysis]


# ═══════════════════════════════════════════════════════════════════════════
# Deployment Compliance Analysis - Parent Table
# ═══════════════════════════════════════════════════════════════════════════


class DeploymentComplianceAnalysis(Base):
    """
    Store deployment compliance analysis master records.

    One row per deploymentFrameworkId + packageVersion combination.

    resultHistory stores only:
        - resulthistoryId: ID of DeploymentComplianceAnalysisResult.id
        - createdAt: Timestamp of the result
    """

    __tablename__ = "deployment_compliance_analysis"

    __table_args__ = (
        UniqueConstraint(
            "deploymentFrameworkId",
            "packageVersion",
            name="uq_dca_framework_package_version",
        ),
        Index("ix_dca_tenant", "tenantId"),
        Index("ix_dca_deployment_framework", "deploymentFrameworkId"),
        Index("ix_dca_status", "status"),
    )

    # Primary Key

    id: Mapped[str] = mapped_column(
        String(24),
        primary_key=True,
        default=new_id,
    )

    # Tenant

    tenantId: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="default-tenant",
    )

    # Deployment Documents

    deploymentDocumentIds: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    # Deployment Framework

    deploymentFrameworkId: Mapped[str] = mapped_column(
        String(24),
        ForeignKey("deployment_frameworks.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Package Version

    packageVersion: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    # Analysis Status

    status: Mapped[Literal["pending", "processing", "processed", "error"]] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
    )

    # Content Hash

    contentHash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # Result History
    # Stores only child result IDs and their timestamps.

    resultHistory: Mapped[list[ResultHistoryEntry]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    # Timestamps

    createdAt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    updatedAt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )


# ═══════════════════════════════════════════════════════════════════════════
# Deployment Compliance Analysis Result - Child Table
# ═══════════════════════════════════════════════════════════════════════════


class DeploymentComplianceAnalysisResult(Base):
    """
    Store individual compliance analysis result snapshots.

    Each row represents one analysis execution.

    resultData stores:
        sections
            └── controls
                └── deployment_points
                    ├── deployment point
                    ├── LLM analysis
                    ├── match percentage
                    ├── compliance status
                    ├── processedAt
                    ├── updatedAt
                    ├── matched evidence
                    │   ├── section
                    │   ├── control
                    │   └── deployment point
                    └── reviewer feedback
                        ├── remark
                        ├── priority
                        ├── reviewed_by
                        └── reviewed_at
    """

    __tablename__ = "deployment_compliance_analysis_results"

    __table_args__ = (
        Index(
            "ix_dcar_status_created",
            "status",
            "createdAt",
        ),
        Index(
            "ix_dcar_created",
            "createdAt",
        ),
    )

    # Primary Key

    id: Mapped[str] = mapped_column(
        String(24),
        primary_key=True,
        default=new_id,
    )

    # Analysis Status

    status: Mapped[Literal["processing", "completed", "failed"]] = mapped_column(
        String(32),
        nullable=False,
        default="processing",
    )

    # Snapshot Immutability

    isImmutable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # Summary Counts

    totalControls: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    totalDeploymentPoints: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    compliantCount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    notCompliantCount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    notAssessedCount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    requiresAttentionCount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Compliance Metrics

    compliancePercentage: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    averageComplianceScore: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    # Complete Analysis Result Data
    # Stores sections -> controls -> deployment_points hierarchy.

    resultData: Mapped[DeploymentComplianceResultData] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"sections": []},
    )

    # Timestamps

    createdAt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    updatedAt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )
