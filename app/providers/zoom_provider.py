"""Zoom meeting provider implementation."""
import hashlib
import hmac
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

logger = logging.getLogger("app.providers.zoom")

_ZOOM_AUTH_URL = "https://zoom.us/oauth/authorize"
_ZOOM_TOKEN_URL = "https://zoom.us/oauth/token"
_ZOOM_API_BASE = "https://api.zoom.us/v2"


class ZoomProvider(BaseProvider):
    """Zoom OAuth + Webhook + Recording + Transcript integration."""

    # ── OAuth ──────────────────────────────────────────────────────────────────

    async def get_oauth_url(self, state: str) -> str:
        return (
            f"{_ZOOM_AUTH_URL}"
            f"?response_type=code"
            f"&client_id={settings.zoom_client_id}"
            f"&redirect_uri={settings.zoom_redirect_uri}"
            f"&state={state}"
        )

    async def exchange_code(self, code: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                _ZOOM_TOKEN_URL,
                params={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.zoom_redirect_uri,
                },
                auth=(settings.zoom_client_id, settings.zoom_client_secret),
            )
            resp.raise_for_status()
            return resp.json()

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                _ZOOM_TOKEN_URL,
                params={"grant_type": "refresh_token", "refresh_token": refresh_token},
                auth=(settings.zoom_client_id, settings.zoom_client_secret),
            )
            resp.raise_for_status()
            return resp.json()

    # ── Webhooks ───────────────────────────────────────────────────────────────

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> bool:
        token = headers.get("authorization", "")
        if settings.zoom_verification_token:
            return token == settings.zoom_verification_token
        # Signature-based verification (Zoom v2)
        ts = headers.get("x-zm-request-timestamp", "")
        sig = headers.get("x-zm-signature", "")
        message = f"v0:{ts}:{body.decode()}"
        expected = "v0=" + hmac.new(
            settings.zoom_client_secret.encode(), message.encode(), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(sig, expected)

    def parse_webhook(self, body: dict[str, Any]) -> MeetingEvent:
        event_type = body.get("event", "")
        payload = body.get("payload", {})
        obj = payload.get("object", {})
        return MeetingEvent(
            provider="zoom",
            event_type=event_type,
            provider_meeting_id=str(obj.get("id", "")),
            host_email=obj.get("host_email", ""),
            title=obj.get("topic", ""),
            raw_payload=body,
        )

    # ── Recordings ─────────────────────────────────────────────────────────────

    async def list_recordings(
        self, access_token: str, provider_meeting_id: str
    ) -> list[RecordingInfo]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_ZOOM_API_BASE}/meetings/{provider_meeting_id}/recordings",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            data = resp.json()
        results: list[RecordingInfo] = []
        for f in data.get("recording_files", []):
            if f.get("file_type") in ("MP4", "M4A", "TRANSCRIPT"):
                results.append(
                    RecordingInfo(
                        provider="zoom",
                        provider_meeting_id=provider_meeting_id,
                        download_url=f.get("download_url", ""),
                        file_type=f.get("file_type", "").lower(),
                        duration_seconds=data.get("duration", 0),
                        size_bytes=f.get("file_size", 0),
                        password=data.get("password", ""),
                        native_transcript_url=(
                            f.get("download_url", "") if f.get("file_type") == "TRANSCRIPT" else ""
                        ),
                    )
                )
        return results

    async def download_recording(
        self, access_token: str, recording: RecordingInfo, dest_path: str
    ) -> str:
        url = recording.download_url
        if recording.password:
            url = f"{url}?access_token={access_token}"
        async with httpx.AsyncClient(follow_redirects=True, timeout=300) as client:
            async with client.stream(
                "GET", url, headers={"Authorization": f"Bearer {access_token}"}
            ) as resp:
                resp.raise_for_status()
                with open(dest_path, "wb") as fh:
                    async for chunk in resp.aiter_bytes(chunk_size=8192):
                        fh.write(chunk)
        logger.info("Downloaded Zoom recording to %s", dest_path)
        return dest_path

    # ── Native transcript ──────────────────────────────────────────────────────

    async def get_native_transcript(
        self, access_token: str, provider_meeting_id: str
    ) -> list[TranscriptSegment]:
        recordings = await self.list_recordings(access_token, provider_meeting_id)
        vtt_url = next(
            (r.native_transcript_url for r in recordings if r.file_type == "transcript"),
            None,
        )
        if not vtt_url:
            return []
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                vtt_url, headers={"Authorization": f"Bearer {access_token}"}
            )
            resp.raise_for_status()
            return _parse_vtt(resp.text)

    # ── Subscription ───────────────────────────────────────────────────────────

    async def create_meeting_subscription(self, access_token: str) -> dict[str, Any]:
        logger.info("Zoom uses app-level webhook subscriptions configured in Zoom Marketplace.")
        return {"provider": "zoom", "status": "webhook_configured_in_marketplace"}


# ── VTT parser ─────────────────────────────────────────────────────────────────


def _parse_vtt(vtt_text: str) -> list[TranscriptSegment]:
    """Parse WebVTT into TranscriptSegment list."""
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
                # Speaker detection: "John: text"
                if ":" in content:
                    speaker, text = content.split(":", 1)
                else:
                    speaker, text = "Unknown", content
                if text.strip():
                    segments.append(
                        TranscriptSegment(
                            speaker=speaker.strip(),
                            timestamp=timestamp,
                            text=text.strip(),
                        )
                    )
        i += 1
    return segments
