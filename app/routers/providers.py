"""Provider connection and webhook endpoints."""
from __future__ import annotations

import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.provider_service import ProviderService
from app.utils.security import TokenData, get_current_token

logger = logging.getLogger("app.routers.providers")
router = APIRouter(prefix="/providers", tags=["providers"])

_VALID_PROVIDERS = {"zoom", "teams", "google_meet"}


class ConnectResponse(BaseModel):
    oauth_url: str
    state: str


class ConnectionResponse(BaseModel):
    id: str
    provider_type: str
    is_active: bool
    provider_user_id: str | None


# ── OAuth flow ─────────────────────────────────────────────────────────────────


@router.post("/connect/{provider_type}", response_model=ConnectResponse)
async def connect_provider(
    provider_type: str,
    token: TokenData = Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    """Return the OAuth authorisation URL for the given provider."""
    if provider_type not in _VALID_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider_type}")

    state = secrets.token_urlsafe(16)
    svc = ProviderService(db)
    url = await svc.get_oauth_url(provider_type, state)
    return ConnectResponse(oauth_url=url, state=state)


@router.get("/{provider_type}/callback")
async def provider_callback(
    provider_type: str,
    code: str,
    state: str = "",
    user_id: str = "",        # pass as query param in tests; normally from session
    db: AsyncSession = Depends(get_db),
):
    """Handle OAuth callback from provider. Exchange code for tokens."""
    if provider_type not in _VALID_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider_type}")
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required in callback")

    svc = ProviderService(db)
    conn = await svc.handle_callback(provider_type, code, user_id)
    return ConnectionResponse(
        id=conn.id,
        provider_type=str(conn.provider_type),
        is_active=conn.is_active,
        provider_user_id=conn.provider_user_id,
    )


# ── Webhook receiver ───────────────────────────────────────────────────────────


@router.post("/webhook/{provider_type}", status_code=202)
async def provider_webhook(
    provider_type: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Receive and process inbound webhooks from meeting providers.

    On 'meeting.ended' / 'recording.ready':
      → enqueue download_recording Celery task
    """
    if provider_type not in _VALID_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider_type}")

    body_bytes = await request.body()
    headers = dict(request.headers)

    from app.services.provider_service import get_provider

    provider = get_provider(provider_type)

    # Verify signature
    if not provider.verify_webhook(headers, body_bytes):
        raise HTTPException(status_code=401, detail="Webhook signature verification failed")

    body_json = await request.json()
    event = provider.parse_webhook(body_json)
    logger.info("Webhook: provider=%s event=%s meeting=%s", provider_type, event.event_type, event.provider_meeting_id)

    # On meeting ended or recording ready → kick off download
    if event.event_type in (
        "meeting.ended",
        "recording.completed",
        "google.workspace.meet.conference.v2.ended",
        "google.workspace.meet.recording.v2.fileGenerated",
    ):
        from app.database.models import Meeting, MeetingStatus
        from app.services.meeting_service import MeetingService
        from app.workers.tasks import download_recording

        mtg_svc = MeetingService(db)
        meeting = await mtg_svc.find_by_provider_id(event.provider_meeting_id, provider_type)

        if meeting is None:
            # Auto-create meeting record
            meeting = await mtg_svc.create(
                org_id="",       # resolved via provider_user_id lookup in production
                title=event.title or f"Meeting {event.provider_meeting_id}",
                provider_type=provider_type,
                provider_meeting_id=event.provider_meeting_id,
            )

        # For demo: use first recording URL if available in payload
        download_url = (
            event.raw_payload.get("payload", {})
            .get("object", {})
            .get("recording_files", [{}])[0]
            .get("download_url", "")
            if provider_type == "zoom"
            else ""
        )

        if download_url:
            download_recording.delay(
                meeting_id=str(meeting.id),
                provider_type=provider_type,
                download_url=download_url,
                access_token="",
            )

    return {"status": "accepted"}
