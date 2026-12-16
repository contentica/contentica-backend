"""Remember the source of a private program copy."""

import sqlalchemy as sa
from alembic import op

revision = "0003_program_import"
down_revision = "0002_collections_activity"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("trajectories", sa.Column("source_program_id", sa.Integer(), nullable=True))
    op.create_unique_constraint("uq_user_program", "trajectories", ["user_id", "source_program_id"])


def downgrade():
    op.drop_constraint("uq_user_program", "trajectories", type_="unique")
    op.drop_column("trajectories", "source_program_id")
