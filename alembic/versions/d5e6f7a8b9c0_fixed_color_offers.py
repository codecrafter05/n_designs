"""one sellable offer per color, quantity optional

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-12-01 09:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "product_variants",
        "stock_quantity",
        existing_type=sa.Integer(),
        nullable=True,
    )
    conn = op.get_bind()
    color_ids = [
        row[0]
        for row in conn.execute(sa.text("SELECT id FROM product_colors")).fetchall()
    ]
    for color_id in color_ids:
        existing = conn.execute(
            sa.text(
                "SELECT id FROM product_variants "
                "WHERE product_color_id = :cid AND size = 'standard' LIMIT 1"
            ),
            {"cid": color_id},
        ).fetchone()
        if existing:
            continue
        rows = conn.execute(
            sa.text(
                "SELECT price, compare_at_price FROM product_variants "
                "WHERE product_color_id = :cid ORDER BY id"
            ),
            {"cid": color_id},
        ).fetchall()
        if not rows:
            continue
        price, compare = rows[0]
        for row_price, row_compare in rows:
            if row_compare is not None and row_price is not None and row_compare < row_price:
                if compare is None or row_compare < compare:
                    price, compare = row_price, row_compare
        conn.execute(
            sa.text(
                "INSERT INTO product_variants "
                "(product_color_id, size, stock_quantity, price, compare_at_price) "
                "VALUES (:cid, 'standard', NULL, :price, :compare)"
            ),
            {"cid": color_id, "price": price, "compare": compare},
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "DELETE FROM product_variants "
            "WHERE size = 'standard' AND stock_quantity IS NULL"
        )
    )
    op.alter_column(
        "product_variants",
        "stock_quantity",
        existing_type=sa.Integer(),
        nullable=False,
        server_default="0",
    )
