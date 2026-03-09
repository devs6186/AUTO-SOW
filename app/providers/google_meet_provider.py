"""Google Meet meeting provider implementation."""
import logging
from typing import Any
from urllib.parse import urlencode

import httpx

from app.providers.base_provider import (
    BaseProvider,
    MeetingEvent,
    RecordingInfo,
    TranscriptSegment,
)
from config import settings

logger = logging.getLogger("app.providers.google_meet")

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_MEET_API = "https://meet.googleapis.com/v2"
_DRIVE_API = "https://www.googleapis.com/drive/v3"


class GoogleMeetProvider(BaseProvider):
    """Google Meet OAuth + Workspace Events + Drive recording integration."""

    # ── OAuth ──────────────────────────────────────────────────────────────────

    async def get_oauth_url(self, state: str) -> str:
        scopes = " ".join([
            "https://www.googleapis.com/auth/meetings.space.readonly",
            "https://www.googleapis.com/auth/drive.readonly",
            "openid",
            "email",
        ])
        params = {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": scopes,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return f"{_GOOGLE_AUTH_URL}?{urlencode(params)}"

    async def exchange_code(self, code: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                _GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                _GOOGLE_TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            return resp.json()

    # ── Webhooks (Google Workspace Events) ─────────────────────────────────────

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> bool:
        # Google Workspace Events uses token-based validation
        return True  # Implement per-subscription token check

    def parse_webhook(self, body: dict[str, Any]) -> MeetingEvent:
        resource_name = body.get("resourceName", "")
        event_type = body.get("eventType", "")
        meeting_id = resource_name.split("/")[-1] if "/" in resource_name else resource_name
        return MeetingEvent(
            provider="google_meet",
            event_type=event_type,
            provider_meeting_id=meeting_id,
            raw_payload=body,
        )

    # ── Recordings (Google Drive) ──────────────────────────────────────────────

    async def list_recordings(
        self, access_token: str, provider_meeting_id: str
    ) -> list[RecordingInfo]:
        """Search Drive for recordings associated with this meeting space."""
        query = f"name contains '{provider_meeting_id}' and mimeType='video/mp4'"
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_DRIVE_API}/files",
                params={"q": query, "fields": "files(id,name,size,webContentLink)"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code != 200:
                return []
            files = resp.json().get("files", [])
        return [
            RecordingInfo(
                provider="google_meet",
                provider_meeting_id=provider_meeting_id,
                download_url=f.get("webContentLink", ""),
                file_type="mp4",
                size_bytes=int(f.get("size", 0)),
            )
            for f in files
        ]

    async def download_recording(
        self, access_token: str, recording: RecordingInfo, dest_path: str
    ) -> str:
        async with httpx.AsyncClient(follow_redirects=True, timeout=300) as client:
            async with client.stream(
                "GET",
                recording.download_url,
                headers={"Authorization": f"Bearer {access_token}"},
            ) as resp:
                resp.raise_for_status()
                with open(dest_path, "wb") as fh:
                    async for chunk in resp.aiter_bytes(chunk_size=8192):
                        fh.write(chunk)
        return dest_path

    # ── Native transcript ──────────────────────────────────────────────────────

    async def get_native_transcript(
        self, access_token: str, provider_meeting_id: str
    ) -> list[TranscriptSegment]:
        """Google Meet transcript API (Workspace Business/Enterprise)."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_MEET_API}/conferenceRecords/{provider_meeting_id}/transcripts",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code != 200:
                return []
            transcripts = resp.json().get("transcripts", [])
            if not transcripts:
                return []
            # Fetch entries for the first transcript
            tid = transcripts[0]["name"]
            entries_resp = await client.get(
                f"{_MEET_API}/{tid}/entries",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if entries_resp.status_code != 200:
                return []
            return [
                TranscriptSegment(
                    speaker=e.get("participant", {}).get("displayName", "Unknown"),
                    timestamp=e.get("startTime", ""),
                    text=e.get("text", ""),
                )
                for e in entries_resp.json().get("transcriptEntries", [])
                if e.get("text")
            ]

    # ── Subscription ───────────────────────────────────────────────────────────

    async def create_meeting_subscription(self, access_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://workspaceevents.googleapis.com/v1/subscriptions",
                headers={"Authorization": f"Bearer {access_token}"},
                json={
                    "targetResource": "//meet.googleapis.com/spaces/-",
                    "eventTypes": [
                        "google.workspace.meet.conference.v2.started",
                        "google.workspace.meet.conference.v2.ended",
                        "google.workspace.meet.recording.v2.fileGenerated",
                        "google.workspace.meet.transcript.v2.fileGenerated",
                    ],
                    "notificationEndpoint": {"pubsubTopic": "projects/YOUR_PROJECT/topics/autosow"},
                    "payloadOptions": {"includeResource": True},
                },
            )
            resp.raise_for_status()
            return resp.json()
