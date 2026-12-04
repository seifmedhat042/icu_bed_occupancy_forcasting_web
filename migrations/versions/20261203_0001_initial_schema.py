"""Initial normalized ICU Insight schema (10 related entities)."""
from alembic import op
from backend.database import Base
from backend import models  # noqa: F401

revision = "20261203_0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
