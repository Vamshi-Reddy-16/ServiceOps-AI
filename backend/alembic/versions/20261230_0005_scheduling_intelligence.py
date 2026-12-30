"""Add scheduling intelligence fields and approval records."""

import sqlalchemy as sa

from alembic import op

revision = "20261230_0005"
down_revision = "20261230_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("technicians", sa.Column("skills", sa.JSON(), nullable=True))
    op.execute("UPDATE technicians SET skills = '[]'::json WHERE skills IS NULL")
    op.alter_column("technicians", "skills", nullable=False)
    op.add_column(
        "repair_visits", sa.Column("service_duration_minutes", sa.Integer(), nullable=True)
    )
    op.add_column("repair_visits", sa.Column("priority", sa.Integer(), nullable=True))
    op.add_column("repair_visits", sa.Column("location_label", sa.String(160), nullable=True))
    op.execute(
        "UPDATE repair_visits SET service_duration_minutes = 120 WHERE service_duration_minutes IS NULL"
    )
    op.execute("UPDATE repair_visits SET priority = 50 WHERE priority IS NULL")
    op.execute("UPDATE repair_visits SET location_label = 'Hyderabad' WHERE location_label IS NULL")
    op.alter_column("repair_visits", "service_duration_minutes", nullable=False)
    op.alter_column("repair_visits", "priority", nullable=False)
    op.alter_column("repair_visits", "location_label", nullable=False)
    op.create_table(
        "optimization_runs",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("engine", sa.String(40), nullable=False),
        sa.Column("objective_weights", sa.JSON(), nullable=False),
        sa.Column("proposal", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(40), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("approved_by", sa.String(40), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_optimization_runs_service_date_created",
        "optimization_runs",
        ["service_date", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_optimization_runs_service_date_created", table_name="optimization_runs")
    op.drop_table("optimization_runs")
    op.drop_column("repair_visits", "location_label")
    op.drop_column("repair_visits", "priority")
    op.drop_column("repair_visits", "service_duration_minutes")
    op.drop_column("technicians", "skills")
