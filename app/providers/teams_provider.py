"""Microsoft Teams meeting provider implementation."""
import logging
from typing import Any

import httpx

from app.providers.base_provider import (
    BaseProvider,
    MeetingEvent,
    RecordingInfo,
    TranscriptSegment,
)
from config import settings

logger = logging.getLogger("app.providers.teams")

_MS_AUTH_BASE = "https://login.microsoftonline.com"
_GRAPH_API = "https://graph.microsoft.com/v1.0"


class TeamsProvider(BaseProvider):
    """Microsoft Teams OAuth + Graph API integration."""

    # ── OAuth ──────────────────────────────────────────────────────────────────

    async def get_oauth_url(self, state: str) -> str:
        scopes = "OnlineMeetings.Read OnlineMeetings.ReadWrite offline_access"
        return (
            f"{_MS_AUTH_BASE}/{settings.teams_tenant_id}/oauth2/v2.0/authorize"
            f"?client_id={settings.teams_client_id}"
            f"&response_type=code"
            f"&redirect_uri={settings.teams_redirect_uri}"
            f"&scope={scopes}"
            f"&state={state}"
        )

    async def exchange_code(self, code: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{_MS_AUTH_BASE}/{settings.teams_tenant_id}/oauth2/v2.0/token",
                data={
                    "client_id": settings.teams_client_id,
                    "client_secret": settings.teams_client_secret,
                    "code": code,
                    "redirect_uri": settings.teams_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{_MS_AUTH_BASE}/{settings.teams_tenant_id}/oauth2/v2.0/token",
                data={
                    "client_id": settings.teams_client_id,
                    "client_secret": settings.teams_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            return resp.json()

    # ── Webhooks ───────────────────────────────────────────────────────────────

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> bool:
        # Teams sends a clientState in the subscription; validate here
        return True  # Implement HMAC/clientState validation per subscription

    def parse_webhook(self, body: dict[str, Any]) -> MeetingEvent:
        value = (body.get("value") or [{}])[0]
        resource_data = value.get("resourceData", {})
        return MeetingEvent(
            provider="teams",
            event_type=value.get("changeType", ""),
            provider_meeting_id=resource_data.get("id", ""),
            raw_payload=body,
        )

    # ── Recordings ─────────────────────────────────────────────────────────────

    async def list_recordings(
        self, access_token: str, provider_meeting_id: str
    ) -> list[RecordingInfo]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_GRAPH_API}/me/onlineMeetings/{provider_meeting_id}/recordings",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code in (404, 403):
                return []
            resp.raise_for_status()
            data = resp.json()
        return [
            RecordingInfo(
                provider="teams",
                provider_meeting_id=provider_meeting_id,
                download_url=r.get("content", ""),
                file_type="mp4",
            )
            for r in data.get("value", [])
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
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_GRAPH_API}/me/onlineMeetings/{provider_meeting_id}/transcripts",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code in (404, 403):
                return []
            resp.raise_for_status()
            transcripts = resp.json().get("value", [])
            if not transcripts:
                return []
            # Fetch the first transcript content
            tid = transcripts[0]["id"]
            content_resp = await client.get(
                f"{_GRAPH_API}/me/onlineMeetings/{provider_meeting_id}/transcripts/{tid}/content?$format=text/vtt",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if content_resp.status_code != 200:
                return []
            return _parse_vtt(content_resp.text)

    # ── Subscription ───────────────────────────────────────────────────────────

    async def create_meeting_subscription(self, access_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{_GRAPH_API}/subscriptions",
                headers={"Authorization": f"Bearer {access_token}"},
                json={
                    "changeType": "created,updated",
                    "notificationUrl": "https://your-domain/providers/webhook",
                    "resource": "/me/onlineMeetings",
                    "expirationDateTime": "2099-01-01T00:00:00Z",
                    "clientState": "autosow-secret",
                },
            )
            resp.raise_for_status()
            return resp.json()


def _parse_vtt(vtt_text: str) -> list[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    lines = vtt_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "-->" in line:
            timestamp = line.split("-->")[0].strip()
            i += 1
            if i < len(lines):
                content = lines[i].strip()
                speaker, text = (content.split(":", 1) if ":" in content else ("Unknown", content))
                if text.strip():
                    segments.append(TranscriptSegment(speaker.strip(), timestamp, text.strip()))
        i += 1
    return segments
