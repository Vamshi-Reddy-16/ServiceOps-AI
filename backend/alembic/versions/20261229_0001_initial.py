"""create the frozen milestone 1 relational schema"""

import sqlalchemy as sa

from alembic import op

revision = "20261229_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # This revision is intentionally explicit. Future model changes belong in a new revision.
    op.create_table(
        "customers",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("preferred_language", sa.String(10), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("landmark", sa.String(160), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("phone", name="uq_customers_phone"),
    )
    op.create_table(
        "technicians",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("service_area", sa.String(80), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("phone", name="uq_technicians_phone"),
    )
    op.create_table(
        "technician_time_slots",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column(
            "technician_id",
            sa.String(40),
            sa.ForeignKey("technicians.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "technician_id", "starts_at", "ends_at", name="uq_technician_slot_window"
        ),
    )
    op.create_table(
        "repair_visits",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column(
            "customer_id",
            sa.String(40),
            sa.ForeignKey("customers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("appliance_type", sa.String(60), nullable=False),
        sa.Column("appliance_problem", sa.Text(), nullable=False),
        sa.Column("preferred_language", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "waiting_list_entries",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column(
            "customer_id",
            sa.String(40),
            sa.ForeignKey("customers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("appliance_type", sa.String(60), nullable=False),
        sa.Column("appliance_problem", sa.Text(), nullable=False),
        sa.Column("preferred_time_window", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "call_responses",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column(
            "visit_id",
            sa.String(40),
            sa.ForeignKey("repair_visits.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("response_key", sa.String(40), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False),
        sa.Column("raw_input", sa.Text()),
        sa.Column("notes", sa.Text()),
        sa.Column(
            "recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "final_schedule_allocations",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column(
            "visit_id",
            sa.String(40),
            sa.ForeignKey("repair_visits.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "slot_id",
            sa.String(40),
            sa.ForeignKey("technician_time_slots.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "allocated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("released_at", sa.DateTime(timezone=True)),
        sa.Column("release_reason", sa.Text()),
    )
    op.create_index(
        "ix_slots_service_date_status", "technician_time_slots", ["service_date", "status"]
    )
    op.create_index(
        "ix_slots_technician_service_date",
        "technician_time_slots",
        ["technician_id", "service_date"],
    )
    op.create_index("ix_visits_service_date_status", "repair_visits", ["service_date", "status"])
    op.create_index(
        "ix_waiting_list_service_date_status", "waiting_list_entries", ["service_date", "status"]
    )
    op.create_index(
        "ix_call_responses_visit_created", "call_responses", ["visit_id", "recorded_at"]
    )
    op.create_index(
        "uq_active_allocation_slot",
        "final_schedule_allocations",
        ["slot_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_active_allocation_visit",
        "final_schedule_allocations",
        ["visit_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index("ix_allocations_status", "final_schedule_allocations", ["status"])


def downgrade() -> None:
    op.drop_table("final_schedule_allocations")
    op.drop_table("call_responses")
    op.drop_table("waiting_list_entries")
    op.drop_table("repair_visits")
    op.drop_table("technician_time_slots")
    op.drop_table("technicians")
    op.drop_table("customers")
