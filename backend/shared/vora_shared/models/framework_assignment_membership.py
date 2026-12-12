"""Primary and temporary user memberships on a framework assignment."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FrameworkAssignmentMembership(Base):
    __tablename__ = "framework_assignment_memberships"
    __table_args__ = (
        CheckConstraint(
            "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin', 'primary_specialist', 'delegate')",
            name="ck_fam_membership_type",
        ),
        CheckConstraint(
            "status IN ('active', 'replaced', 'revoked', 'expired')",
            name="ck_fam_status",
        ),
        CheckConstraint(
            '"effectiveUntil" IS NULL OR "effectiveUntil" > "effectiveFrom"',
            name="ck_fam_effective_period",
        ),
        Index(
            "uq_fam_one_active_primary_per_role",
            "assignmentId",
            "membershipType",
            unique=True,
            postgresql_where=text(
                "status = 'active' AND \"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin', 'primary_specialist')"
            ),
        ),
        Index("ix_fam_tenant_user_status", "tenantId", "userId", "status"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    assignmentId: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    tenantId: Mapped[str] = mapped_column(String, nullable=False)
    userId: Mapped[str] = mapped_column(String(24), nullable=False)
    membershipType: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    effectiveFrom: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effectiveUntil: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    createdBy: Mapped[str | None] = mapped_column(String(24), nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class FrameworkAssignmentMembershipHistory(Base):
    __tablename__ = "framework_assignment_membership_history"
    __table_args__ = (
        CheckConstraint(
            "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin', 'primary_specialist', 'delegate')",
            name="ck_famh_membership_type",
        ),
        Index("ix_famh_assignment_created", "assignmentId", "createdAt"),
        Index("ix_famh_tenant_actor", "tenantId", "actorId"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    assignmentId: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    tenantId: Mapped[str] = mapped_column(String, nullable=False)
    membershipType: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    previousUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    newUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    actorId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
