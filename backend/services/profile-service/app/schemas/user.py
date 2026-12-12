from pydantic import BaseModel, field_validator, model_validator
from vora_shared.validators import validate_distinct_phone_numbers, validate_name, validate_phone


class ProfileUpdateRequest(BaseModel):
    """Schema for updating a user's own profile."""

    name: str | None = None
    phone: str | None = None
    secondaryPhone: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return validate_name(v, required=False)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @field_validator("secondaryPhone")
    @classmethod
    def _secondary_phone(cls, v: str | None) -> str | None:
        return validate_phone(v, required=False)

    @model_validator(mode="after")
    def _phone_numbers_must_differ(self) -> "ProfileUpdateRequest":
        validate_distinct_phone_numbers(self.phone, self.secondaryPhone)
        return self
