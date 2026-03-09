"""Business logic for meeting CRUD operations."""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Meeting, MeetingStatus, Organization, TemplateSet

logger = logging.getLogger("app.services.meeting")


class MeetingService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        org_id: str,
        title: str,
        provider_type: str | None = None,
        provider_meeting_id: str | None = None,
        template_set_id: str | None = None,
    ) -> Meeting:
        meeting = Meeting(
            organization_id=org_id,
            title=title,
            provider_type=provider_type,
            provider_meeting_id=provider_meeting_id,
            template_set_id=template_set_id,
            status=MeetingStatus.scheduled,
        )
        self._db.add(meeting)
        await self._db.flush()
        await self._db.refresh(meeting)
        logger.info("Created meeting %s for org %s", meeting.id, org_id)
        return meeting

    async def get(self, meeting_id: str, org_id: str) -> Meeting | None:
        result = await self._db.execute(
            select(Meeting).where(
                Meeting.id == meeting_id,
                Meeting.organization_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(
        self, org_id: str, limit: int = 50, offset: int = 0
    ) -> list[Meeting]:
        result = await self._db.execute(
            select(Meeting)
            .where(Meeting.organization_id == org_id)
            .order_by(Meeting.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update_status(
        self,
        meeting: Meeting,
        status: MeetingStatus,
        error_message: str | None = None,
    ) -> Meeting:
        meeting.status = status
        if error_message is not None:
            meeting.error_message = error_message
        await self._db.flush()
        logger.info("Meeting %s → %s", meeting.id, status.value)
        return meeting

    async def set_recording_path(self, meeting: Meeting, path: str) -> None:
        meeting.recording_path = path
        await self._db.flush()

    async def set_transcript(self, meeting: Meeting, transcript: str) -> None:
        meeting.asr_transcript = transcript
        await self._db.flush()

    async def set_ocr_results(self, meeting: Meeting, ocr_texts: list[str]) -> None:
        meeting.ocr_results = ocr_texts
        await self._db.flush()

    async def find_by_provider_id(
        self, provider_meeting_id: str, provider_type: str
    ) -> Meeting | None:
        result = await self._db.execute(
            select(Meeting).where(
                Meeting.provider_meeting_id == provider_meeting_id,
                Meeting.provider_type == provider_type,
            )
        )
        return result.scalar_one_or_none()
