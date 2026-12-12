from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator
from vora_shared.validators import validate_email, validate_text_input


class PatchStatus(BaseModel):
    last_hotfix_id: str | None = None
    last_installed_on: str | None = None
    pending_update_count: int | None = None


class AntivirusStatus(BaseModel):
    product_name: str | None = None
    enabled: bool | None = None
    real_time_protection: bool | None = None
    signature_last_updated: str | None = None


class FirewallProfileStatus(BaseModel):
    name: str
    enabled: bool


class LocalUserStatus(BaseModel):
    name: str
    enabled: bool | None = None
    last_logon: str | None = None


class UserActivityStatus(BaseModel):
    total_users: int
    currently_logged_in: str | None = None
    most_active_user: str | None = None
    most_active_last_logon: str | None = None
    users: list[LocalUserStatus] = []


class InstalledSoftware(BaseModel):
    name: str
    version: str | None = None
    publisher: str | None = None
    install_date: str | None = None
    install_location: str | None = None


class SoftwareInventory(BaseModel):
    total_software: int
    software: list[InstalledSoftware] = []


class RemoteSecurityStatusRequest(BaseModel):
    hostname: str
    collected_at: str
    patch: PatchStatus
    antivirus: AntivirusStatus
    firewall: list[FirewallProfileStatus]
    users: UserActivityStatus | None = None
    software: SoftwareInventory | None = None
    # ISO/IEC 27001:2022 Annex A.8 evidence (agent v0.2.0+). Kept as loose dicts:
    # control keys such as "A.8.1_endpoint" aren't valid field names, and they
    # must reach the evidence PDF unchanged. Older agents simply omit these.
    schema_version: str | None = None
    standard: str | None = None
    agent: dict[str, Any] | None = None
    device: dict[str, Any] | None = None
    controls: dict[str, Any] | None = None
    logs: dict[str, Any] | None = None
    # Accepted so a client that sends it doesn't get a 422, but never trusted:
    # the server recomputes evidence_results (annex_a8_evaluator.enrich_payload).
    evidence_results: list[dict[str, Any]] | None = None


class RegisterMachineRequest(BaseModel):
    merge_id: str
    section_id: str
    control_id: str
    hostname: str


class SendAgentEmailRequest(BaseModel):
    """Only `to_email` is needed. The company name comes from the organisation, the sender name from
    the logged-in user, and the organisation from the login - send them only to override."""

    model_config = ConfigDict(populate_by_name=True)

    # `to` is still accepted (older callers); `to_email` is the name to use
    to_email: str = Field(
        validation_alias=AliasChoices("reciever_email", "to"),
        description="The person to email the installer link to.",
    )
    reciever_name: str = Field("there", description="Used in the greeting: 'Hi {client_name}'.")
    sender_id: str | None = Field(None, description="Default: the logged-in user's name.")
    tenant_id: str | None = None
    merge_id: str | None = Field(None, description="LIVE framework package used for setup tracking.")

    @field_validator("to_email")
    @classmethod
    def _email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("reciever_name")
    @classmethod
    def _recipient_name(cls, value: str) -> str:
        validate_text_input(value, "Recipient name")
        return value


class BulkEmailRecipient(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    to_email: str = Field(validation_alias=AliasChoices("to_email", "to"))
    client_name: str = "there"
    tenant_id: str | None = None
    merge_id: str | None = None
    section_id: str | None = None
    control_id: str | None = None

    @field_validator("to_email")
    @classmethod
    def _email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("client_name")
    @classmethod
    def _client_name(cls, value: str) -> str:
        validate_text_input(value, "Recipient name")
        return value


class SendAgentEmailBulkRequest(BaseModel):
    recipients: list[BulkEmailRecipient]
    sender_name: str | None = Field(None, description="Default: the logged-in user's name.")
    company_name: str | None = Field(None, description="Default: the organisation's name.")


class CompleteRegistrationRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    to_email: str = Field(validation_alias=AliasChoices("to_email", "to"))
    hostname: str


class CreateInvitationRequest(BaseModel):
    """An invitation without an email: returns the enrollment token for you to hand over yourself
    (Linux machines, or when mail is blocked)."""

    email: str
    client_name: str = "there"
    platform: str = "linux"  # windows | linux - only changes which ready-made instructions come back
    tenant_id: str | None = None
    merge_id: str | None = None
    section_id: str | None = None
    control_id: str | None = None
