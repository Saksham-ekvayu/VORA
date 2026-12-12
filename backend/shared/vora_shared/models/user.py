"""`users` table — owning services: authentication + profile."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, and_, column, false, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id
from vora_shared.roles import (
    ORG_ADMIN_UNIQUE_INDEX_NAME,
    ROLE_ORG_ADMIN,
    ROLE_SUPERADMIN,
    SUPERADMIN_UNIQUE_INDEX_NAME,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UserOtp(BaseModel):
    """One-time password for user verification."""

    code: str | None = None
    expiresAt: datetime | None = None
    purpose: str | None = None


class UserCreatedBy(BaseModel):
    """Metadata regarding who created the user."""

    type: Literal["self", "superadmin", "org-admin"] = "self"
    userId: str | None = None


class User(Base):  # pylint: disable=too-few-public-methods
    """SQLAlchemy model for storing user accounts."""

    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_is_deleted", "isDeleted"),
        Index("ix_users_tenant_email", "tenantId", "email", unique=True),
        Index("ix_users_email", "email", unique=True),
        Index("ix_users_tenant_phone", "tenantId", "phone"),
        Index("ix_users_tenant_role", "tenantId", "role"),
        Index(
            SUPERADMIN_UNIQUE_INDEX_NAME,
            "role",
            unique=True,
            postgresql_where=column("role") == ROLE_SUPERADMIN,
            sqlite_where=column("role") == ROLE_SUPERADMIN,
        ),
        Index(
            ORG_ADMIN_UNIQUE_INDEX_NAME,
            "tenantId",
            unique=True,
            postgresql_where=and_(
                column("role") == ROLE_ORG_ADMIN,
                column("tenantId").is_not(None),
                column("isDeleted").is_(False),
            ),
            sqlite_where=and_(
                column("role") == ROLE_ORG_ADMIN,
                column("tenantId").is_not(None),
                column("isDeleted").is_(False),
            ),
        ),
        Index("ix_users_tenant_active", "tenantId", "isActive"),
        Index("ix_users_tenant_created", "tenantId", "createdAt"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    avatar: Mapped[str | None] = mapped_column(String, nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    secondaryPhone: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[str] = mapped_column(String, nullable=False)
    designation: Mapped[str | None] = mapped_column(String, nullable=True)
    password: Mapped[str] = mapped_column(String, nullable=False, default="")
    isEmailVerified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    isActive: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    otp: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    tokenVersion: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    createdBy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    isDeleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false(), index=False
    )
    needsPasswordChange: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    mfaEnabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    mfaSecretEncrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfaPendingSecretEncrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfaPendingSecretExpiresAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfaEnrolledAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfaRecoveryCodes: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    mfaLastUsedStep: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mfaChallengeNonce: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mfaFailedAttempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    mfaLockedUntil: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deletedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deletedBy: Mapped[str | None] = mapped_column(String(24), nullable=True)
    deletionReason: Mapped[str | None] = mapped_column(Text, nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    def to_dict(self) -> dict[str, Any]:
        """Convert the User instance to a dictionary representation."""
        return {
            "id": self.id,
            "_id": self.id,
            "tenantId": self.tenantId,
            "avatar": self.avatar,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "secondaryPhone": self.secondaryPhone,
            "role": self.role,
            "designation": self.designation,
            "isEmailVerified": self.isEmailVerified,
            "isActive": self.isActive,
            "otp": self.otp,
            "tokenVersion": self.tokenVersion,
            "needsPasswordChange": self.needsPasswordChange,
            "mfaEnabled": bool(self.mfaEnabled),
            "mfaEnrolledAt": self.mfaEnrolledAt,
            "createdBy": self.createdBy,
            "createdAt": self.createdAt,
            "updatedAt": self.updatedAt,
        }


class MfaRateLimit(Base):  # pylint: disable=too-few-public-methods
    """Distributed PostgreSQL-backed IP rate-limit counters for MFA endpoints."""

    __tablename__ = "mfa_rate_limits"
    __table_args__ = (Index("ix_mfa_rate_limits_window_start", "windowStart"),)

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    windowStart: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
