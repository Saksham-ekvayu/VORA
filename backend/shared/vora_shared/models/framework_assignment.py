"""`framework_assignments` table — owning service: deployment-framework-service."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.data_format import utcnow as _utcnow
from vora_shared.database import Base
from vora_shared.ids import new_id
from vora_shared.models.mixins import SoftDeleteTimestampMixin


class AssignmentWeightage(BaseModel):
    framework_weightage: float = 0
    organization_weightage: float = 0


class AssignmentCustomization(BaseModel):
    source: Literal["system", "custom"] = "system"
    addedBy: str | None = None
    addedAt: datetime | None = None
    updatedAt: datetime | None = None
    is_applicable: bool = True
    weightage: AssignmentWeightage = Field(
        default_factory=lambda: AssignmentWeightage(framework_weightage=10, organization_weightage=10)
    )


class AssignmentDeploymentPoint(BaseModel):
    id: str
    name: str
    status: Literal["pending", "approved", "rejected"] = "pending"
    path: str = ""
    weightage: AssignmentWeightage = Field(default_factory=AssignmentWeightage)
    score: float = 0
    remark: str = ""


class AssignmentControl(BaseModel):
    id: str
    name: str
    description: str = ""
    deployment_points: list[AssignmentDeploymentPoint] = Field(default_factory=list)
    customization: AssignmentCustomization = Field(default_factory=AssignmentCustomization)


class AssignmentSection(BaseModel):
    id: str
    name: str
    controls: list[AssignmentControl] = Field(default_factory=list)


class AssignmentFinalization(BaseModel):
    isFinalized: bool = False
    approvalStatus: Literal["not_submitted", "pending_expert_approval", "approved"] = "not_submitted"
    submittedBy: str | None = None
    submittedAt: datetime | None = None
    finalizedBy: str | None = None
    finalizedAt: datetime | None = None


class AssignmentHistoryEvent(BaseModel):
    action: Literal[
        "assigned",
        "revoked",
        "auditor_assigned",
        "auditor_reassigned",
        "auditor_unassigned",
        "expert_assigned",
        "expert_reassigned",
        "expert_unassigned",
        "specialist_assigned",
        "specialist_reassigned",
        "specialist_unassigned",
        "finalization_submitted",
        "auditor_approved",
        "expert_approved",
    ]
    by: str | None = None
    date: datetime = Field(default_factory=_utcnow)
    details: dict[str, Any] = Field(default_factory=dict)


class FrameworkAssignment(SoftDeleteTimestampMixin, Base):
    __tablename__ = "framework_assignments"
    __table_args__ = (
        Index("ix_framework_assignments_is_deleted", "isDeleted"),
        Index(
            "ix_fa_tenant_organization_ver",
            "tenantId",
            "organizationId",
            "frameworkVersion",
            unique=True,
        ),
        Index("ix_fa_tenant_organization_status", "tenantId", "organizationId", "status"),
        Index("ix_fa_tenant_assigned_auditor", "tenantId", "assignedAuditorId"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str] = mapped_column(String, nullable=False)
    organizationId: Mapped[str] = mapped_column(String(24), nullable=False)
    frameworkId: Mapped[str] = mapped_column(String(24), nullable=False)
    frameworkCode: Mapped[str] = mapped_column(String, nullable=False)
    frameworkName: Mapped[str | None] = mapped_column(String, nullable=True)
    frameworkVersion: Mapped[str | None] = mapped_column(String, nullable=True)
    frameworkCategoryId: Mapped[str | None] = mapped_column(String, nullable=True)
    uploadedBy: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assignedAuditorId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    sections: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    documents: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String, nullable=False, default="assigned")
    subscriptionStartsAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    subscriptionEndsAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    subscriptionStatus: Mapped[str] = mapped_column(
        String, nullable=False, default="active", server_default="active"
    )
    finalization: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    assignmentHistory: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    subscriptionHistory: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
