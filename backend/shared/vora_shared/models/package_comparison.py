"""`package_comparisons` table."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ComparisonDeploymentPoint(BaseModel):
    """Represents a single deployment point in a comparison."""

    id: str
    point: str


class ComparisonResultItem(BaseModel):
    """Represents a single control comparison result."""

    deployment_framework_control_id: str
    deployment_framework_control_name: str
    deployment_framework_control_description: str = ""
    deployment_framework_deployment_points: list[ComparisonDeploymentPoint] = Field(default_factory=list)
    assigned_framework_control_id: str
    assigned_framework_control_name: str
    assigned_framework_control_description: str = ""
    assigned_framework_deployment_points: list[ComparisonDeploymentPoint] = Field(default_factory=list)
    comparison_score: float = 0
    reviewComment: str = ""


class ComparisonSection(BaseModel):
    """Represents a section grouping multiple comparison results."""

    id: str
    name: str
    controls: list[ComparisonResultItem] = Field(default_factory=list)


class ComparisonData(BaseModel):
    """Metadata and status of a package comparison analysis."""

    status: Literal["pending", "connected", "started", "processing", "completed", "failed"] = "pending"
    message: str | None = None
    timestamp: datetime | None = None
    comparison_time_seconds: float | None = None
    comparison_result: list[ComparisonSection] = Field(default_factory=list)


class PackageComparison(Base):  # pylint: disable=too-few-public-methods
    """SQLAlchemy model for storing comparison results."""

    __tablename__ = "package_comparisons"

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    deploymentFrameworkId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    fileHashes: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    comparison: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
