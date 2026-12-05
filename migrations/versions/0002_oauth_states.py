"""Add short-lived, browser-bound Roblox OAuth state records."""

from alembic import op

revision = "0002_oauth_states"
down_revision = "0001_financial_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql("""
        CREATE TABLE oauth_state_challenges (
            state_hash CHAR(64) PRIMARY KEY,
            session_binding_hash CHAR(64) NOT NULL,
            code_verifier TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT oauth_state_expiry_ck CHECK (expires_at > created_at)
        );
        CREATE INDEX oauth_state_expiry_idx ON oauth_state_challenges (expires_at);
    """)


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP TABLE oauth_state_challenges")
