"""Allow account removal while retaining historical activity, and version auth tokens."""

from alembic import op
import sqlalchemy as sa

revision = "20261205_0003"
down_revision = "20261205_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    user_columns = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    if "token_version" not in user_columns:
        op.add_column(
            "users",
            sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("0")),
        )

    # The initial schema migration imports the current ORM metadata, so these
    # changes may already exist on a clean database. Keep the migration safe
    # for both clean installs and databases upgrading from an older revision.
    for table_name in ("forecast_runs", "report_jobs"):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    # This downgrade intentionally fails if deleted-user history has NULL user_id values.
    with op.batch_alter_table("report_jobs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

    with op.batch_alter_table("forecast_runs") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

    user_columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("users")}
    if "token_version" in user_columns:
        op.drop_column("users", "token_version")
