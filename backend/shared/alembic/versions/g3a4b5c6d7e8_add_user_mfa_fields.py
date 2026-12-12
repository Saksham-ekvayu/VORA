"""add user mfa fields

Revision ID: g3a4b5c6d7e8
Revises: f2a3b4c5d6e7
Create Date: 2026-11-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "g3a4b5c6d7e8"
down_revision: str | Sequence[str] | None = "f2a3b4c5d6e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfaEnabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("mfaSecretEncrypted", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("mfaPendingSecretEncrypted", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("mfaEnrolledAt", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("mfaRecoveryCodes", JSONB(), nullable=True))
    op.add_column("users", sa.Column("mfaLastUsedStep", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("mfaChallengeNonce", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("mfaFailedAttempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("mfaLockedUntil", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "mfaLockedUntil")
    op.drop_column("users", "mfaFailedAttempts")
    op.drop_column("users", "mfaChallengeNonce")
    op.drop_column("users", "mfaLastUsedStep")
    op.drop_column("users", "mfaRecoveryCodes")
    op.drop_column("users", "mfaEnrolledAt")
    op.drop_column("users", "mfaPendingSecretEncrypted")
    op.drop_column("users", "mfaSecretEncrypted")
    op.drop_column("users", "mfaEnabled")
