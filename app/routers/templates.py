"""Template management endpoints — upload .docx templates."""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.database.models import TemplateSet
from app.storage import get_storage
from app.templates.template_parser import TemplateParser
from app.utils.security import TokenData, get_current_token, require_role

logger = logging.getLogger("app.routers.templates")
router = APIRouter(prefix="/templates", tags=["templates"])

_ALLOWED_MIME = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",
}


# ── Response schemas ───────────────────────────────────────────────────────────


class TemplateSetResponse(BaseModel):
    id: str
    name: str
    sow_fields: list[str]
    mom_fields: list[str]


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=TemplateSetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_templates(
    name: str,
    sow_template: UploadFile = File(None),
    mom_template: UploadFile = File(None),
    token: TokenData = Depends(require_role("admin", "project_manager")),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload SOW and/or MOM .docx templates.
    Placeholders like {{PROJECT_OVERVIEW}} are auto-detected.
    """
    if not sow_template and not mom_template:
        raise HTTPException(status_code=400, detail="Provide at least one template file")

    storage = get_storage()
    sow_fields: list[str] = []
    mom_fields: list[str] = []
    sow_key: str | None = None
    mom_key: str | None = None

    def _save_template(file: UploadFile, label: str) -> tuple[str, list[str]]:
        content = file.file.read()
        key = f"templates/{token.org}/{label}_{uuid.uuid4().hex}.docx"
        local_path = storage.save(content, key)
        # Parse fields from the saved file
        parser = TemplateParser(local_path)
        fields = parser.extract_fields()
        return key, fields

    if sow_template:
        sow_key, sow_fields = _save_template(sow_template, "sow")
    if mom_template:
        mom_key, mom_fields = _save_template(mom_template, "mom")

    ts = TemplateSet(
        organization_id=token.org,
        name=name,
        sow_template_path=sow_key,
        mom_template_path=mom_key,
        sow_fields=sow_fields,
        mom_fields=mom_fields,
    )
    db.add(ts)
    await db.flush()

    logger.info("Template set '%s' created for org %s", name, token.org)
    return TemplateSetResponse(
        id=ts.id,
        name=ts.name,
        sow_fields=sow_fields,
        mom_fields=mom_fields,
    )


@router.get("", response_model=list[TemplateSetResponse])
async def list_templates(
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TemplateSet).where(TemplateSet.organization_id == token.org)
    )
    return [
        TemplateSetResponse(
            id=ts.id,
            name=ts.name,
            sow_fields=ts.sow_fields or [],
            mom_fields=ts.mom_fields or [],
        )
        for ts in result.scalars().all()
    ]


@router.get("/{template_id}", response_model=TemplateSetResponse)
async def get_template(
    template_id: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    ts = await db.get(TemplateSet, template_id)
    if ts is None or ts.organization_id != token.org:
        raise HTTPException(status_code=404, detail="Template not found")
    return TemplateSetResponse(
        id=ts.id,
        name=ts.name,
        sow_fields=ts.sow_fields or [],
        mom_fields=ts.mom_fields or [],
    )
