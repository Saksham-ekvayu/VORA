"""`frameworks` table — owning service: framework-service."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.data_format import utcnow as _utcnow
from vora_shared.database import Base
from vora_shared.ids import new_id
from vora_shared.models.mixins import SoftDeleteTimestampMixin

ApprovalStatus = Literal["pending", "approved", "rejected"]
FrameworkType = Literal["custom", "industry"]


class FrameworkDocumentEntry(BaseModel):
    fileId: str
    originalFileName: str
    fileUrl: str
    fileHash: str
    fileSize: int
    fileType: str
    uploadedBy: str | None = None
    aiExtractionId: str | None = None
    uploadedAt: datetime = Field(default_factory=_utcnow)


class Approval(BaseModel):
    status: ApprovalStatus = "pending"
    by: str | None = None
    date: datetime | None = None
    remark: str | None = None


class Framework(SoftDeleteTimestampMixin, Base):
    __tablename__ = "frameworks"
    __table_args__ = (
        Index("ix_frameworks_is_deleted", "isDeleted"),
        Index(
            "ix_frameworks_uploader_cat_ver",
            "uploadedBy",
            "frameworkCategoryId",
            "frameworkVersion",
            unique=True,
        ),
        Index("ix_frameworks_uploaded_by", "uploadedBy"),
        Index("ix_frameworks_created", "createdAt"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    frameworkName: Mapped[str] = mapped_column(String, nullable=False)
    frameworkVersion: Mapped[str] = mapped_column(String, nullable=False)
    frameworkCategoryId: Mapped[str] = mapped_column(String(24), nullable=False)
    frameworkCode: Mapped[str] = mapped_column(String, nullable=False)
    frameworkType: Mapped[FrameworkType] = mapped_column(String, nullable=False)
    uploadedBy: Mapped[str] = mapped_column(String(24), nullable=False)
    documents: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    mergeId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    approval: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
