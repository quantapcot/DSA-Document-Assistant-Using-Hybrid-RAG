"""Store encrypted Auth email jobs in a transactional outbox."""
from alembic import op
import sqlalchemy as sa

revision = "6a02"
down_revision = "6a01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_email_outbox",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("payload", sa.LargeBinary()),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(16), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("lease_id", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(32)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("state IN ('pending','processing','sent','dead')", name="ck_auth_email_outbox_state"),
        sa.CheckConstraint("attempts >= 0", name="ck_auth_email_outbox_attempts"),
    )
    op.create_index("ix_auth_email_outbox_schedule", "auth_email_outbox", ["state", "next_attempt_at"])
    op.create_index("ix_auth_email_outbox_lease", "auth_email_outbox", ["state", "lease_until"])


def downgrade() -> None:
    op.drop_table("auth_email_outbox")
