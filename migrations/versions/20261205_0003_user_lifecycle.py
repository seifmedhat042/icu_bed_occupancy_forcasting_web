"""Allow account removal while retaining historical activity, and version auth tokens."""

from alembic import op
import sqlalchemy as sa

revision = "20261205_0003"
down_revision = "20261205_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )

    # Preserve forecast/report history after an account row is permanently deleted.
    with op.batch_alter_table("forecast_runs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=True)

    with op.batch_alter_table("report_jobs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    # This downgrade intentionally fails if deleted-user history has NULL user_id values.
    with op.batch_alter_table("report_jobs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

    with op.batch_alter_table("forecast_runs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

    op.drop_column("users", "token_version")
