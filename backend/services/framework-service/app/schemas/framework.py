"""Request body schemas for framework-service routes."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator
from vora_shared.validators import validate_text_input


class RejectFrameworkBody(BaseModel):
    rejectionReason: str | None = Field(default=None, max_length=500)

    @field_validator("rejectionReason")
    @classmethod
    def _rejection_reason(cls, value: str | None) -> str | None:
        return validate_text_input(value, "Rejection reason")


def _validate_subscription_dates(
    subscription_starts_at: datetime | None,
    subscription_ends_at: datetime | None,
) -> None:
    if subscription_ends_at is None:
        raise ValueError("Subscription end date is required")
    if subscription_ends_at.tzinfo is None:
        raise ValueError("Subscription dates must include a timezone")
    if subscription_starts_at is not None and subscription_starts_at.tzinfo is None:
        raise ValueError("Subscription dates must include a timezone")
    if subscription_ends_at.astimezone(UTC) <= datetime.now(UTC):
        raise ValueError("Subscription end must be after current date and time")


class AssignFrameworkToOrganizationBody(BaseModel):
    organizationId: str
    tenantId: str
    frameworkIds: list[str]
    subscriptionStartsAt: datetime | None = None
    subscriptionEndsAt: datetime | None = None

    @model_validator(mode="after")
    def validate_subscription_period(self):
        _validate_subscription_dates(self.subscriptionStartsAt, self.subscriptionEndsAt)
        return self


class RenewSubscriptionBody(BaseModel):
    subscriptionStartsAt: datetime | None = None
    subscriptionEndsAt: datetime | None = None
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_subscription_period(self):
        _validate_subscription_dates(self.subscriptionStartsAt, self.subscriptionEndsAt)
        return self


class _OptionalAssignmentReasonBody(BaseModel):
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            return None
        return validate_text_input(trimmed, "Assignment reason")


class AssignAuditorBody(_OptionalAssignmentReasonBody):
    auditorId: str | None


class AssignExpertBody(_OptionalAssignmentReasonBody):
    expertId: str | None


class AssignItAdminBody(_OptionalAssignmentReasonBody):
    itAdminId: str | None


class AssignOrgFrameworkSpecialistBody(_OptionalAssignmentReasonBody):
    orgFrameworkSpecialistId: str | None


class DeploymentPointIn(BaseModel):
    id: str | None = None
    name: str
    status: str | None = None
    path: str | None = None
    weightage: float | None = None
    remark: str | None = None

    @field_validator("name", "path", "remark")
    @classmethod
    def _text_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        labels = {"name": "Deployment point", "path": "Path", "remark": "Remark"}
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Field name is unavailable")
        return validate_text_input(value, labels[field_name])


class AddControlBody(BaseModel):
    sectionId: str | None = None
    newSection: str | None = None
    name: str
    description: str = ""
    deployment_points: list[DeploymentPointIn] = Field(default_factory=list)

    @field_validator("newSection", "name", "description")
    @classmethod
    def _text_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        labels = {
            "newSection": "Section name",
            "name": "Control name",
            "description": "Control description",
        }
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Field name is unavailable")
        return validate_text_input(value, labels[field_name])


class UpdateControlBody(BaseModel):
    name: str | None = None
    description: str | None = None
    deployment_points: list[DeploymentPointIn] | None = None

    @field_validator("name", "description")
    @classmethod
    def _text_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        labels = {"name": "Control name", "description": "Control description"}
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Field name is unavailable")
        return validate_text_input(value, labels[field_name])


class UpdateControlWeightageBody(BaseModel):
    weightage: float


class UpdateSectionBody(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        validate_text_input(value, "Section name")
        return value
