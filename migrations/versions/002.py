import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.create_table(
        "quota",
        sa.Column("project", sa.String(), primary_key=True),
        sa.Column("day", sa.Integer(), primary_key=True),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("micros", sa.BigInteger(), nullable=False),
    )
    op.create_index(
        "ix_records_project_kind_created", "records", ["project", "kind", "created"]
    )
    op.create_index("ix_records_kind_due", "records", ["kind", "due"])


def downgrade():
    op.drop_index("ix_records_kind_due", table_name="records")
    op.drop_index("ix_records_project_kind_created", table_name="records")
    op.drop_table("quota")
