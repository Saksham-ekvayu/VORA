"""`organizations` table — owning service: profile-service."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Index, String, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id
from vora_shared.models.mixins import SoftDeleteTimestampMixin
from vora_shared.roles import ROLE_SUPERADMIN


class AddressBlock(BaseModel):
    country: str | None = None
    state: str | None = None
    city: str | None = None
    locality: str | None = None


class OrganizationAddress(BaseModel):
    permanentAddress: AddressBlock = Field(default_factory=AddressBlock)
    temporaryAddress: AddressBlock = Field(default_factory=AddressBlock)


class OrganizationCreatedBy(BaseModel):
    type: str = ROLE_SUPERADMIN
    userId: str | None = None


class Organization(SoftDeleteTimestampMixin, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        Index("ix_organizations_is_deleted", "isDeleted"),
        Index("ix_organizations_tenant", "tenantId", unique=True),
        Index("ix_organizations_email", "email", unique=True),
        Index("ix_organizations_active", "isActive"),
        Index("ix_organizations_created", "createdAt"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    secondaryPhone: Mapped[str | None] = mapped_column(String, nullable=True)
    isActive: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    avatar: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdBy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
