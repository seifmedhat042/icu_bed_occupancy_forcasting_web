"""Add configurable occupancy thresholds and operational alert history."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0004"
down_revision = "20261205_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alert_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("warning_pct", sa.Float(), nullable=False, server_default=sa.text("70.0")),
        sa.Column("critical_pct", sa.Float(), nullable=False, server_default=sa.text("85.0")),
        sa.Column("high_risk_pct", sa.Float(), nullable=False, server_default=sa.text("95.0")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "occupancy_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("forecast_origin", sa.Date(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("predicted_utilization", sa.Float(), nullable=False),
        sa.Column("threshold_pct", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("dataset_id", "forecast_origin", "target_date", name="uq_occupancy_alert_forecast"),
    )
    op.create_index("ix_occupancy_alerts_dataset_id", "occupancy_alerts", ["dataset_id"])
    op.create_index("ix_occupancy_alerts_forecast_origin", "occupancy_alerts", ["forecast_origin"])
    op.create_index("ix_occupancy_alerts_target_date", "occupancy_alerts", ["target_date"])
    op.create_index("ix_occupancy_alerts_severity", "occupancy_alerts", ["severity"])
    op.create_index("ix_occupancy_alerts_status", "occupancy_alerts", ["status"])
    op.create_index("ix_occupancy_alerts_created_at", "occupancy_alerts", ["created_at"])
    op.create_index("ix_occupancy_alert_status_created", "occupancy_alerts", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_occupancy_alert_status_created", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_created_at", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_status", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_severity", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_target_date", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_forecast_origin", table_name="occupancy_alerts")
    op.drop_index("ix_occupancy_alerts_dataset_id", table_name="occupancy_alerts")
    op.drop_table("occupancy_alerts")
    op.drop_table("alert_settings")
