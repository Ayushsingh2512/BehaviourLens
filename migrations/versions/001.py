import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "records",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("project", sa.String, nullable=False, index=True),
        sa.Column("kind", sa.String, nullable=False, index=True),
        sa.Column("created", sa.Float, index=True),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("secret", sa.String),
        sa.Column("due", sa.Float),
        sa.Column("lease", sa.Float),
    )
    op.create_table(
        "batches",
        sa.Column("run", sa.String, primary_key=True),
        sa.Column("phase", sa.String, primary_key=True),
        sa.Column("rows", sa.JSON, nullable=False),
        sa.Column("reserved", sa.Integer, nullable=False),
        sa.UniqueConstraint("run", "phase"),
    )


def downgrade():
    op.drop_table("batches")
    op.drop_table("records")
