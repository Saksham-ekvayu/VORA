from pydantic import BaseModel, field_validator, model_validator
from vora_shared.validators import (
    validate_distinct_phone_numbers,
    validate_email,
    validate_organization_name,
    validate_organization_phone,
)

from app.schemas.common import AddressIn


class CreateOrganizationRequest(BaseModel):
    name: str
    email: str
    phone: str | None = None
    secondaryPhone: str | None = None
    avatar: str | None = None
    address: AddressIn | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return validate_organization_name(v, required=True)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return validate_email(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_organization_phone(v, required=False)

    @field_validator("secondaryPhone")
    @classmethod
    def _secondary_phone(cls, v: str | None) -> str | None:
        return validate_organization_phone(v, required=False)

    @model_validator(mode="after")
    def _phone_numbers_must_differ(self) -> "CreateOrganizationRequest":
        validate_distinct_phone_numbers(self.phone, self.secondaryPhone)
        return self


class UpdateOrganizationRequest(BaseModel):
    """Matches Node's `updateOrganizationValidation` (only name/phone validated;
    email/isActive/avatar/address pass through unvalidated, same as Node)."""

    name: str | None = None
    isActive: bool | None = None
    avatar: str | None = None
    email: str | None = None
    phone: str | None = None
    secondaryPhone: str | None = None
    address: AddressIn | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        return validate_email(v) if v is not None else None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return validate_organization_name(v, required=False)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_organization_phone(v, required=False)

    @field_validator("secondaryPhone")
    @classmethod
    def _secondary_phone(cls, v: str | None) -> str | None:
        return validate_organization_phone(v, required=False)

    @model_validator(mode="after")
    def _phone_numbers_must_differ(self) -> "UpdateOrganizationRequest":
        validate_distinct_phone_numbers(self.phone, self.secondaryPhone)
        return self
