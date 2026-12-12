import copy
import hashlib
import json
import logging
import os

# =========================================
# PROCESSED FILES
# =========================================
# =========================================
# PROCESSED FILES
# =========================================
import sys
from pathlib import Path
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.document_extraction_helper import get_or_create_document_extraction
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentComplianceAnalysisResult,
    DeploymentDocument,
    DeploymentFramework,
    DeploymentPackageMerge,
    DocumentExtraction,
    FrameworkAssignment,
    ProcessedFile,
    SourceConfig,
    SourceCredential,
)
from vora_shared.models.deployment_document import DeploymentFrameworkDocument

from app.collectors.file_converter import NATIVE_EXTENSIONS

logger = logging.getLogger(__name__)


shared_path = Path(__file__).resolve().parents[3] / "shared"
sys.path.insert(0, str(shared_path))


def generate_file_hash(file_path: str) -> str:
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


async def get_deployment_document_by_hash(
    db: AsyncSession,
    file_hash: str,
    deployment_framework_id: str | None = None,
):
    """
    Look up a deployment_documents row by file content hash.

    Scoped to `deployment_framework_id` when given, since the same source path
    (and therefore the same file/hash) can be deployed under multiple frameworks,
    and each framework needs its own deployment_documents row. Left unscoped only
    for callers that don't have a framework context (e.g. a hash-based retry
    lookup with no framework to filter on).
    """
    stmt = select(DeploymentDocument)
    if deployment_framework_id is not None:
        stmt = stmt.where(DeploymentDocument.deploymentFrameworkId == deployment_framework_id)

    result = await db.execute(stmt)

    documents: list[Any] = list(result.scalars().all())

    for doc in documents:
        if doc.document.get("fileHash") == file_hash:
            return doc

    return None


async def save_deployment_document(
    db: AsyncSession,
    framework: dict,
    file_path: str,
    file_source: str,
    uploaded_by: str = "system-pipeline",
):
    logger.info("Saving deployment document for: %s", file_path)

    if not os.path.exists(file_path):
        raise FileNotFoundError(file_path)

    file_hash = generate_file_hash(file_path)

    existing = await get_deployment_document_by_hash(db, file_hash, framework["framework_id"])
    if existing:
        logger.info("Document already exists: %s", existing.id)
        if not existing.packageVersion and framework.get("package_version"):
            existing.packageVersion = framework.get("package_version")
            await db.commit()
            await db.refresh(existing)
        extraction_data = await get_or_create_document_extraction(db, file_hash)
        return existing, extraction_data["status"]

    file_name = os.path.basename(file_path)
    ext = file_name.split(".")[-1].lower()

    # Formats the AI extraction service reads; everything else is converted to
    # .txt before this point (app/collectors/file_converter.py)
    if ext not in NATIVE_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}")

    # The shared DeploymentFrameworkDocument model only lists pdf/doc/docx as
    # fileType, but the AI extraction also reads xls/xlsx/txt/csv/json. Validate
    # every other field through the model, then store the file's real type.
    model_file_types = {"pdf", "doc", "docx"}
    document_payload = DeploymentFrameworkDocument(
        fileId=new_id(),
        fileUrl=file_path,
        fileHash=file_hash,
        originalFileName=file_name,
        fileSize=os.path.getsize(file_path),
        fileType=cast(Literal["pdf", "doc", "docx"], ext if ext in model_file_types else "pdf"),
        fileVersion=framework["package_version"],
        fileSource=file_source,
    )
    document = document_payload.model_dump(mode="json")
    document["fileType"] = ext

    extraction_data = await get_or_create_document_extraction(db, file_hash)
    ai_extraction_id = extraction_data["id"]
    extraction_status = extraction_data["status"]
    document["aiExtraction"] = ai_extraction_id

    deployment_document = DeploymentDocument(
        tenantId=framework["tenant_id"],
        deploymentFrameworkId=framework["framework_id"],
        frameworkName=framework["framework_name"],
        frameworkCode=framework.get("framework_code"),
        frameworkVersion=framework.get("framework_version"),
        packageVersion=framework.get("package_version"),
        uploadedBy=uploaded_by,
        document=document,
    )

    db.add(deployment_document)

    await db.flush()
    await db.commit()
    await db.refresh(deployment_document)

    logger.info("Deployment document saved successfully: %s", deployment_document.id)

    return deployment_document, extraction_status


async def update_document_ai_extraction(db: AsyncSession, document_id: str, extraction_id: str):
    result = await db.execute(select(DeploymentDocument).where(DeploymentDocument.id == document_id))
    deployment_document = result.scalar_one_or_none()

    if not deployment_document:
        return None

    document = dict(deployment_document.document)
    document["aiExtraction"] = extraction_id
    deployment_document.document = document

    await db.commit()
    await db.refresh(deployment_document)

    return deployment_document


async def is_processed(db: AsyncSession, file_path: str, deployment_framework_id: str):
    """
    A file is only "processed" for the specific framework it was processed
    under. The same source path can be shared by multiple deployment
    frameworks, and each one needs its own pass over the file.
    """
    result = await db.execute(
        select(ProcessedFile).where(
            ProcessedFile.file_path == file_path,
            ProcessedFile.deployment_framework_id == deployment_framework_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def mark_processed(
    db: AsyncSession,
    file_path: str,
    deployment_framework_id: str,
    status: str = "done",
) -> bool:
    try:
        processed = ProcessedFile(
            file_path=file_path,
            deployment_framework_id=deployment_framework_id,
            status=status,
        )

        db.add(processed)
        await db.flush()

        return True

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("mark_processed error")
        return False


# =========================================
# SOURCE CONFIG / CREDENTIALS
# =========================================


async def save_source_config(
    db: AsyncSession,
    data,
) -> int | None:
    try:
        source_config = SourceConfig(
            control_name=data.control_name,
            dp_name=data.dp_name,
            organization_name=data.organization_name,
            source_type=data.source_type,
            source_name=data.source_name,
        )
        db.add(source_config)
        await db.flush()  # gets generated ID

        credential = SourceCredential(
            source_config_id=source_config.id,
            config_json=json.dumps(data.config_json),
        )

        db.add(credential)

        await db.flush()
        await db.refresh(source_config)

        return source_config.id

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("save_source_config error")
        return None


# =========================================
# FULL CONFIG
# =========================================


async def save_full_config(
    db: AsyncSession,
    data,
):
    source_config_id = await save_source_config(
        db,
        data.source_config,
    )

    return {
        "source_config_id": source_config_id,
        "sections_success": True,
    }


# =========================================
# GET SOURCE CONFIGS
# =========================================


async def get_source_configs(
    db: AsyncSession,
):
    result = await db.execute(select(SourceConfig))

    configs: list[Any] = list(result.scalars().all())

    response = []

    for config in configs:
        response.append(
            {
                "id": config.id,
                "control_name": config.control_name,
                "dp_name": config.dp_name,
                "organization_name": config.organization_name,
                "source_type": config.source_type,
                "source_name": config.source_name,
                "is_active": config.is_active,
                "created_at": config.created_at,
            }
        )

    return response


async def _load_assignments_by_id(
    db: AsyncSession, assignment_ids: set[str]
) -> dict[str, FrameworkAssignment]:
    if not assignment_ids:
        return {}
    result = await db.execute(select(FrameworkAssignment).where(FrameworkAssignment.id.in_(assignment_ids)))
    rows: list[Any] = list(result.scalars().all())
    return {str(row.id): row for row in rows}


def _framework_assignment_state(
    framework: DeploymentFramework,
    assignments_by_id: dict[str, FrameworkAssignment],
) -> tuple[bool, str, Any | None]:
    """Return (is_active, reason_or_status, subscription_ends_at) for a DeploymentFramework."""
    assignment_id = getattr(framework, "assignedFrameworkId", None)
    if not assignment_id or str(assignment_id) == str(framework.id):
        return True, "active", None

    assignment = assignments_by_id.get(str(assignment_id))
    if not assignment or getattr(assignment, "isDeleted", False):
        return False, "not_found", None

    sub_status = assignment_subscription_status(assignment)
    ends_at = getattr(assignment, "subscriptionEndsAt", None)

    if assignment.status != "assigned":
        return False, "revoked" if assignment.status == "revoked" else "inactive", ends_at
    if sub_status != "active":
        return False, sub_status, ends_at
    return True, "active", ends_at


def _lock_message_for_reason(reason: str) -> str:
    messages_by_reason = {
        "expired": (
            "Framework subscription has expired. Evidence collection, monitoring, "
            "and path configuration are disabled until renewed."
        ),
        "revoked": (
            "Framework assignment has been revoked. Evidence collection, monitoring, "
            "and path configuration are disabled."
        ),
        "scheduled": (
            "Framework subscription has not started yet. Evidence collection, monitoring, "
            "and path configuration are disabled."
        ),
        "incomplete": (
            "Framework subscription has an incomplete date range. Evidence collection, "
            "monitoring, and path configuration are disabled."
        ),
        "inactive": (
            "Framework assignment is not active. Evidence collection, monitoring, "
            "and path configuration are disabled."
        ),
        "not_found": (
            "Assigned framework record was not found. Evidence collection, monitoring, "
            "and path configuration are disabled."
        ),
        "no_live_framework": (
            "No active assigned live framework is available for Evidence Collector operations."
        ),
        "no_assigned_framework": (
            "No framework is assigned to you as Primary Org IT Admin. Evidence collection, "
            "monitoring, and path configuration are disabled."
        ),
    }
    return messages_by_reason.get(
        reason,
        "Evidence Collector operations are disabled because no active assigned framework is available.",
    )


def _summarize_live_frameworks(
    live_frameworks: list[Any], assignments_by_id: dict[str, Any]
) -> tuple[list[dict[str, Any]], bool, str | None, Any | None]:
    summaries: list[dict[str, Any]] = []
    has_active = False
    first_inactive_reason: str | None = None
    first_ends_at: Any | None = None

    for fw in live_frameworks:
        is_active, reason, ends_at = _framework_assignment_state(fw, assignments_by_id)
        live_pkg = next((pkg for pkg in (fw.packages or []) if pkg.get("status") == "live"), None)
        if is_active:
            has_active = True
        elif first_inactive_reason is None:
            first_inactive_reason = reason
            first_ends_at = ends_at
        summaries.append(
            {
                "frameworkId": str(fw.id),
                "frameworkName": fw.frameworkName,
                "frameworkVersion": fw.frameworkVersion,
                "packageVersion": live_pkg.get("packageVersion") if live_pkg else None,
                "isActive": is_active,
                "status": reason,
                "subscriptionEndsAt": ends_at.isoformat() if ends_at else None,
            }
        )
    return summaries, has_active, first_inactive_reason, first_ends_at


async def get_tenant_evidence_collector_access(
    db: AsyncSession,
    tenant_id: str | None,
    assigned_framework_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Check whether the tenant has at least one live framework with an active assignment & subscription."""
    if assigned_framework_ids is not None and not assigned_framework_ids:
        return {
            "hasActiveFramework": False,
            "reason": "no_assigned_framework",
            "message": _lock_message_for_reason("no_assigned_framework"),
            "subscriptionEndsAt": None,
            "frameworks": [],
        }

    stmt = select(DeploymentFramework)
    if tenant_id is not None:
        stmt = stmt.where(DeploymentFramework.tenantId == str(tenant_id))
    if assigned_framework_ids is not None:
        stmt = stmt.where(DeploymentFramework.assignedFrameworkId.in_(list(assigned_framework_ids)))

    frameworks: list[Any] = list((await db.execute(stmt)).scalars().all())
    live_frameworks = [
        fw for fw in frameworks if any(pkg.get("status") == "live" for pkg in (fw.packages or []))
    ]
    assignment_ids = {
        str(fw.assignedFrameworkId)
        for fw in live_frameworks
        if getattr(fw, "assignedFrameworkId", None) and str(fw.assignedFrameworkId) != str(fw.id)
    }
    assignments_by_id = await _load_assignments_by_id(db, assignment_ids)
    summaries, has_active, first_inactive_reason, first_ends_at = _summarize_live_frameworks(
        live_frameworks, assignments_by_id
    )

    if has_active:
        return {
            "hasActiveFramework": True,
            "reason": None,
            "message": "",
            "subscriptionEndsAt": None,
            "frameworks": summaries,
        }

    effective_reason = first_inactive_reason or "no_live_framework"
    return {
        "hasActiveFramework": False,
        "reason": effective_reason,
        "message": _lock_message_for_reason(effective_reason),
        "subscriptionEndsAt": first_ends_at.isoformat() if first_ends_at else None,
        "frameworks": summaries,
    }


async def check_merge_id_assignment_active(db: AsyncSession, merge_id: str) -> tuple[bool, str | None]:
    """Return (is_active, lock_message) for the framework owning `merge_id`."""
    frameworks: list[Any] = list((await db.execute(select(DeploymentFramework))).scalars().all())
    matched_fw = None
    for fw in frameworks:
        for pkg in fw.packages or []:
            if pkg.get("status") == "live" and str(pkg.get("mergeDocument")) == str(merge_id):
                matched_fw = fw
                break
        if matched_fw is not None:
            break

    if matched_fw is None:
        return False, None

    assignment_id = getattr(matched_fw, "assignedFrameworkId", None)
    assignments_by_id = await _load_assignments_by_id(db, {str(assignment_id)} if assignment_id else set())
    is_active, reason, _ = _framework_assignment_state(matched_fw, assignments_by_id)
    if is_active:
        return True, None
    return False, _lock_message_for_reason(reason)


async def get_live_package(
    db: AsyncSession,
    scope: str | None = None,
    assigned_framework_ids: set[str] | None = None,
    framework_id: str | None = None,
):
    """
    Return the latest LIVE deployment package from deployment_frameworks
    whose framework assignment and subscription are active.
    """
    live = await get_live_frameworks(db)
    if scope is not None:
        live = [f for f in live if f.get("tenant_id") == scope]
    if assigned_framework_ids is not None:
        live = [f for f in live if str(f.get("assigned_framework_id") or "") in assigned_framework_ids]
    if framework_id is not None:
        live = [f for f in live if str(f.get("framework_id") or "") == str(framework_id)]
    if not live:
        return None
    first = live[0]
    return {
        "framework_id": first["framework_id"],
        "assigned_framework_id": first.get("assigned_framework_id"),
        "framework_name": first["framework_name"],
        "package_version": first["package_version"],
        "merge_document": first["merge_document"],
        "documents": first.get("documents", []),
    }


async def get_live_framework(db: AsyncSession):
    live = await get_live_frameworks(db)
    return live[0] if live else None


async def get_live_frameworks(db: AsyncSession):
    """
    Return every LIVE deployment package across all frameworks whose
    FrameworkAssignment is assigned (not revoked) and subscription is active.
    """
    result = await db.execute(select(DeploymentFramework).order_by(DeploymentFramework.updatedAt.desc()))
    frameworks: list[Any] = list(result.scalars().all())
    assignment_ids = {
        str(fw.assignedFrameworkId)
        for fw in frameworks
        if getattr(fw, "assignedFrameworkId", None) and str(fw.assignedFrameworkId) != str(fw.id)
    }
    assignments_by_id = await _load_assignments_by_id(db, assignment_ids)

    live = []

    for framework in frameworks:
        is_active, _, _ = _framework_assignment_state(framework, assignments_by_id)
        if not is_active:
            continue
        for pkg in framework.packages or []:
            if pkg.get("status") == "live":
                live.append(
                    {
                        "framework_id": framework.id,
                        "assigned_framework_id": (
                            str(framework.assignedFrameworkId)
                            if getattr(framework, "assignedFrameworkId", None)
                            else None
                        ),
                        "tenant_id": framework.tenantId,
                        "framework_name": framework.frameworkName,
                        "framework_code": framework.frameworkCode,
                        "framework_version": framework.frameworkVersion,
                        "package_version": pkg.get("packageVersion"),
                        "merge_document": pkg.get("mergeDocument"),
                        "documents": pkg.get("documents", []),
                    }
                )

    return live


async def get_framework_merge(db: AsyncSession, merge_id: str):
    result = await db.execute(select(DeploymentPackageMerge).where(DeploymentPackageMerge.id == merge_id))

    merge = result.scalar_one_or_none()

    if not merge:
        return None

    return {
        "id": merge.id,
        "controls": merge.controls,
        "summary": merge.summary,
        "status": merge.status,
        "file_hashes": merge.fileHashes,
    }


async def get_ai_extraction_status_for_hostname(
    db: AsyncSession, hostname: str, deployment_framework_ids: set[str] | None = None
) -> dict | None:
    """
    Whether a remote-agent-pushed machine's data ever actually became a
    deployment_documents row with AI extraction completed - i.e. whether the
    document/evidence pipeline (process_collected_file in controller.py)
    really ran for it, not just whether raw status JSON was received.
    Returns None if no document was ever created for this host (e.g. no
    deployment point registered yet, so ingest skipped the AI-agent path).

    A hostname is not unique across organisations, so callers that know which frameworks
    are relevant (the machine's organisation's) pass `deployment_framework_ids` to keep another
    organisation's same-named machine from being picked up.
    """
    prefix = f"agent://{hostname}/"
    query = select(DeploymentDocument)
    if deployment_framework_ids is not None:
        query = query.where(DeploymentDocument.deploymentFrameworkId.in_(deployment_framework_ids))
    result = await db.execute(query)
    documents: list[Any] = list(result.scalars().all())

    matches = [d for d in documents if (d.document or {}).get("fileSource", "").startswith(prefix)]
    if not matches:
        return None

    latest = max(matches, key=lambda d: (d.document or {}).get("fileSource", ""))
    extraction_id = (latest.document or {}).get("aiExtraction")

    return {
        "document_id": latest.id,
        "extraction_id": extraction_id,
        "has_extraction": bool(extraction_id),
    }


async def get_framework_evidence_map(db: AsyncSession, framework_id: str) -> list[dict]:
    """
    Every deployment_documents row saved under this framework, with its
    fileSource and whether AI extraction actually completed on it. Used to
    check which of a framework's deployment points already have real,
    evaluated evidence vs. just a configured path with nothing behind it.
    """
    result = await db.execute(
        select(DeploymentDocument).where(DeploymentDocument.deploymentFrameworkId == framework_id)
    )
    documents: list[Any] = list(result.scalars().all())

    return [
        {
            "file_source": (d.document or {}).get("fileSource", ""),
            "has_extraction": bool((d.document or {}).get("aiExtraction")),
        }
        for d in documents
    ]


def _find_control_deployment_points(
    controls: dict[str, Any], section_id: str, control_id: str
) -> list[dict[str, Any]] | None:
    for section in controls.get("controls_data", []):
        if section.get("id") != section_id:
            continue
        for control in section.get("controls", []):
            if control.get("id") == control_id:
                return control.get("deployment_points", [])
    return None


def _claim_deployment_point_slot(
    deployment_points: list[dict[str, Any]], hostname: str, source: str
) -> tuple[dict[str, Any] | None, bool]:
    existing = next(
        (dp for dp in deployment_points if dp.get("source") == source and dp.get("path") == hostname),
        None,
    )
    if existing is not None:
        return existing, False

    empty_point = next(
        (dp for dp in deployment_points if not dp.get("path") and not dp.get("source")),
        None,
    )
    if empty_point is None:
        return None, False

    empty_point["path"] = hostname
    empty_point["source"] = source
    return empty_point, True


async def register_remote_agent_deployment_point(
    db: AsyncSession,
    merge_id: str,
    section_id: str,
    control_id: str,
    hostname: str,
    source: str = "remote_agent",
):
    """
    Claim the first empty deployment-point slot under the given section/control
    in the merge document's JSONB `controls` column (idempotent per hostname).
    """
    result = await db.execute(select(DeploymentPackageMerge).where(DeploymentPackageMerge.id == merge_id))
    merge = result.scalar_one_or_none()
    if not merge:
        return None

    controls = copy.deepcopy(merge.controls or {})
    deployment_points = _find_control_deployment_points(controls, section_id, control_id)
    if deployment_points is None:
        return None

    point, changed = _claim_deployment_point_slot(deployment_points, hostname, source)
    if changed:
        merge.controls = controls
        await db.commit()
        await db.refresh(merge)
    return point


async def get_pending_or_failed_extractions(db: AsyncSession):
    """
    Return every document_extractions row whose status is 'pending' or
    'failed' (i.e. not yet 'extracted'), so those documents can be
    retried against AI extraction.
    """
    result = await db.execute(select(DocumentExtraction))
    extractions: list[Any] = list(result.scalars().all())

    pending_or_failed = []
    for extraction in extractions:
        data = extraction.aiExtraction or {}
        status = data.get("status")

        if status in ("pending", "failed"):
            document = data.get("document", {})
            pending_or_failed.append(
                {
                    "extraction_id": extraction.id,
                    "file_hash": extraction.fileHash,
                    "status": status,
                    "file_url": document.get("fileUrl"),
                    "original_file_name": document.get("originalFileName"),
                }
            )

    return pending_or_failed


# Extraction statuses (extract-controls-service) grouped for the run report
EXTRACTION_DONE = {"extracted", "completed", "merged"}
EXTRACTION_FAILED = {"failed"}


def _classify_extraction_state(status: str | None) -> str:
    if status is None:
        return "not_started"
    if status in EXTRACTION_DONE:
        return "done"
    if status in EXTRACTION_FAILED:
        return "failed"
    return "in_progress"


def _parse_evaluated_doc_ids(latest: Any, doc_ids: set[Any]) -> set[Any]:
    if latest is None:
        return set()
    raw_doc_ids = getattr(latest, "deploymentDocumentIds", None) or []
    if isinstance(raw_doc_ids, str):
        try:
            ids = json.loads(raw_doc_ids)
        except ValueError:
            ids = [raw_doc_ids]
    else:
        ids = raw_doc_ids
    return doc_ids.intersection(ids if isinstance(ids, list) else [])


async def get_framework_pipeline_status(db: AsyncSession, framework_id: str) -> dict:
    """
    Where every document of one deployment framework stands, for the
    human-readable run report in the live logs.
    """
    docs_result = await db.execute(
        select(DeploymentDocument).where(DeploymentDocument.deploymentFrameworkId == framework_id)
    )
    documents: list[Any] = list(docs_result.scalars().all())
    doc_ids = {d.id for d in documents}
    hashes = {(d.document or {}).get("fileHash") for d in documents} - {None}

    status_by_hash: dict[str, str] = {}
    if hashes:
        ext_result = await db.execute(
            select(DocumentExtraction).where(DocumentExtraction.fileHash.in_(hashes))
        )
        extractions: list[Any] = list(ext_result.scalars().all())
        for row in extractions:
            status_by_hash[row.fileHash] = str((row.aiExtraction or {}).get("status") or "")

    extraction = {"done": 0, "in_progress": 0, "failed": 0, "not_started": 0}
    files: list[dict] = []
    for d in documents:
        state = _classify_extraction_state(status_by_hash.get(str((d.document or {}).get("fileHash"))))
        extraction[state] += 1
        files.append(
            {"id": d.id, "name": (d.document or {}).get("originalFileName") or d.id, "extraction": state}
        )

    latest = (
        await db.execute(
            select(DeploymentComplianceAnalysis)
            .where(DeploymentComplianceAnalysis.deploymentFrameworkId == framework_id)
            .order_by(DeploymentComplianceAnalysis.updatedAt.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    completed_result = None
    if latest is not None and latest.resultHistory:
        result_ids = [entry["resulthistoryId"] for entry in latest.resultHistory]
        completed_result = (
            await db.execute(
                select(DeploymentComplianceAnalysisResult)
                .where(
                    DeploymentComplianceAnalysisResult.id.in_(result_ids),
                    DeploymentComplianceAnalysisResult.status == "completed",
                )
                .order_by(DeploymentComplianceAnalysisResult.createdAt.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
    last_run = completed_result.createdAt if completed_result is not None else None
    evaluated_ids = _parse_evaluated_doc_ids(latest, doc_ids) if completed_result else set()
    for file in files:
        file["evaluated"] = file.pop("id") in evaluated_ids
    files.sort(key=lambda file: str(file["name"]).lower())

    return {
        "documents": len(documents),
        "files": files,
        "extraction": extraction,
        "compliance": {"evaluated": len(evaluated_ids), "last_run": last_run},
    }
