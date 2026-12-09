"""Track in-person appointment bookings and reception-created patient records."""

from alembic import op
import sqlalchemy as sa

revision = "20261209_0006"
down_revision = "20261208_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("login_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    # SQLite cannot ALTER TABLE to add a foreign-key constraint. Alembic's
    # batch mode rebuilds the appointments table on SQLite and uses ordinary
    # ALTER statements on databases that support them (e.g. PostgreSQL).
    with op.batch_alter_table("appointments") as batch_op:
        batch_op.add_column(
            sa.Column("booking_source", sa.String(length=20), nullable=False, server_default="online"),
        )
        batch_op.add_column(
            sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        )
        batch_op.create_foreign_key(
            "fk_appointments_created_by_user_id_users",
            "users",
            ["created_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_index("ix_appointments_booking_source", "appointments", ["booking_source"])
    op.create_index("ix_appointments_created_by_user_id", "appointments", ["created_by_user_id"])


def downgrade() -> None:
    op.drop_index("ix_appointments_created_by_user_id", table_name="appointments")
    op.drop_index("ix_appointments_booking_source", table_name="appointments")
    with op.batch_alter_table("appointments") as batch_op:
        batch_op.drop_constraint("fk_appointments_created_by_user_id_users", type_="foreignkey")
        batch_op.drop_column("created_by_user_id")
        batch_op.drop_column("booking_source")
    op.drop_column("users", "login_enabled")
