"""Create the PostgreSQL financial core and append-only ledger."""

from pathlib import Path

from alembic import op

revision = "0001_financial_core"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_SQL = (Path(__file__).with_suffix(".sql")).read_text(encoding="utf-8")


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SCHEMA_SQL)


def downgrade() -> None:
    op.get_bind().exec_driver_sql("""
        DROP TABLE prison_records, bank_settings, notifications, admin_logs,
            credit_history, loans, ledger_entries, transactions, business_members,
            businesses, accounts, users CASCADE;
        DROP FUNCTION assert_financial_transaction_balanced();
        DROP FUNCTION require_personal_loan_account();
        DROP FUNCTION require_business_account_type();
        DROP FUNCTION keep_financial_ledger_immutable();
        DROP FUNCTION guard_account_balance_update();
        DROP FUNCTION apply_ledger_entry_to_balance();
    """)
