"""Meeting management endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.database.models import MeetingStatus
from app.services.meeting_service import MeetingService
from app.utils.security import TokenData, get_current_token, require_role

logger = logging.getLogger("app.routers.meetings")
router = APIRouter(prefix="/meetings", tags=["meetings"])


# ── Request / Response schemas ─────────────────────────────────────────────────


class CreateMeetingRequest(BaseModel):
    title: str
    provider_type: str | None = None
    provider_meeting_id: str | None = None
    template_set_id: str | None = None


class MeetingResponse(BaseModel):
    id: str
    title: str | None
    status: str
    provider_type: str | None
    recording_path: str | None
    error_message: str | None

    class Config:
        from_attributes = True


class GenerateRequest(BaseModel):
    approved_for_client: bool = False


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def create_meeting(
    body: CreateMeetingRequest,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    svc = MeetingService(db)
    meeting = await svc.create(
        org_id=token.org,
        title=body.title,
        provider_type=body.provider_type,
        provider_meeting_id=body.provider_meeting_id,
        template_set_id=body.template_set_id,
    )
    return MeetingResponse(
        id=meeting.id,
        title=meeting.title,
        status=meeting.status.value,
        provider_type=str(meeting.provider_type) if meeting.provider_type else None,
        recording_path=meeting.recording_path,
        error_message=meeting.error_message,
    )


@router.get("", response_model=list[MeetingResponse])
async def list_meetings(
    limit: int = 50,
    offset: int = 0,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    svc = MeetingService(db)
    meetings = await svc.list_for_org(token.org, limit=limit, offset=offset)
    return [
        MeetingResponse(
            id=m.id,
            title=m.title,
            status=m.status.value,
            provider_type=str(m.provider_type) if m.provider_type else None,
            recording_path=m.recording_path,
            error_message=m.error_message,
        )
        for m in meetings
    ]


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(
    meeting_id: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    svc = MeetingService(db)
    meeting = await svc.get(meeting_id, token.org)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingResponse(
        id=meeting.id,
        title=meeting.title,
        status=meeting.status.value,
        provider_type=str(meeting.provider_type) if meeting.provider_type else None,
        recording_path=meeting.recording_path,
        error_message=meeting.error_message,
    )


@router.post("/{meeting_id}/generate", status_code=202)
async def trigger_generate(
    meeting_id: str,
    body: GenerateRequest,
    token: TokenData = Depends(
        require_role("admin", "project_manager")
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger document generation for a meeting that already has a transcript.
    If a recording_path is set, runs the full pipeline first.
    """
    svc = MeetingService(db)
    meeting = await svc.get(meeting_id, token.org)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")

    from app.workers.tasks import generate_documents, process_recording

    if meeting.recording_path:
        task = process_recording.delay(meeting_id)
    else:
        task = generate_documents.delay(meeting_id, body.approved_for_client)

    return {"status": "queued", "task_id": task.id, "meeting_id": meeting_id}
