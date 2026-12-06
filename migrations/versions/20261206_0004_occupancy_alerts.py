"""Add configurable occupancy thresholds and operational alert history."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0004"
down_revision = "20261205_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "alert_settings" not in existing_tables:
        op.create_table(
        "alert_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("warning_pct", sa.Float(), nullable=False, server_default=sa.text("70.0")),
        sa.Column("critical_pct", sa.Float(), nullable=False, server_default=sa.text("85.0")),
        sa.Column("high_risk_pct", sa.Float(), nullable=False, server_default=sa.text("95.0")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "occupancy_alerts" not in existing_tables:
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

    index_columns = {
        "ix_occupancy_alerts_dataset_id": ["dataset_id"],
        "ix_occupancy_alerts_forecast_origin": ["forecast_origin"],
        "ix_occupancy_alerts_target_date": ["target_date"],
        "ix_occupancy_alerts_severity": ["severity"],
        "ix_occupancy_alerts_status": ["status"],
        "ix_occupancy_alerts_created_at": ["created_at"],
        "ix_occupancy_alert_status_created": ["status", "created_at"],
    }
    existing_indexes = {item["name"] for item in sa.inspect(bind).get_indexes("occupancy_alerts")}
    for index_name, columns in index_columns.items():
        if index_name not in existing_indexes:
            op.create_index(index_name, "occupancy_alerts", columns)


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "occupancy_alerts" in tables:
        existing_indexes = {item["name"] for item in sa.inspect(bind).get_indexes("occupancy_alerts")}
        for index_name in (
            "ix_occupancy_alert_status_created",
            "ix_occupancy_alerts_created_at",
            "ix_occupancy_alerts_status",
            "ix_occupancy_alerts_severity",
            "ix_occupancy_alerts_target_date",
            "ix_occupancy_alerts_forecast_origin",
            "ix_occupancy_alerts_dataset_id",
        ):
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name="occupancy_alerts")
        op.drop_table("occupancy_alerts")
    if "alert_settings" in tables:
        op.drop_table("alert_settings")
