"""users table and members.user_id (authentication)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=10), server_default="user", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )

    op.add_column("members", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_members_user_id_users", "members", "users",
                          ["user_id"], ["id"], ondelete="SET NULL")
    op.create_unique_constraint("uq_members_user_id", "members", ["user_id"])


def downgrade() -> None:
    op.drop_constraint("uq_members_user_id", "members", type_="unique")
    op.drop_constraint("fk_members_user_id_users", "members", type_="foreignkey")
    op.drop_column("members", "user_id")
    op.drop_table("users")
