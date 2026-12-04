"""Store report CSV content in the database for serverless deployments."""
from alembic import op
import sqlalchemy as sa

revision = "20261205_0002"
down_revision = "20261203_0001"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("report_jobs")}
    if "report_content" not in columns:
        op.add_column("report_jobs", sa.Column("report_content", sa.Text(), nullable=True))

def downgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("report_jobs")}
    if "report_content" in columns:
        op.drop_column("report_jobs", "report_content")
