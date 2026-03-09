"""Document retrieval endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.database.models import GeneratedDocument, Meeting
from app.storage import get_storage
from app.utils.security import TokenData, get_current_token

logger = logging.getLogger("app.routers.documents")
router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentResponse(BaseModel):
    id: str
    meeting_id: str
    document_type: str
    format: str
    status_header: str | None
    download_url: str


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    """Return metadata and a download link for a generated document."""
    doc = await db.get(GeneratedDocument, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    # Verify the caller's org owns the meeting
    meeting = await db.get(Meeting, doc.meeting_id)
    if meeting is None or meeting.organization_id != token.org:
        raise HTTPException(status_code=404, detail="Document not found")

    storage = get_storage()
    url = storage.public_url(doc.file_path) if doc.file_path else ""

    return DocumentResponse(
        id=doc.id,
        meeting_id=doc.meeting_id,
        document_type=str(doc.document_type),
        format=str(doc.format),
        status_header=doc.status_header,
        download_url=url,
    )


@router.get("/{document_id}/download")
async def download_document(
    document_id: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    """Stream the raw document file to the client."""
    doc = await db.get(GeneratedDocument, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    meeting = await db.get(Meeting, doc.meeting_id)
    if meeting is None or meeting.organization_id != token.org:
        raise HTTPException(status_code=404, detail="Document not found")

    storage = get_storage()
    local_path = storage.public_url(doc.file_path)

    media_type_map = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf",
        "json": "application/json",
        "txt": "text/plain",
    }
    media_type = media_type_map.get(str(doc.format), "application/octet-stream")
    filename = f"{doc.document_type}_{doc.meeting_id}.{doc.format}"

    return FileResponse(local_path, media_type=media_type, filename=filename)


@router.get("/meeting/{meeting_id}", response_model=list[DocumentResponse])
async def list_meeting_documents(
    meeting_id: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    """List all generated documents for a meeting."""
    meeting = await db.get(Meeting, meeting_id)
    if meeting is None or meeting.organization_id != token.org:
        raise HTTPException(status_code=404, detail="Meeting not found")

    result = await db.execute(
        select(GeneratedDocument).where(GeneratedDocument.meeting_id == meeting_id)
    )
    storage = get_storage()
    docs = result.scalars().all()

    return [
        DocumentResponse(
            id=d.id,
            meeting_id=d.meeting_id,
            document_type=str(d.document_type),
            format=str(d.format),
            status_header=d.status_header,
            download_url=storage.public_url(d.file_path) if d.file_path else "",
        )
        for d in docs
    ]
