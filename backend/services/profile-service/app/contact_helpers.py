from sqlalchemy import func, or_, select
from vora_shared import messages as msg
from vora_shared.models.organization import Organization
from vora_shared.models.user import User
from vora_shared.responses import error
from vora_shared.validators import sanitize_phone


async def contact_conflict(
    session,
    email: str | None = None,
    phone_numbers: tuple[str | None, ...] = (),
    exclude_user_id: str | None = None,
    exclude_organization_id: str | None = None,
):
    email_error = await _email_conflict(session, email, exclude_user_id, exclude_organization_id)
    if email_error:
        return email_error
    return await _phone_conflict(session, phone_numbers, exclude_user_id, exclude_organization_id)


async def _email_conflict(
    session, email: str | None, exclude_user_id: str | None, exclude_org_id: str | None
):
    if not email:
        return None
    normalized_email = email.strip().lower()
    if await _email_exists(session, User, normalized_email, exclude_user_id):
        return error(msg.USER_MESSAGES["EMAIL_ALREADY_EXISTS"], 400, field="email")
    if await _email_exists(session, Organization, normalized_email, exclude_org_id):
        return error(msg.USER_MESSAGES["EMAIL_ALREADY_EXISTS"], 400, field="email")
    return None


async def _email_exists(session, model, email: str, exclude_id: str | None) -> bool:
    statement = select(model.id).where(func.lower(model.email) == email).limit(1)
    if exclude_id:
        statement = statement.where(model.id != exclude_id)
    return (await session.execute(statement)).scalar_one_or_none() is not None


async def _phone_conflict(
    session,
    phone_numbers: tuple[str | None, ...],
    exclude_user_id: str | None,
    exclude_org_id: str | None,
):
    for phone in _unique_phone_numbers(phone_numbers):
        if await _phone_exists(session, User, phone, exclude_user_id):
            return error(msg.USER_MESSAGES["PHONE_ALREADY_EXISTS"], 400, field="phone")
        if await _phone_exists(session, Organization, phone, exclude_org_id):
            return error(msg.USER_MESSAGES["PHONE_ALREADY_EXISTS"], 400, field="phone")
    return None


def _unique_phone_numbers(phone_numbers: tuple[str | None, ...]) -> tuple[str, ...]:
    normalized = {sanitize_phone(phone) for phone in phone_numbers if phone}
    return tuple(normalized)


async def _phone_exists(session, model, phone: str, exclude_id: str | None) -> bool:
    statement = (
        select(model.id)
        .where(
            or_(
                _normalized_phone_condition(model.phone, phone),
                _normalized_phone_condition(model.secondaryPhone, phone),
            )
        )
        .limit(1)
    )
    if exclude_id:
        statement = statement.where(model.id != exclude_id)
    return (await session.execute(statement)).scalar_one_or_none() is not None


def _normalized_phone_condition(column, phone: str):
    normalized_column = column
    for separator in (" ", "-", "(", ")", "+"):
        normalized_column = func.replace(normalized_column, separator, "")
    return normalized_column == phone
