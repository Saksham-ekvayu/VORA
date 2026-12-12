import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.messages import format_message
from vora_shared.models import FrameworkAccess, FrameworkCategory, User
from vora_shared.models.framework_access import ApprovalInfo, RejectionInfo, RevocationInfo
from vora_shared.roles import ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN
from vora_shared.workflow import (
    cancel_workflow_tasks,
    complete_workflow_tasks,
    record_workflow_event,
    upsert_workflow_task,
)

logger = logging.getLogger(__name__)


async def request_category_access(session, expert_id: str, category):
    existing = (
        await session.execute(
            select(FrameworkAccess).where(
                FrameworkAccess.expertId == expert_id,
                FrameworkAccess.frameworkCategoryId == category.id,
            )
        )
    ).scalar_one_or_none()

    if existing and existing.status == "approved":
        return None, msg.FRAMEWORK_CATEGORY_MESSAGES["ALREADY_HAS_ACCESS"], None
    if existing and existing.status == "pending":
        return None, msg.FRAMEWORK_CATEGORY_MESSAGES["ACCESS_ALREADY_PROCESSED"], None

    if existing:
        existing.status = "pending"
        existing.requestedBy = ROLE_GLOBAL_EXPERT
        existing.rejection = {}
        existing.revocation = {}
        await session.flush()
        await session.refresh(existing)
        return existing, None, "resubmitted"

    access_request = FrameworkAccess(
        expertId=expert_id,
        frameworkCategoryId=str(category.id),
        frameworkCode=category.code,
        status="pending",
        requestedBy=ROLE_GLOBAL_EXPERT,
        approval={},
        rejection={},
        revocation={},
    )
    session.add(access_request)
    await session.flush()
    await session.refresh(access_request)
    return access_request, None, "created"


async def request_category_access_by_id(session, expert_id: str, category_id: str):
    category = await session.get(FrameworkCategory, category_id)
    if not category:
        return None, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404, None
    if not category.isActive:
        return None, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_INACTIVE"], 400, None

    access_request, failure, outcome = await request_category_access(session, expert_id, category)
    if failure:
        return None, failure, 400, None
    return access_request, None, None, outcome


async def _create_or_update_access_record(session, expert_id: str, category, auth_user_id: str, now):
    existing = (
        await session.execute(
            select(FrameworkAccess).where(
                FrameworkAccess.expertId == expert_id,
                FrameworkAccess.frameworkCategoryId == category.id,
            )
        )
    ).scalar_one_or_none()

    if existing and existing.status == "approved":
        return {
            "frameworkCategoryId": str(category.id),
            "frameworkCode": category.code,
            "status": "already_approved",
            "message": msg.FRAMEWORK_CATEGORY_MESSAGES["ALREADY_HAS_ACCESS"],
        }

    if existing:
        existing.status = "approved"
        existing.requestedBy = ROLE_SUPERADMIN
        existing.approval = ApprovalInfo(approvedBy=auth_user_id, approvedAt=now).model_dump(mode="json")
        flag_modified(existing, "approval")
        access_record = existing
        is_update = True
    else:
        access_record = FrameworkAccess(
            expertId=expert_id,
            frameworkCategoryId=category.id,
            frameworkCode=category.code,
            status="approved",
            requestedBy=ROLE_SUPERADMIN,
            approval=ApprovalInfo(approvedBy=auth_user_id, approvedAt=now).model_dump(mode="json"),
        )
        session.add(access_record)
        await session.flush()
        is_update = False

    return {
        "id": str(access_record.id),
        "frameworkCategoryId": str(access_record.frameworkCategoryId),
        "frameworkCode": access_record.frameworkCode,
        "frameworkCategoryName": category.frameworkCategoryName,
        "status": "assigned",
        "isUpdate": is_update,
    }


async def process_access_assignments(session, expert_id: str, categories, auth_user_id: str, now):
    results: list[dict] = []
    errors: list[dict] = []

    for category in categories:
        try:
            result = await _create_or_update_access_record(session, expert_id, category, auth_user_id, now)
            results.append(result)
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            errors.append(
                {
                    "frameworkCategoryId": str(category.id),
                    "frameworkCode": category.code,
                    "error": str(exc),
                }
            )

    return results, errors


async def assign_access_to_categories(
    session,
    expert_id_raw: Any,
    category_ids_raw: list[Any],
    auth_user_id: str,
    now,
):
    expert_id, category_ids = validate_assign_inputs(expert_id_raw, category_ids_raw)
    if expert_id is None:
        return None, None, category_ids, 400

    _, categories, validation_error = await validate_expert_and_categories(session, expert_id, category_ids)
    if validation_error:
        status_code = 404 if "not found" in validation_error.lower() else 400
        return None, None, validation_error, status_code

    results, errors = await process_access_assignments(session, expert_id, categories, auth_user_id, now)
    response_data, success_message = build_assign_response(results, errors, expert_id, category_ids)
    return response_data, success_message, None, None


async def update_pending_access(session, access_id: str, action: str, actor_id: str, now):
    record = await session.get(FrameworkAccess, access_id)
    if not record:
        return None, "not_found"
    if record.status != "pending":
        return record, "already_processed"

    if action == "approve":
        record.status = "approved"
        record.approval = ApprovalInfo(approvedBy=actor_id, approvedAt=now).model_dump(mode="json")
        flag_modified(record, "approval")
    else:
        record.status = "rejected"
        record.rejection = RejectionInfo(rejectedBy=actor_id, rejectedAt=now).model_dump(mode="json")
        flag_modified(record, "rejection")
    return record, None


async def revoke_access_record(session, expert_id: str, category_id: str, actor_id: str, now):
    expert = (await session.execute(select(User).where(User.id == expert_id))).scalar_one_or_none()
    if not expert:
        return None, (msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_FOUND"], 404, "expert_not_found")

    category = await session.get(FrameworkCategory, category_id)
    if not category:
        return None, (
            msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"],
            404,
            "category_not_found",
        )

    record = (
        await session.execute(
            select(FrameworkAccess).where(
                FrameworkAccess.expertId == expert_id,
                FrameworkAccess.frameworkCategoryId == category_id,
            )
        )
    ).scalar_one_or_none()
    if not record:
        return None, (msg.FRAMEWORK_CATEGORY_MESSAGES["ACCESS_RECORD_NOT_FOUND"], 404, "record_not_found")
    if record.status != "approved":
        return record, (
            msg.FRAMEWORK_CATEGORY_MESSAGES["ONLY_APPROVED_CAN_REVOKE"],
            400,
            "not_approved",
        )

    record.status = "revoked"
    record.revocation = RevocationInfo(revokedBy=actor_id, revokedAt=now).model_dump(mode="json")
    flag_modified(record, "revocation")
    return record, None


def validate_assign_inputs(
    expert_id_raw: Any, framework_category_ids_raw: list[Any]
) -> tuple[str | None, Any]:
    if not is_valid_id(str(expert_id_raw)):
        return None, format_message(
            msg.FRAMEWORK_CATEGORY_MESSAGES["INVALID_OBJECT_ID"], field="expertId", value=expert_id_raw
        )

    category_ids = []
    for raw_id in framework_category_ids_raw:
        category_id = str(raw_id)
        if not is_valid_id(category_id):
            return None, format_message(
                msg.FRAMEWORK_CATEGORY_MESSAGES["INVALID_OBJECT_ID"],
                field="frameworkCategoryIds",
                value=raw_id,
            )
        category_ids.append(category_id)
    return str(expert_id_raw), category_ids


def _expert_validation_error(expert):
    if not expert:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_FOUND"]
    if not expert.isActive:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_ACTIVE"]
    return None


async def _load_requested_categories(session, category_ids: list[str]):
    return (
        (await session.execute(select(FrameworkCategory).where(FrameworkCategory.id.in_(category_ids))))
        .scalars()
        .all()
    )


def _missing_categories_error(categories, requested_ids: list[str]) -> str | None:
    if len(categories) == len(requested_ids):
        return None
    found_ids = {str(category.id) for category in categories}
    missing_ids = [category_id for category_id in requested_ids if category_id not in found_ids]
    return (
        f"{msg.FRAMEWORK_CATEGORY_MESSAGES['FRAMEWORK_CATEGORIES_NOT_FOUND_PREFIX']}: "
        f"{', '.join(missing_ids)}"
    )


async def validate_expert_and_categories(session, expert_id: str, category_ids: list[str]):
    expert = await session.get(User, expert_id)
    expert_error = _expert_validation_error(expert)
    if expert_error:
        return None, None, expert_error

    categories = await _load_requested_categories(session, category_ids)
    missing_error = _missing_categories_error(categories, category_ids)
    if missing_error:
        return None, None, missing_error
    if any(not category.isActive for category in categories):
        return None, None, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_INACTIVE"]
    return expert, categories, None


def build_assign_response(results: list[dict], errors: list[dict], expert_id: str, category_ids: list[str]):
    success_count = sum(result["status"] == "assigned" for result in results)
    already_approved_count = sum(result["status"] == "already_approved" for result in results)

    if success_count > 0 and already_approved_count == 0 and not errors:
        success_message = (
            msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_ASSIGNED"]
            if success_count == 1
            else f"{success_count} framework access permissions assigned successfully"
        )
    else:
        parts = []
        if success_count > 0:
            parts.append(f"{success_count} assigned successfully")
        if already_approved_count > 0:
            parts.append(f"{already_approved_count} already had access")
        if errors:
            parts.append(f"{len(errors)} failed")
        success_message = f"Framework access update completed: {', '.join(parts)}"

    return {
        "expertId": expert_id,
        "totalRequested": len(category_ids),
        "successfulAssignments": success_count,
        "alreadyApproved": already_approved_count,
        "errors": len(errors),
        "results": results,
        "errorDetails": errors,
    }, success_message


async def record_access_request_workflow(
    access_request_id: str,
    category_name: str | None,
    user: Any,
) -> list[Any]:
    """Create workflow task/event for a category access request and return active superadmin IDs."""
    try:
        async with session_scope() as session:
            if category_name:
                await upsert_workflow_task(
                    session,
                    task_type="category_access_request",
                    item_type="request",
                    title=f"Approve Global Expert Category Access — {category_name}",
                    description=(
                        f"{user.name} requested access to author and review frameworks under {category_name}."
                    ),
                    assigned_role=ROLE_SUPERADMIN,
                    requester_user_id=str(user.id),
                    requester_name=user.name,
                    requester_role=ROLE_GLOBAL_EXPERT,
                    scope="official",
                    priority="high",
                    entity_type="framework_access",
                    entity_id=access_request_id,
                    framework_name=category_name,
                    framework_version="Category Scope",
                    organization_name="Global",
                    action_label="Review Access Request",
                    action_path="/framework-category-access",
                    dedupe_key=f"cat-access:{access_request_id}",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_access",
                    entity_id=access_request_id,
                    event_type="framework_category.access.requested",
                    stage="Platform Setup",
                    title=f"Category Access Requested — {category_name}",
                    actor_user_id=str(user.id),
                    actor_name=user.name,
                    actor_role=ROLE_GLOBAL_EXPERT,
                    dedupe_key=f"evt:cat-access-req:{access_request_id}",
                    metadata={"frameworkName": category_name},
                )
            return list(
                (
                    await session.execute(
                        select(User.id).where(
                            User.role == ROLE_SUPERADMIN,
                            User.isActive.is_(True),
                        )
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError:
        logger.exception("[REQUEST-ACCESS] Could not resolve notification recipients")
        return []


async def record_access_assigned_workflow(
    assigned_categories: list[dict],
    expert_id_raw: str,
    actor_user: Any,
) -> None:
    """Record workflow tasks and events for newly assigned category access."""
    if not assigned_categories:
        return
    async with session_scope() as session:
        for category in assigned_categories:
            cat_id = str(category["frameworkCategoryId"])
            cat_name = category["frameworkCategoryName"]
            await upsert_workflow_task(
                session,
                task_type="official_framework_upload",
                title=f"Upload Official Framework — {cat_name}",
                description=(
                    f"Category access granted for {cat_name}. Upload an official framework and metadata under this category."
                ),
                assigned_role=ROLE_GLOBAL_EXPERT,
                assigned_user_id=str(expert_id_raw),
                requester_user_id=str(actor_user.id),
                requester_name=actor_user.name,
                requester_role=ROLE_SUPERADMIN,
                scope="official",
                priority="medium",
                entity_type="framework_category",
                entity_id=cat_id,
                framework_name=cat_name,
                framework_version="Category Scope",
                organization_name="Global",
                action_label="Upload Framework",
                action_path="/frameworks",
                dedupe_key=f"official:upload:{expert_id_raw}:{cat_id}",
            )
            await record_workflow_event(
                session,
                entity_type="framework_category",
                entity_id=cat_id,
                event_type="framework_category.access.granted",
                stage="Platform Setup",
                title=f"Category Access Granted — {cat_name}",
                actor_user_id=str(actor_user.id),
                actor_name=actor_user.name,
                actor_role=ROLE_SUPERADMIN,
                dedupe_key=f"evt:cat-access-grant:{expert_id_raw}:{cat_id}",
                metadata={"frameworkName": cat_name},
            )


async def record_access_decision_workflow(
    session,
    record: FrameworkAccess,
    category: FrameworkCategory | None,
    decision: str,
    actor_user: Any,
) -> None:
    """Complete request workflow task and record approval or rejection event."""
    cat_label = category.frameworkCategoryName if category else record.frameworkCode
    await complete_workflow_tasks(
        session,
        dedupe_key=f"cat-access:{record.id}",
        completed_by_user_id=str(actor_user.id),
    )
    if decision == "approve":
        await upsert_workflow_task(
            session,
            task_type="official_framework_upload",
            title=f"Upload Official Framework — {cat_label}",
            description=(
                f"Category access approved for {cat_label}. Upload an official framework and metadata under this category."
            ),
            assigned_role=ROLE_GLOBAL_EXPERT,
            assigned_user_id=str(record.expertId),
            requester_user_id=str(actor_user.id),
            requester_name=actor_user.name,
            requester_role=ROLE_SUPERADMIN,
            scope="official",
            priority="medium",
            entity_type="framework_category",
            entity_id=str(record.frameworkCategoryId),
            framework_name=cat_label,
            framework_version="Category Scope",
            organization_name="Global",
            action_label="Upload Framework",
            action_path="/frameworks",
            dedupe_key=f"official:upload:{record.expertId}:{record.frameworkCategoryId}",
        )
    past_tense = "approved" if decision == "approve" else "rejected"
    await record_workflow_event(
        session,
        entity_type="framework_access",
        entity_id=str(record.id),
        event_type=f"framework_category.access.{past_tense}",
        stage="Platform Setup",
        title=f"Category Access {past_tense.capitalize()} — {cat_label}",
        actor_user_id=str(actor_user.id),
        actor_name=actor_user.name,
        actor_role=ROLE_SUPERADMIN,
        dedupe_key=f"evt:cat-access-{decision}:{record.id}",
        metadata={"frameworkName": cat_label},
    )


async def record_access_revoked_workflow(
    session,
    record: FrameworkAccess,
    framework_category_id: str,
    category: FrameworkCategory | None,
    actor_user: Any,
) -> None:
    """Cancel pending tasks and record category access revocation event."""
    cat_label = category.frameworkCategoryName if category else record.frameworkCode
    await cancel_workflow_tasks(
        session,
        entity_type="framework_access",
        entity_id=str(record.id),
        reason="Category access revoked",
    )
    await cancel_workflow_tasks(
        session,
        entity_type="framework_category",
        entity_id=str(framework_category_id),
        task_type="official_framework_upload",
        reason="Category access revoked",
    )
    await record_workflow_event(
        session,
        entity_type="framework_access",
        entity_id=str(record.id),
        event_type="framework_category.access.revoked",
        stage="Platform Setup",
        title=f"Category Access Revoked — {cat_label}",
        actor_user_id=str(actor_user.id),
        actor_name=actor_user.name,
        actor_role=ROLE_SUPERADMIN,
        dedupe_key=f"evt:cat-access-revoke:{record.id}",
        metadata={"frameworkName": cat_label},
    )
