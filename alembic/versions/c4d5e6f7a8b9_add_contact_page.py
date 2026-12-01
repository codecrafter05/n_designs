"""add contact page content

Revision ID: c4d5e6f7a8b9
Revises: b7c8d9e0f1a2
Create Date: 2026-12-01 09:40:00.000000

"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.config import settings


revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, None] = "b7c8d9e0f1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

HEADING = "Contact Us"
BODY = (
    "Questions about a size, an order, or a piece — "
    "send a note, or reach the studio directly."
)
INSTAGRAM = "https://www.instagram.com/n.designs.bh"


def _channels() -> list[tuple[str, str, str]]:
    phone = (settings.contact_display or "").strip()
    email = (settings.MAIL_FROM_ADDRESS or "").strip()
    rows: list[tuple[str, str, str]] = []
    if phone:
        rows.append(("phone", "Phone", phone))
        rows.append(("whatsapp", "WhatsApp", phone))
    if "@" in email:
        rows.append(("email", "Email", email))
    rows.append(("instagram", "Instagram", INSTAGRAM))
    return rows


def upgrade() -> None:
    op.add_column("site_settings", sa.Column("contact_heading", sa.String(length=255), nullable=True))
    op.add_column("site_settings", sa.Column("contact_body", sa.Text(), nullable=True))
    op.add_column("site_settings", sa.Column("contact_image_url", sa.String(length=500), nullable=True))
    op.create_table(
        "contact_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_contact_links_id"), "contact_links", ["id"], unique=False)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    conn = op.get_bind()
    existing = conn.execute(sa.text("SELECT id FROM site_settings WHERE id = 1")).fetchone()
    if existing is None:
        conn.execute(
            sa.text(
                "INSERT INTO site_settings "
                "(id, contact_heading, contact_body, updated_at) "
                "VALUES (1, :heading, :body, :updated_at)"
            ),
            {"heading": HEADING, "body": BODY, "updated_at": now},
        )
    else:
        conn.execute(
            sa.text(
                "UPDATE site_settings "
                "SET contact_heading = COALESCE(contact_heading, :heading), "
                "    contact_body = COALESCE(contact_body, :body) "
                "WHERE id = 1"
            ),
            {"heading": HEADING, "body": BODY},
        )

    count = conn.execute(sa.text("SELECT COUNT(*) FROM contact_links")).scalar()
    if not count:
        for index, (kind, label, value) in enumerate(_channels()):
            conn.execute(
                sa.text(
                    "INSERT INTO contact_links "
                    "(kind, label, value, sort_order, created_at) "
                    "VALUES (:kind, :label, :value, :sort_order, :created_at)"
                ),
                {
                    "kind": kind,
                    "label": label,
                    "value": value,
                    "sort_order": index,
                    "created_at": now,
                },
            )


def downgrade() -> None:
    op.drop_index(op.f("ix_contact_links_id"), table_name="contact_links")
    op.drop_table("contact_links")
    op.drop_column("site_settings", "contact_image_url")
    op.drop_column("site_settings", "contact_body")
    op.drop_column("site_settings", "contact_heading")
