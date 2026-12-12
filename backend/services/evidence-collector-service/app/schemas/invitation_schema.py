"""Response shapes of the invitation endpoints (send, list, summary).

Typed on purpose: they appear in the service's OpenAPI document, so a frontend can generate its client
types from them. Every field is always present in a response (possibly null).
"""

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.device_schema import Pagination
from app.schemas.device_schema import _Out as ResponseModel

InvitationStage = Literal["send_failed", "sent", "registered", "reporting", "silent"]


# ---------------------------------------------------------------- sending
class SendEmailResponse(ResponseModel):
    status: bool = True
    message: str


class SendResult(ResponseModel):
    to_email: str
    sent: bool
    error: str | None = Field(None, description="Why this recipient was skipped or failed.")


class BulkSendResponse(ResponseModel):
    status: bool = True
    total: int
    sent_count: int
    failed_count: int
    results: list[SendResult]


class CreateInvitationResponse(ResponseModel):
    status: bool = True
    invitation_id: str
    tenant_id: str | None
    enroll_token: str = Field(description="Shown only here. The database keeps just its hash.")
    windows_installer_link: str
    linux_command: str = Field(description="`<API_KEY>` is a placeholder for the admin to fill in.")


# ---------------------------------------------------------------- listing
class AssignedControl(ResponseModel):
    merge_id: str | None
    section_id: str | None
    control_id: str | None


class InvitationDevice(ResponseModel):
    id: str = Field(description="Use it for /devices/{id}.")
    last_checkin_at: datetime | None
    compliant: bool | None
    score_percent: float | None
    checks_failed: int | None


class InvitationItem(ResponseModel):
    id: str
    tenant_id: str | None = Field(description="The organisation this invitation belongs to.")
    organisation_name: str | None
    email: str
    client_name: str | None
    platform: str = Field(description="windows | linux")
    stage: InvitationStage
    installed: bool = Field(
        description="A machine reported from ANY invitation sent to this address (a re-send does not reset it)."
    )
    sent_at: datetime
    days_since_sent: int
    send_error: str | None = Field(description="Why the email failed, when stage = send_failed.")
    assigned_control: AssignedControl
    hostname: str | None = Field(description="Known once the machine has reported.")
    downloaded_at: datetime | None = Field(description="The email link was opened.")
    registered_at: datetime | None
    claimed_at: datetime | None = Field(description="The machine's first report with the token.")
    token_expires_at: datetime | None
    device: InvitationDevice | None = Field(description="null until the machine has reported.")


class StageCounts(ResponseModel):
    send_failed: int
    sent: int
    registered: int
    reporting: int
    silent: int


class InvitationListResponse(ResponseModel):
    status: bool = True
    total: int
    counts: StageCounts = Field(
        description="Over ALL invitations in scope, whatever `stage` filters the list to."
    )
    invitations: list[InvitationItem]
    pagination: Pagination


# ---------------------------------------------------------------- per-organisation install summary
class InstallCounts(ResponseModel):
    invited: int = Field(description="Addresses an email was successfully sent to.")
    installed: int = Field(
        description="Of those, a machine reported (or was registered) from any of their invitations."
    )
    not_installed: int
    downloaded_not_installed: int = Field(
        description="Opened the link and downloaded the installer, but no machine reported."
    )
    send_failed: int = Field(description="Addresses where every send failed - the email never reached them.")
    reporting: int = Field(description="Of the installed: data in the last 48 h.")
    silent: int = Field(description="Of the installed: nothing for 48 h.")
    install_rate_percent: float | None = Field(
        description="installed / invited; null when nobody was invited."
    )


class OrganisationInstallSummary(InstallCounts):
    tenant_id: str | None = Field(
        description="null = invitations that belong to no organisation (system sends)."
    )
    organisation_name: str | None


class InstallSummaryResponse(ResponseModel):
    status: bool = True
    totals: InstallCounts
    organisations: list[OrganisationInstallSummary]
