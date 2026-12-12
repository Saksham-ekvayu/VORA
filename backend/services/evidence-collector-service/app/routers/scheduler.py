import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.auth import authenticate_system_or_user
from vora_shared.database import get_session
from vora_shared.models import EndpointInvitation
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST, ROLE_ORG_IT_ADMIN
from vora_shared.websockets import authenticate_ws

from app.collectors.pending_registration_store import delete_pending, get_pending
from app.db.endpoint_store import (
    live_merge_tenants,
    mark_invitation_registered,
    record_registration,
)
from app.db.enrollment import note_download, valid_token_format
from app.db.queries import (
    check_merge_id_assignment_active,
    get_framework_evidence_map,
    get_framework_merge,
    get_live_frameworks,
    get_tenant_evidence_collector_access,
    register_remote_agent_deployment_point,
    save_full_config,
)
from app.helpers.scheduler_helper import (
    download_link,
    fail_invitation,
    framework_coverage_summary,
    machine_framework_summary,
    matching_machine_controls,
    open_invitation,
    read_bulk_recipients,
    resolve_email_identity,
    send_one_agent_email,
)
from app.pipeline.helpers import (
    count_deployment_points,
    extract_deployment_points,
    group_paths_by_source,
)
from app.routers.report_files import router as report_files_router
from app.scheduler import (
    scheduler_broadcaster,
    scheduler_status,
    start_dynamic_scheduler,
    stop_scheduler,
)
from app.schemas.invitation_schema import (
    BulkSendResponse,
    SendEmailResponse,
)
from app.schemas.remote_status_schema import (
    CompleteRegistrationRequest,
    RegisterMachineRequest,
    SendAgentEmailRequest,
)
from app.schemas.scheduler_schema import StartSchedulerRequest
from app.schemas.source_schema import FullConfigRequest
from app.services.tenant_scope import (
    frameworks_in_scope,
    resolve_it_admin_assignment_ids,
    resolve_send_tenant,
    tenant_scope,
)
from app.services.workflow_tracking import record_setup_progress

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Evidence Collector APIs"])

_REMOTE_AGENT_SCRIPT = Path(__file__).resolve().parents[2] / "remote-agent" / "collect-security-status.ps1"
_ENFORCE_LOCK_SCRIPT = Path(__file__).resolve().parents[2] / "remote-agent" / "enforce-compliance-lock.ps1"
_UNLOCK_SCRIPT = Path(__file__).resolve().parents[2] / "remote-agent" / "unlock-compliance-lock.ps1"
_BOOTSTRAP_EXE = Path(__file__).resolve().parents[2] / "remote-agent" / "SecurityAgentSetup.exe"
_REMOTE_AGENT_SCRIPT_LINUX = (
    Path(__file__).resolve().parents[2] / "remote-agent" / "collect-security-status-linux.sh"
)


@router.get(
    "/remote-agent-script",
    responses={
        404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["REMOTE_AGENT_SCRIPT_NOT_FOUND_RESPONSE"]}
    },
)
def get_remote_agent_script():
    if not _REMOTE_AGENT_SCRIPT.is_file():
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["REMOTE_AGENT_SCRIPT_NOT_FOUND"],
        )

    return FileResponse(
        path=_REMOTE_AGENT_SCRIPT,
        filename="collect-security-status.ps1",
        media_type="text/plain",
    )


@router.get(
    "/enforce-compliance-lock-script",
    responses={
        404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["ENFORCEMENT_SCRIPT_NOT_FOUND_RESPONSE"]}
    },
)
def get_enforce_lock_script():
    """
    Blocks MSI-based software installs on whichever machine this is run
    against, via Windows' own DisableMSI policy. Intended to be run
    manually (Action1 "Run Script" against ONE specific endpoint) after a
    human has reviewed /machine-compliance and decided to act on a flagged
    machine - not auto-triggered on every failed check.
    """
    if not _ENFORCE_LOCK_SCRIPT.is_file():
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["ENFORCEMENT_SCRIPT_NOT_FOUND"],
        )

    return FileResponse(
        path=_ENFORCE_LOCK_SCRIPT,
        filename="enforce-compliance-lock.ps1",
        media_type="text/plain",
    )


@router.get(
    "/unlock-compliance-lock-script",
    responses={404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["UNLOCK_SCRIPT_NOT_FOUND_RESPONSE"]}},
)
def get_unlock_lock_script():
    """Reverses enforce-compliance-lock-script - restores normal install capability."""
    if not _UNLOCK_SCRIPT.is_file():
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["UNLOCK_SCRIPT_NOT_FOUND"],
        )

    return FileResponse(
        path=_UNLOCK_SCRIPT,
        filename="unlock-compliance-lock.ps1",
        media_type="text/plain",
    )


@router.post(
    "/send-agent-email",
    response_model=SendEmailResponse,
    responses={
        400: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["EMAIL_TENANT_MISSING_RESPONSE"]},
        409: {"description": "Framework assignment or subscription is not active"},
        502: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["EMAIL_SEND_FAILED_RESPONSE"]},
    },
)
async def send_agent_email(
    payload: SendAgentEmailRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[Any, Depends(authenticate_system_or_user)],
):
    """Send an agent installation email."""

    tenant = await _authorize_agent_invitation(db, payload, current_user)
    email = payload.to_email.strip().lower()
    invitation = await _create_or_update_agent_invitation(db, payload, tenant, email)
    delivery = AgentInvitationDelivery(
        db=db,
        payload=payload,
        auth=current_user,
        tenant=tenant,
        email=email,
        invitation_id=invitation.invitation_id,
        token=invitation.token,
    )
    await _deliver_agent_invitation(delivery)
    return {
        "status": True,
        "message": msg.EVIDENCE_COLLECTOR_MESSAGES["SETUP_EMAIL_SENT_TO"].format(email=email),
    }


@dataclass(frozen=True)
class AgentInvitationCredentials:
    invitation_id: str | None
    token: str | None


@dataclass(frozen=True)
class AgentInvitationDelivery:
    db: AsyncSession
    payload: SendAgentEmailRequest
    auth: Any
    tenant: str
    email: str
    invitation_id: str | None
    token: str | None


async def _authorize_agent_invitation(db, payload, current_user) -> str:
    scope = tenant_scope(current_user, write=True)
    assigned_ids = await resolve_it_admin_assignment_ids(db, current_user)
    if (
        current_user
        and current_user.user.role in {ROLE_ORG_IT_ADMIN, ROLE_ORG_FRAMEWORK_SPECIALIST}
        and not payload.merge_id
    ):
        raise HTTPException(
            status_code=400, detail="Select an assigned LIVE framework before inviting an agent."
        )
    tenant = resolve_send_tenant(
        scope,
        payload.tenant_id,
        payload.merge_id,
        await live_merge_tenants(db, assigned_ids),
    )
    if not tenant:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["NO_TENANT_ASSOCIATED_WITH_USER"],
        )
    access = await get_tenant_evidence_collector_access(db, tenant, assigned_framework_ids=assigned_ids)
    if not access["hasActiveFramework"]:
        raise HTTPException(status_code=409, detail=access["message"])
    return tenant


async def _create_or_update_agent_invitation(
    db, payload, tenant: str, email: str
) -> AgentInvitationCredentials:
    invitation_result = await db.execute(
        select(EndpointInvitation)
        .where(
            EndpointInvitation.tenantId == tenant,
            func.lower(EndpointInvitation.email) == email,
        )
        .limit(1)
    )
    existing_invitation = invitation_result.scalar_one_or_none()
    invitation_id: str | None
    token: str | None
    if existing_invitation:
        token = secrets.token_urlsafe(32)
        existing_invitation.token_hash = hashlib.sha256(token.encode()).hexdigest()
        existing_invitation.sent_at = datetime.now(UTC)
        existing_invitation.expires_at = datetime.now(UTC) + timedelta(hours=24)
        existing_invitation.send_status = "sent"
        existing_invitation.mergeId = payload.merge_id
        existing_invitation.send_error = None
        existing_invitation.downloaded_at = None
        existing_invitation.claimed_at = None
        invitation_id = existing_invitation.id
        await db.commit()
    else:
        invitation_id, token = await open_invitation(
            db,
            email,
            payload.reciever_name,
            tenant_id=tenant,
            merge_id=payload.merge_id,
        )
    return AgentInvitationCredentials(invitation_id=invitation_id, token=token)


async def _record_agent_invitation_progress(
    delivery: AgentInvitationDelivery, event_type: str, title: str, stage: str
) -> None:
    if not delivery.payload.merge_id:
        return
    await record_setup_progress(
        delivery.db,
        merge_id=delivery.payload.merge_id,
        event_type=event_type,
        title=title,
        stage=stage,
        auth=delivery.auth,
        dedupe_suffix=hashlib.sha256(delivery.email.encode()).hexdigest(),
    )


async def _fail_agent_invitation(delivery: AgentInvitationDelivery) -> None:
    await fail_invitation(delivery.db, delivery.invitation_id)
    await _record_agent_invitation_progress(
        delivery,
        "evidence_collector.invitation_failed",
        "Evidence Collector Agent Invitation Failed",
        "Agent invitation email could not be sent",
    )
    if delivery.payload.merge_id:
        await delivery.db.commit()


async def _deliver_agent_invitation(delivery: AgentInvitationDelivery) -> None:
    sender, company = await resolve_email_identity(delivery.db, None, delivery.tenant, None, None)

    try:
        sent = await send_one_agent_email(
            delivery.email,
            delivery.payload.reciever_name,
            sender,
            company,
            download_link(delivery.token),
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        await _fail_agent_invitation(delivery)
        raise HTTPException(
            status_code=502,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["FAILED_TO_SEND_EMAIL"],
        ) from exc

    if not sent:
        await _fail_agent_invitation(delivery)
        raise HTTPException(
            status_code=502,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["FAILED_TO_SEND_EMAIL"],
        )

    await _record_agent_invitation_progress(
        delivery,
        "evidence_collector.invitation_sent",
        "Evidence Collector Agent Invitation Sent",
        "Agent installation invitation email was sent",
    )


@dataclass(frozen=True)
class _BulkInviteContext:
    """Shared context for sending bulk agent invitations."""

    db: AsyncSession
    auth: Any
    tenant: str
    merge_id: str | None
    sender: str
    company: str


@dataclass
class BulkInvitationFields:
    sender_name: str | None = Form(default=None)
    company_name: str | None = Form(default=None)
    tenant_id: str | None = Form(default=None)
    merge_id: str | None = Form(default=None)


async def _record_bulk_invitation_progress(
    ctx: _BulkInviteContext,
    to_email: str,
    *,
    event_type: str,
    title: str,
    stage: str,
) -> None:
    if not ctx.merge_id:
        return
    await record_setup_progress(
        ctx.db,
        merge_id=ctx.merge_id,
        event_type=event_type,
        title=title,
        stage=stage,
        auth=ctx.auth,
        dedupe_suffix=hashlib.sha256(to_email.encode()).hexdigest(),
    )


async def _upsert_bulk_invitation(
    ctx: _BulkInviteContext,
    to_email: str,
    client_name: str,
) -> tuple[str | None, str | None]:
    existing_result = await ctx.db.execute(
        select(EndpointInvitation)
        .where(
            EndpointInvitation.tenantId == ctx.tenant,
            func.lower(EndpointInvitation.email) == to_email,
        )
        .limit(1)
    )
    existing_invitation = existing_result.scalar_one_or_none()
    if not existing_invitation:
        return await open_invitation(
            ctx.db,
            to_email,
            client_name,
            tenant_id=ctx.tenant,
            merge_id=ctx.merge_id,
        )

    token = secrets.token_urlsafe(32)
    existing_invitation.token_hash = hashlib.sha256(token.encode()).hexdigest()
    existing_invitation.sent_at = datetime.now(UTC)
    existing_invitation.expires_at = datetime.now(UTC) + timedelta(hours=24)
    existing_invitation.send_status = "sent"
    existing_invitation.mergeId = ctx.merge_id
    existing_invitation.send_error = None
    existing_invitation.downloaded_at = None
    existing_invitation.claimed_at = None
    await ctx.db.commit()
    return existing_invitation.id, token


async def _send_bulk_recipient_invitation(
    ctx: _BulkInviteContext,
    recipient: dict[str, Any],
) -> dict[str, Any]:
    to_email = recipient["reciever_email"].strip().lower()
    client_name = recipient["reciever_name"]

    try:
        invitation_id, token = await _upsert_bulk_invitation(ctx, to_email, client_name)
        sent = await send_one_agent_email(
            to_email,
            client_name,
            ctx.sender,
            ctx.company,
            download_link(token),
        )
        if not sent:
            await fail_invitation(ctx.db, invitation_id)
            await _record_bulk_invitation_progress(
                ctx,
                to_email,
                event_type="evidence_collector.invitation_failed",
                title="Evidence Collector Agent Invitation Failed",
                stage="An agent invitation email could not be sent",
            )
        else:
            await _record_bulk_invitation_progress(
                ctx,
                to_email,
                event_type="evidence_collector.invitation_sent",
                title="Evidence Collector Agent Invitation Sent",
                stage="Agent installation invitation email was sent",
            )

        return {
            "to_email": to_email,
            "sent": bool(sent),
            "message": msg.EVIDENCE_COLLECTOR_MESSAGES["EMAIL_SENT_SUCCESS" if sent else "EMAIL_SEND_FAILED"],
        }
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await ctx.db.rollback()
        await _record_bulk_invitation_progress(
            ctx,
            to_email,
            event_type="evidence_collector.invitation_failed",
            title="Evidence Collector Agent Invitation Failed",
            stage="Agent invitation processing failed",
        )
        return {
            "to_email": to_email,
            "sent": False,
            "message": msg.EVIDENCE_COLLECTOR_MESSAGES["EMAIL_PROCESSING_FAILED"],
        }


@router.post(
    "/send-agent-email/bulk-csv",
    response_model=BulkSendResponse,
    responses={
        400: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_UPLOAD_INVALID_RESPONSE"]},
        409: {"description": "Framework assignment or subscription is not active"},
        422: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["BULK_RECIPIENT_INVALID_RESPONSE"]},
    },
)
async def send_agent_email_bulk_csv(
    file: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
    fields: Annotated[BulkInvitationFields, Depends()],
):
    """Send agent invitations from CSV, XLSX or XLS recipient files."""

    try:
        content = await file.read()
        recipients = read_bulk_recipients(file.filename or "", content)
    finally:
        await file.close()

    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    if (
        _auth
        and _auth.user.role in {ROLE_ORG_IT_ADMIN, ROLE_ORG_FRAMEWORK_SPECIALIST}
        and not fields.merge_id
    ):
        raise HTTPException(
            status_code=400, detail="Select an assigned LIVE framework before inviting agents."
        )
    tenant = resolve_send_tenant(
        tenant_scope(_auth, write=True),
        fields.tenant_id,
        fields.merge_id,
        await live_merge_tenants(db, assigned_ids),
    )
    if not tenant:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["NO_TENANT_ASSOCIATED_WITH_USER"],
        )

    access = await get_tenant_evidence_collector_access(db, tenant, assigned_framework_ids=assigned_ids)
    if not access["hasActiveFramework"]:
        raise HTTPException(status_code=409, detail=access["message"])

    sender, company = await resolve_email_identity(
        db,
        _auth,
        tenant,
        fields.sender_name,
        fields.company_name,
    )
    invite_ctx = _BulkInviteContext(
        db=db,
        auth=_auth,
        tenant=tenant,
        merge_id=fields.merge_id,
        sender=sender,
        company=company,
    )
    results = [await _send_bulk_recipient_invitation(invite_ctx, recipient) for recipient in recipients]

    sent_count = sum(1 for result in results if result["sent"])

    return {
        "status": True,
        "total": len(results),
        "sent_count": sent_count,
        "failed_count": len(results) - sent_count,
        "results": results,
    }


@router.get("/frameworks-overview")
async def get_frameworks_overview(
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    """
    Introspects every LIVE framework's merge document so you know, BEFORE
    calling POST /register-machine, how many sections/controls/deployment
    points a framework has and which ones already have path+source
    configured - this used to be information someone else had to tell you
    by hand; now it's queryable directly.

    Also reports actual COMPLIANCE COVERAGE: not just "how many points have
    a path configured" but "how many have real, AI-evaluated evidence behind
    them" (matched against deployment_documents for this framework) - a
    control only counts as covered once at least one of its points has a
    document with a completed AI extraction, not merely a filled-in path.
    """
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    frameworks = frameworks_in_scope(await get_live_frameworks(db), tenant_scope(_auth), assigned_ids)
    overview = []

    for framework in frameworks:
        merge_id = framework.get("merge_document")
        if not merge_id:
            continue

        merge_data = await get_framework_merge(db, merge_id)
        if not merge_data:
            continue

        controls_data = merge_data.get("controls") or {}
        sections = controls_data.get("controls_data", [])
        configured_points = extract_deployment_points(controls_data)
        evidence = await get_framework_evidence_map(db, framework["framework_id"])

        section_summaries, total_controls, controls_covered = framework_coverage_summary(sections, evidence)

        coverage_pct = round((controls_covered / total_controls) * 100, 1) if total_controls else 0.0

        overview.append(
            {
                "framework_id": framework["framework_id"],
                "framework_name": framework["framework_name"],
                "package_version": framework.get("package_version"),
                "merge_id": merge_id,
                "total_sections": len(sections),
                "total_controls": total_controls,
                "controls_covered": controls_covered,
                "coverage_percentage": coverage_pct,
                "framework_compliant": 0 < total_controls == controls_covered,
                "total_deployment_points": count_deployment_points(controls_data),
                "configured_deployment_points": len(configured_points),
                "deployment_points_by_source": group_paths_by_source(controls_data),
                "sections": section_summaries,
            }
        )

    return {"status": True, "total_frameworks": len(overview), "frameworks": overview}


@router.get("/machine-compliance/{hostname}")
async def get_machine_compliance(
    hostname: str,
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    """
    For ONE target machine: which controls (across every LIVE framework) is
    it actually registered against (source="remote_agent", path=hostname),
    and for each, has its pushed data been uploaded / AI-evaluated yet.
    This is the per-machine view of /frameworks-overview's framework-wide
    rollup - "is THIS machine compliant", not "is the whole framework".
    """
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    frameworks = frameworks_in_scope(await get_live_frameworks(db), tenant_scope(_auth), assigned_ids)
    results = []

    for framework in frameworks:
        merge_id = framework.get("merge_document")
        if not merge_id:
            continue

        merge_data = await get_framework_merge(db, merge_id)
        if not merge_data:
            continue

        controls_data = merge_data.get("controls") or {}
        evidence = await get_framework_evidence_map(db, framework["framework_id"])

        matched = matching_machine_controls(controls_data, hostname, evidence)
        summary = machine_framework_summary(framework, matched)
        if summary:
            results.append(summary)

    return {
        "status": True,
        "hostname": hostname,
        "registered_in_frameworks": len(results),
        "frameworks": results,
    }


@router.post(
    "/complete-registration",
    responses={
        404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["PENDING_REGISTRATION_NOT_FOUND_RESPONSE"]}
    },
)
async def complete_registration(
    payload: CompleteRegistrationRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    """
    Finishes a registration that was set up at email-send time (POST
    /send-agent-email with merge_id/section_id/control_id) once the
    machine's actual hostname is known - looks up the pending assignment
    by recipient email (`to`) and claims an empty deployment-point slot for
    `hostname`, exactly like POST /register-machine. Clears the pending
    entry on success so it isn't reused for a different machine by mistake.
    """
    scope = tenant_scope(_auth, write=True)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    pending = get_pending(payload.to_email)

    # A pending assignment made for another organisation is invisible to an org user: 404, not 403,
    # so it doesn't even confirm that the address was invited by someone else.
    if (
        pending
        and scope is not None
        and (await live_merge_tenants(db, assigned_ids)).get(pending["merge_id"]) != scope
    ):
        pending = None

    if not pending:
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["PENDING_REGISTRATION_NOT_FOUND"].format(
                email=payload.to_email
            ),
        )

    point = await register_remote_agent_deployment_point(
        db=db,
        merge_id=pending["merge_id"],
        section_id=pending["section_id"],
        control_id=pending["control_id"],
        hostname=payload.hostname,
    )

    if not point:
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["DEPLOYMENT_POINT_SLOT_NOT_FOUND"].format(
                section_id=pending["section_id"],
                control_id=pending["control_id"],
                merge_id=pending["merge_id"],
            ),
        )

    await record_setup_progress(
        db,
        merge_id=pending["merge_id"],
        event_type="evidence_collector.agent_registered",
        title=f"Evidence Collector Agent Registered — {payload.hostname}",
        stage="Agent registered to a framework deployment point",
        auth=_auth,
        dedupe_suffix=payload.hostname.strip().lower(),
    )

    delete_pending(payload.to_email)

    # Remember whose machine this is (best effort - only possible once it has pushed at least once)
    try:
        await record_registration(db, payload.hostname, email=payload.to_email)
        await mark_invitation_registered(db, payload.to_email, payload.hostname, tenant=scope)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not record registration for '%s'", payload.hostname)

    return {
        "status": True,
        "message": msg.EVIDENCE_COLLECTOR_MESSAGES["PENDING_MACHINE_REGISTERED"],
        "deployment_point": point,
    }


@router.post(
    "/register-machine",
    responses={
        403: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["MERGE_OUT_OF_TENANT_SCOPE_RESPONSE"]},
        404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["SECTION_OR_CONTROL_NOT_FOUND_RESPONSE"]},
        409: {"description": "Framework assignment or subscription is not active"},
    },
)
async def register_machine(
    payload: RegisterMachineRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    """
    Per-machine setup step: register this machine's hostname as a
    deployment point (source="remote_agent") under the section/control
    you're told about ahead of time. Run once per machine, before (or
    right after) it starts pushing status - after this, its pushes to
    POST /remote-status will match and flow through to AI extraction.
    Safe to call again for the same machine (idempotent, no duplicates).
    """
    scope = tenant_scope(_auth, write=True)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    is_active, lock_msg = await check_merge_id_assignment_active(db, payload.merge_id)
    if not is_active and lock_msg:
        raise HTTPException(status_code=409, detail=lock_msg)
    if scope is not None and (await live_merge_tenants(db, assigned_ids)).get(payload.merge_id) != scope:
        raise HTTPException(
            status_code=403,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["MERGE_ID_NOT_LIVE_FRAMEWORK"],
        )

    point = await register_remote_agent_deployment_point(
        db=db,
        merge_id=payload.merge_id,
        section_id=payload.section_id,
        control_id=payload.control_id,
        hostname=payload.hostname,
    )

    if not point:
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["DEPLOYMENT_POINT_NOT_FOUND"].format(
                section_id=payload.section_id,
                control_id=payload.control_id,
                merge_id=payload.merge_id,
            ),
        )

    await record_setup_progress(
        db,
        merge_id=payload.merge_id,
        event_type="evidence_collector.agent_registered",
        title=f"Evidence Collector Agent Registered — {payload.hostname}",
        stage="Agent registered to a framework deployment point",
        auth=_auth,
        dedupe_suffix=payload.hostname.strip().lower(),
    )

    return {
        "status": True,
        "message": msg.EVIDENCE_COLLECTOR_MESSAGES["MACHINE_REGISTERED"],
        "deployment_point": point,
    }


@router.get("/access-status")
async def get_access_status(
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    scope = tenant_scope(_auth, write=False)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    access = await get_tenant_evidence_collector_access(db, scope, assigned_framework_ids=assigned_ids)
    return {"status": True, "data": access}


async def _resolve_authorized_start_framework(
    db: AsyncSession,
    scope: str | None,
    assigned_ids: set[str] | None,
    framework_id: str | None,
) -> dict[str, Any]:
    access = await get_tenant_evidence_collector_access(db, scope, assigned_framework_ids=assigned_ids)
    if not framework_id:
        raise HTTPException(
            status_code=400,
            detail="Select an assigned LIVE framework before starting Evidence Collector.",
        )
    selected = next(
        (fw for fw in access.get("frameworks", []) if str(fw.get("frameworkId")) == str(framework_id)),
        None,
    )
    if selected is None:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to monitor the selected framework.",
        )
    if not selected.get("isActive"):
        raise HTTPException(
            status_code=409,
            detail=access.get("message") or "Selected framework assignment or subscription is not active.",
        )
    return selected


@router.post(
    "/start",
    responses={
        400: {"description": "Selected framework ID is required"},
        403: {"description": "Not authorized for the selected framework"},
        409: {"description": "Framework assignment or subscription is not active"},
    },
)
async def start_scheduler(
    payload: StartSchedulerRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    scope = tenant_scope(_auth, write=True)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    selected = await _resolve_authorized_start_framework(db, scope, assigned_ids, payload.framework_id)
    was_running = bool(scheduler_status().get("running"))
    scheduler_payload = payload.model_dump()
    scheduler_payload.update(
        {
            "framework_id": selected["frameworkId"],
            "framework_name": selected["frameworkName"],
            "framework_version": selected.get("frameworkVersion"),
            "package_version": selected.get("packageVersion"),
        }
    )
    result = start_dynamic_scheduler(scheduler_payload)
    if result.get("status") and not was_running:
        start_marker = datetime.now(UTC).isoformat()
        for framework in frameworks_in_scope(await get_live_frameworks(db), scope, assigned_ids):
            if str(framework.get("framework_id")) != str(selected["frameworkId"]):
                continue
            if merge_id := framework.get("merge_document"):
                await record_setup_progress(
                    db,
                    merge_id=str(merge_id),
                    event_type="evidence_collector.monitoring_started",
                    title=f"Evidence Collector Monitoring Started — {framework['framework_name']}",
                    stage="Scheduled Evidence Collector monitoring started",
                    auth=_auth,
                    dedupe_suffix=start_marker,
                )
    return result


@router.get("/stop")
def stop_scheduler_api():

    return stop_scheduler()


@router.websocket("/status")
async def scheduler_status_ws(
    websocket: WebSocket,
    token: str | None = Query(None),
    tenant_id: str | None = Query(None, alias="tenantId"),
):
    ctx = await authenticate_ws(websocket, token, tenant_id)
    if not ctx:
        return

    await websocket.accept()
    # Send current state immediately on connect
    await websocket.send_json(scheduler_status())

    q = scheduler_broadcaster.get_queue()
    try:
        while True:
            status = await q.get()
            await websocket.send_json(status)
    except WebSocketDisconnect:
        pass
    finally:
        scheduler_broadcaster.remove_queue(q)


@router.post(
    "/save-config",
    responses={409: {"description": "Framework assignment or subscription is not active"}},
)
async def create_full_config(
    request: FullConfigRequest,
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
):
    scope = tenant_scope(_auth, write=True)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    access = await get_tenant_evidence_collector_access(db, scope, assigned_framework_ids=assigned_ids)
    if not access["hasActiveFramework"]:
        raise HTTPException(status_code=409, detail=access["message"])
    result = await save_full_config(db, request)

    return {
        "status": True,
        "message": msg.EVIDENCE_COLLECTOR_MESSAGES["CONFIGURATION_SAVED"],
        "source_config_id": result["source_config_id"],
    }


@router.get(
    "/bootstrap-download",
    responses={404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["INSTALLER_NOT_FOUND_RESPONSE"]}},
)
async def get_bootstrap_exe(
    db: Annotated[AsyncSession, Depends(get_session)],
    t: str | None = None,
):
    """
    Serves the compiled installer .exe - what the client email's download link points to.
    No login (a client clicks it from their inbox). With ?t=<enrollment token> the file is served
    as SecurityAgentSetup-<token>.exe, which is how the installer learns which invitation - and so
    which organisation - it belongs to. An unknown/expired token just gets the plain file name
    (the token is never echoed back unless it is a live one).
    """
    if not _BOOTSTRAP_EXE.is_file():
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["INSTALLER_NOT_FOUND"],
        )

    filename = "SecurityAgentSetup.exe"
    if t and valid_token_format(t):
        try:
            if await note_download(db, t):
                filename = f"SecurityAgentSetup-{t}.exe"
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
            await db.rollback()
            logger.exception("Could not look up the enrollment token for a download")

    return FileResponse(path=_BOOTSTRAP_EXE, filename=filename, media_type="application/octet-stream")


@router.get(
    "/remote-agent-script-linux",
    responses={
        404: {"description": msg.EVIDENCE_COLLECTOR_MESSAGES["LINUX_AGENT_SCRIPT_NOT_FOUND_RESPONSE"]}
    },
)
def get_remote_agent_script_linux():
    if not _REMOTE_AGENT_SCRIPT_LINUX.is_file():
        raise HTTPException(
            status_code=404,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["LINUX_AGENT_SCRIPT_NOT_FOUND"],
        )
    return FileResponse(
        path=_REMOTE_AGENT_SCRIPT_LINUX,
        filename="collect-security-status.sh",
        media_type="text/plain",
    )


router.include_router(report_files_router)
