"""Endpoint (remote machine) inventory and compliance history.

Written by evidence-collector-service when a machine's agent pushes its status to
POST /evidence-collector/remote-status:

  endpoint_devices        one row per machine - who/what it is, which framework
                          control it is registered against, and its latest result
  endpoint_reports        one row per push - the full enriched payload + summary
  endpoint_check_results  one row per check per push - what makes questions like
                          "which machines currently fail disk encryption?" a query
  endpoint_invitations    one row per setup email sent - the roster of who was asked to install

Every table carries `tenantId` (the organisation), named exactly like the other tenant-scoped
tables on purpose: profile-service's cascade delete removes data from every model that has a
`tenantId` attribute, so deleting an organisation also deletes its machines and reports.
`tenantId` is NULL only for machines/invitations not yet tied to an organisation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from vora_shared.database import Base
from vora_shared.ids import new_id


class EndpointDevice(Base):
    __tablename__ = "endpoint_devices"
    __table_args__ = (
        Index("ix_endpoint_devices_hostname", "hostname"),
        Index("ix_endpoint_devices_tenant", "tenantId"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    # Stable machine identity (Windows MachineGuid / Linux machine-id). Agents older than
    # v0.2 send no device block; their rows use the hostname here until they upgrade.
    device_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    hostname: Mapped[str] = mapped_column(String, nullable=False)

    serial_number: Mapped[str | None] = mapped_column(String, nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    os_family: Mapped[str | None] = mapped_column(String, nullable=True)
    os_name: Mapped[str | None] = mapped_column(String, nullable=True)
    os_version: Mapped[str | None] = mapped_column(String, nullable=True)
    os_build: Mapped[str | None] = mapped_column(String, nullable=True)
    architecture: Mapped[str | None] = mapped_column(String, nullable=True)
    assigned_user: Mapped[str | None] = mapped_column(String, nullable=True)
    mdm_enrolled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    last_boot_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    agent_version: Mapped[str | None] = mapped_column(String, nullable=True)

    # Which framework control this machine is registered against
    # (set by /register-machine, /complete-registration or a matching deployment point)
    deployment_framework_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    merge_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    section_id: Mapped[str | None] = mapped_column(String, nullable=True)
    control_id: Mapped[str | None] = mapped_column(String, nullable=True)
    deployment_point_id: Mapped[str | None] = mapped_column(String, nullable=True)
    registered_email: Mapped[str | None] = mapped_column(String, nullable=True)

    # Latest result, copied here so a fleet dashboard is one cheap query
    last_report_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    last_checkin_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    compliant: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    checks_passed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checks_failed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checks_unknown: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_percent: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class EndpointReport(Base):
    __tablename__ = "endpoint_reports"
    __table_args__ = (
        Index("ix_endpoint_reports_device_time", "device_pk", "collected_at"),
        Index("ix_endpoint_reports_tenant", "tenantId", "collected_at"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    device_pk: Mapped[str] = mapped_column(
        String(24), ForeignKey("endpoint_devices.id", ondelete="CASCADE"), nullable=False
    )
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    schema_version: Mapped[str | None] = mapped_column(String, nullable=True)
    agent_version: Mapped[str | None] = mapped_column(String, nullable=True)

    compliant: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    checks_passed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checks_failed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checks_unknown: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_percent: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)

    # The AI-evaluated evidence document made from this push, when the machine is registered
    deployment_document_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # Full enriched payload exactly as stored on disk (evidence_results, approved flags, SLA dates...)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class EndpointInvitation(Base):
    """One setup email sent (or attempted) to a client - the roster that tells you who was asked
    to install the agent and how far each has got: sent -> registered -> reporting.

    Every send creates a new row, so re-sends keep their history; "the" invitation for an
    address is its most recent row.
    """

    __tablename__ = "endpoint_invitations"
    __table_args__ = (
        CheckConstraint("send_status IN ('sent','failed')", name="ck_endpoint_invitation_send_status"),
        Index("ix_endpoint_invitations_email_sent", "email", "sent_at"),
        Index("ix_endpoint_invitations_hostname", "hostname"),
        Index("ix_endpoint_invitations_tenant", "tenantId", "sent_at"),
        Index("ix_endpoint_invitations_merge", "mergeId", "sent_at"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    # The organisation this invitation is for (None only for a system/API-key send that named none)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    mergeId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    email: Mapped[str] = mapped_column(String, nullable=False)  # stored lower-cased
    client_name: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
        default=None,
        server_default=None,
    )
    send_status: Mapped[str] = mapped_column(String(8), nullable=False)
    send_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Enrollment token: the email link carries it, the installer sends it with every report, and it
    # tells the server which organisation (and control) a machine belongs to - no manual hostname
    # matching. Only its SHA-256 is stored; the token itself exists only in the email.
    token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Filled in when the machine first reports with the token (or by /complete-registration)
    hostname: Mapped[str | None] = mapped_column(String, nullable=True)
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    device_pk: Mapped[str | None] = mapped_column(
        String(24), ForeignKey("endpoint_devices.id", ondelete="SET NULL"), nullable=True
    )


class EndpointCheckResult(Base):
    __tablename__ = "endpoint_check_results"
    __table_args__ = (
        CheckConstraint("status IN ('pass','fail','unknown')", name="ck_endpoint_check_status"),
        Index("ix_endpoint_check_device", "device_pk", "control_id", "check_name", "collected_at"),
        Index("ix_endpoint_check_status", "check_name", "status", "collected_at"),
        Index("ix_endpoint_check_tenant", "tenantId", "check_name", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    report_id: Mapped[str] = mapped_column(
        String(24), ForeignKey("endpoint_reports.id", ondelete="CASCADE"), nullable=False
    )
    device_pk: Mapped[str] = mapped_column(
        String(24), ForeignKey("endpoint_devices.id", ondelete="CASCADE"), nullable=False
    )
    control_id: Mapped[str] = mapped_column(String, nullable=False)  # A.8.1, A.8.5 ...
    check_name: Mapped[str] = mapped_column(String, nullable=False)
    expected: Mapped[str | None] = mapped_column(Text, nullable=True)
    actual: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(8), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
