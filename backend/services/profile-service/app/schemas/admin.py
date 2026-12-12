from pydantic import BaseModel, field_validator, model_validator
from vora_shared.validators import (
    validate_designation,
    validate_distinct_phone_numbers,
    validate_email,
    validate_name,
    validate_phone,
    validate_role,
)


class CreateUserRequest(BaseModel):
    """Matches Node's `createUserValidation`: name/email/role required, phone
    optional, tenantId required for tenant-bound organization admin roles."""

    name: str
    email: str
    role: str
    phone: str | None = None
    secondaryPhone: str | None = None
    designation: str | None = None
    tenantId: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return validate_name(v, required=True)

    @field_validator("designation")
    @classmethod
    def _designation(cls, v: str | None) -> str | None:
        return validate_designation(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return validate_email(v)

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        return validate_role(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @field_validator("secondaryPhone")
    @classmethod
    def _secondary_phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @model_validator(mode="after")
    def _phone_numbers_must_differ(self) -> "CreateUserRequest":
        validate_distinct_phone_numbers(self.phone, self.secondaryPhone)
        return self


class UpdateUserRequest(BaseModel):
    """Matches Node's `updateUserValidation`: name + role required, phone
    optional (mirrors the Node validation chain even though the controller
    itself treats every field as optional when building the update)."""

    name: str
    role: str
    phone: str | None = None
    secondaryPhone: str | None = None
    designation: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return validate_name(v, required=True)

    @field_validator("designation")
    @classmethod
    def _designation(cls, v: str | None) -> str | None:
        return validate_designation(v)

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        return validate_role(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @field_validator("secondaryPhone")
    @classmethod
    def _secondary_phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @model_validator(mode="after")
    def _phone_numbers_must_differ(self) -> "UpdateUserRequest":
        validate_distinct_phone_numbers(self.phone, self.secondaryPhone)
        return self
