from pydantic import BaseModel, field_validator
from vora_shared.validators import validate_text_input


class AddressBlockIn(BaseModel):
    country: str | None = None
    state: str | None = None
    city: str | None = None
    locality: str | None = None

    @field_validator("locality")
    @classmethod
    def _locality(cls, value: str | None) -> str | None:
        return validate_text_input(value, "Locality")


class AddressIn(BaseModel):
    permanentAddress: AddressBlockIn | None = None
    temporaryAddress: AddressBlockIn | None = None
