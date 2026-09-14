"""AI pipeline tables (formerly per-service Mongo collections in Shaili)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, TypedDict

from sqlalchemy import DateTime, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


# ═══════════════════════════════════════════════════════════════════════════
# TypedDict for Deployment Compliance Analysis JSON structure
# ═══════════════════════════════════════════════════════════════════════════

class LLMAnalysis(TypedDict):
    """LLM response for a deployment point analysis."""
    reason: str
    relevant: bool
    agent_name: str
    confidence: str  # e.g., "high", "medium", "low"
    recommendation: str


class DeploymentComplianceRecord(TypedDict):
    """Single deployment point analysis result."""
    dp_id: str
    file_id: str
    agent_name: str
    llm_analysis: LLMAnalysis
    deployment_point: str
    match_percentage: str  # e.g., "67.35%"
    similarity_score: float  # 0-100
    compliance_status: str  # "Compliant", "Non-Compliant", "Partial"


class ControlAnalysisData(TypedDict):
    """Analysis results for a single control."""
    control_id: str
    records: list[DeploymentComplianceRecord]


class DeploymentComplianceAnalysisJSON(TypedDict):
    """Complete analysis results JSON structure."""
    data: list[ControlAnalysisData]
    status: str  # e.g., "processed"
    processed_at: str  # ISO timestamp


class AgentPrompt(Base):
    __tablename__ = "agent_prompts"

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)






class UploadedFile(Base):
    __tablename__ = "uploaded_files"
    __table_args__ = (Index("ix_uploaded_files_ref", "ref_id"),)

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    ref_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String, nullable=True)
    s3_url: Mapped[str | None] = mapped_column(String, nullable=True)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class DeploymentComplianceAnalysis(Base):
    """
    Store AI agent analysis results for deployment documents against assignment frameworks.
    
    The analysis_results field contains a DeploymentComplianceAnalysisJSON typed dict with:
    - data: Array of controls with their deployment point analysis records
    - status: Processing status ("processed", etc.)
    - processed_at: ISO timestamp
    
    See TypedDict definitions above for exact structure:
    - DeploymentComplianceAnalysisJSON: Top-level structure
    - ControlAnalysisData: Single control with its records
    - DeploymentComplianceRecord: Individual deployment point analysis
    - LLMAnalysis: LLM response details
    
    Example analysis_results:
    {
        "data": [
            {
                "control_id": "7.4.1",
                "records": [
                    {
                        "dp_id": "DP-001",
                        "file_id": "6aa78523c84f58afb670b2ea",
                        "agent_name": "Support & Resources Agent",
                        "llm_analysis": {
                            "reason": "The document provides evidence...",
                            "relevant": true,
                            "agent_name": "Support & Resources Agent",
                            "confidence": "high",
                            "recommendation": "APPROVED FOR IMPLEMENTATION..."
                        },
                        "deployment_point": "Define clear purchase requirements...",
                        "match_percentage": "67.35%",
                        "similarity_score": 67.35,
                        "compliance_status": "Compliant"
                    }
                ]
            }
        ],
        "status": "processed",
        "processed_at": "2026-09-14T05:59:29.001270+00:00"
    }
    """
    __tablename__ = "deployment_compliance_analysis"
    __table_args__ = (
        UniqueConstraint(
            "deployment_document_id",
            "assignment_framework_id",
            name="uq_dca_doc_assignment",
        ),
        Index("ix_dca_deployment_doc", "deployment_document_id"),
        Index("ix_dca_assignment_fw", "assignment_framework_id"),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    
    # Deployment document details
    deployment_document_id: Mapped[str] = mapped_column(String(24), nullable=False)
    
    # Framework details from deployment document
    deployment_framework_id: Mapped[str] = mapped_column(String(24), nullable=False)
    deployment_framework_version: Mapped[str] = mapped_column(String, nullable=False)
    framework_name: Mapped[str] = mapped_column(String, nullable=False)
    framework_version: Mapped[str] = mapped_column(String, nullable=False)
    
    # Assignment framework (for comparison)
    assignment_framework_id: Mapped[str] = mapped_column(String(24), nullable=False)
    
    # Complete analysis results as JSONB - see DeploymentComplianceAnalysisJSON TypedDict for structure
    analysis_results: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    
    # Timestamps
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

