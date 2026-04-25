"""add fk_utm_links_draft_id constraint

Revision ID: 9bc983f32b8e
Revises: fd4ad8aaff70
Create Date: 2026-04-25 18:11:13.157561

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9bc983f32b8e'
down_revision: Union[str, Sequence[str], None] = 'fd4ad8aaff70'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_foreign_key(
        "fk_utm_links_draft_id", "utm_links", "drafts", ["draft_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_utm_links_draft_id", "utm_links", type_="foreignkey")
