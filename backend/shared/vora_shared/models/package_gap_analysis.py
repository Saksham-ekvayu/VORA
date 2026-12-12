"""`package_gap_analyses` table."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AssignmentControl(BaseModel):
    """Represents a control from an assigned framework."""

    id: str
    name: str
    section_id: str | None = None
    section_name: str | None = None
    description: str | None = None


class DeploymentControl(BaseModel):
    """Represents a control from a deployment framework."""

    id: str
    name: str


class DPInfo(BaseModel):
    """Deployment point information."""

    id: str
    point: str


class DPMatch(BaseModel):
    """Represents the match results between two deployment points."""

    assignment_dp: DPInfo | None = None
    deployment_dp: DPInfo | None = None
    implementation_status: (
        Literal["implemented", "not-implemented", "partially-implemented", "not-assessed"] | None
    ) = None
    gap_score: float | None = None
    comparison_score: float | None = None
    similarity_score: float | None = None
    reviewComment: str | None = None


class GapControlMatch(BaseModel):
    """Results of comparing controls for gap analysis."""

    assignment_control: AssignmentControl | None = None
    deployment_control: DeploymentControl | None = None
    dp_matches: list[DPMatch] = Field(default_factory=list)


class GapAnalysisData(BaseModel):
    """Overall status and results for a gap analysis run."""

    status: Literal["pending", "connected", "started", "processing", "completed", "failed"] = "pending"
    message: str | None = None
    timestamp: datetime | None = None
    deployment_gap_results: list[GapControlMatch] = Field(default_factory=list)


class PackageGapAnalysis(Base):  # pylint: disable=too-few-public-methods
    """SQLAlchemy model for storing gap analysis results."""

    __tablename__ = "package_gap_analyses"

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    deploymentFrameworkId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    fileHashes: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    gapAnalysis: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class GapThresholdConfig(Base):
    """Configurable thresholds for gap analysis implementation statuses."""

    __tablename__ = "gap_threshold_config"
    __table_args__ = (Index("ix_gap_threshold_unique", "is_active", unique=True),)

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    is_active: Mapped[bool] = mapped_column(default=True)
    implemented_threshold: Mapped[float] = mapped_column(default=75.0)
    partially_implemented_threshold: Mapped[float] = mapped_column(default=50.0)
    not_implemented_threshold: Mapped[float] = mapped_column(default=0.0)
    implemented_label: Mapped[str] = mapped_column(String, default="Implemented")
    partially_implemented_label: Mapped[str] = mapped_column(String, default="Partially Implemented")
    not_implemented_label: Mapped[str] = mapped_column(String, default="Not Implemented")
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
