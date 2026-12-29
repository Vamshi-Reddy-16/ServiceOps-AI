"""add durable workflow and do-not-call fields"""

import sqlalchemy as sa

from alembic import op

revision = "20261229_0002"
down_revision = "20261229_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column("do_not_call", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("customers", sa.Column("do_not_call_at", sa.DateTime(timezone=True)))
    op.add_column("call_responses", sa.Column("run_id", sa.String(length=80)))
    op.add_column("call_responses", sa.Column("response_index", sa.Integer()))
    op.create_unique_constraint(
        "uq_call_response_run_index", "call_responses", ["run_id", "response_index"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_call_response_run_index", "call_responses", type_="unique")
    op.drop_column("call_responses", "response_index")
    op.drop_column("call_responses", "run_id")
    op.drop_column("customers", "do_not_call_at")
    op.drop_column("customers", "do_not_call")
