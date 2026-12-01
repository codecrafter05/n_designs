import logging
import os
from datetime import datetime, timezone
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.site_content import (
    CONTACT_KIND_LABELS,
    CONTACT_KINDS,
    contact_links,
    get_or_create_site_settings,
    get_site_settings,
    present_contact_link,
)
from app.core.uploads import delete_image, save_image
from app.models.site import ContactLink

router = APIRouter(tags=["admin-contact"])
logger = logging.getLogger(__name__)

_PROJECT_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
)
templates = Jinja2Templates(directory=os.path.join(_PROJECT_ROOT, "views"))

ADMIN_PATH = "/admin/contact"
HEADING_MAX = 255
LABEL_MAX = 80
VALUE_MAX = 500
LINK_MAX = 12


def _redirect(**params: str) -> RedirectResponse:
    qs = urlencode({k: v for k, v in params.items() if v})
    url = f"{ADMIN_PATH}?{qs}" if qs else ADMIN_PATH
    return RedirectResponse(url=url, status_code=303)


def _blank(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def _parse_links(kinds: list[str], labels: list[str], values: list[str]) -> list[dict]:
    count = max(len(kinds), len(labels), len(values))
    parsed = []
    for index in range(count):
        kind = (kinds[index] if index < len(kinds) else "").strip().lower()
        label = (labels[index] if index < len(labels) else "").strip()
        value = (values[index] if index < len(values) else "").strip()
        if not kind and not label and not value:
            continue
        if kind not in CONTACT_KINDS:
            raise ValueError("Choose a type for each contact channel.")
        if not value:
            continue
        if len(label) > LABEL_MAX:
            raise ValueError("Channel names must be 80 characters or fewer.")
        if len(value) > VALUE_MAX:
            raise ValueError("Channel details must be 500 characters or fewer.")
        if present_contact_link(kind, label or CONTACT_KIND_LABELS[kind], value) is None:
            raise ValueError(f"Check the {CONTACT_KIND_LABELS[kind]} details and try again.")
        parsed.append(
            {
                "kind": kind,
                "label": label or CONTACT_KIND_LABELS[kind],
                "value": value,
            }
        )
    if len(parsed) > LINK_MAX:
        raise ValueError(f"Add up to {LINK_MAX} contact channels.")
    return parsed


@router.get(ADMIN_PATH, response_class=HTMLResponse, include_in_schema=False)
def contact_admin_page(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "admin/contact/index.html",
        {
            "request": request,
            "page_title": "Contact",
            "settings": get_site_settings(db),
            "links": contact_links(db),
            "kinds": [
                {"id": kind, "label": CONTACT_KIND_LABELS[kind]} for kind in CONTACT_KINDS
            ],
        },
    )


@router.post(ADMIN_PATH, include_in_schema=False)
async def contact_admin_save(
    db: Session = Depends(get_db),
    contact_heading: str = Form(""),
    contact_body: str = Form(""),
    contact_clear_image: str = Form(""),
    contact_image: UploadFile | None = File(None),
    link_kind: list[str] = Form(default=[]),
    link_label: list[str] = Form(default=[]),
    link_value: list[str] = Form(default=[]),
):
    heading = _blank(contact_heading)
    body = _blank(contact_body)
    if heading and len(heading) > HEADING_MAX:
        return _redirect(error="Heading must be 255 characters or fewer.")
    try:
        items = _parse_links(link_kind, link_label, link_value)
    except ValueError as exc:
        return _redirect(error=str(exc))

    saved_url: str | None = None
    pending_delete: list[str] = []
    try:
        row = get_or_create_site_settings(db)
        row.contact_heading = heading
        row.contact_body = body
        uploaded = contact_image is not None and bool(contact_image.filename)
        if uploaded:
            saved_url = save_image(contact_image, "contact")
            if row.contact_image_url and row.contact_image_url != saved_url:
                pending_delete.append(row.contact_image_url)
            row.contact_image_url = saved_url
        elif contact_clear_image == "1" and row.contact_image_url:
            pending_delete.append(row.contact_image_url)
            row.contact_image_url = None

        db.query(ContactLink).delete(synchronize_session=False)
        for index, item in enumerate(items):
            db.add(
                ContactLink(
                    kind=item["kind"],
                    label=item["label"],
                    value=item["value"],
                    sort_order=index,
                )
            )
        row.updated_at = datetime.now(timezone.utc)
        db.commit()
    except HTTPException as exc:
        db.rollback()
        if saved_url:
            delete_image(saved_url)
        return _redirect(error=str(exc.detail))
    except Exception:
        logger.exception("Could not save contact page")
        db.rollback()
        if saved_url:
            delete_image(saved_url)
        return _redirect(error="Could not save the contact page.")

    for url in pending_delete:
        delete_image(url)
    return _redirect(notice="Contact page saved.")
