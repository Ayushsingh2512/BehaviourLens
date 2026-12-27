"""Scope API transactions to a tenant and add compressed observation archival."""

import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.create_table(
        "observation_archive",
        sa.Column("run", sa.String(), primary_key=True),
        sa.Column("phase", sa.String(), primary_key=True),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("archived", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(
            ["run", "phase"], ["batches.run", "batches.phase"], ondelete="CASCADE"
        ),
    )
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("""
      DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'behaviourlens_tenant') THEN
          CREATE ROLE behaviourlens_tenant NOLOGIN NOBYPASSRLS;
        END IF;
        EXECUTE format('GRANT behaviourlens_tenant TO %I', session_user);
      END $$;
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO behaviourlens_tenant")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON records TO behaviourlens_tenant"
    )
    op.execute(
        "GRANT SELECT ON quota, batches, observation_archive TO behaviourlens_tenant"
    )
    for table in ("records", "quota"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_scope ON {table} TO behaviourlens_tenant
            USING (project = current_setting('behaviourlens.project', true))""")
    for table in ("batches", "observation_archive"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_scope ON {table} TO behaviourlens_tenant
            USING (EXISTS (SELECT 1 FROM records WHERE records.id = {table}.run
             AND records.kind = 'run'
             AND records.project = current_setting('behaviourlens.project', true)))""")


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in ("records", "quota", "batches", "observation_archive"):
            op.execute(f"DROP POLICY tenant_scope ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT count(*) FROM observation_archive")).scalar():
        raise RuntimeError(
            "Restore archived observations before downgrading revision 003"
        )
    op.drop_table("observation_archive")
