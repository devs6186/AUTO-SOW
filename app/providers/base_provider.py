"""Abstract base class for all meeting providers."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class MeetingEvent:
    """Normalised payload emitted from any provider webhook."""

    provider: str                   # zoom | teams | google_meet
    event_type: str                 # meeting.started | meeting.ended | recording.ready
    provider_meeting_id: str
    host_email: str = ""
    title: str = ""
    started_at: datetime | None = None
    ended_at: datetime | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class RecordingInfo:
    """Metadata about a finished recording."""

    provider: str
    provider_meeting_id: str
    download_url: str
    file_type: str = "mp4"          # mp4 | m4a | vtt …
    duration_seconds: int = 0
    size_bytes: int = 0
    password: str = ""
    native_transcript_url: str = ""


@dataclass
class TranscriptSegment:
    """A single timestamped transcript utterance."""

    speaker: str
    timestamp: str      # HH:MM:SS format
    text: str


class BaseProvider(ABC):
    """Provider-agnostic meeting integration interface."""

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    @abstractmethod
    async def get_oauth_url(self, state: str) -> str:
        """Return the OAuth authorisation URL the user must visit."""

    @abstractmethod
    async def exchange_code(self, code: str) -> dict[str, Any]:
        """Exchange an authorisation code for access + refresh tokens."""

    @abstractmethod
    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        """Refresh an expired access token."""

    # ── Webhooks ───────────────────────────────────────────────────────────────

    @abstractmethod
    def verify_webhook(self, headers: dict[str, str], body: bytes) -> bool:
        """Verify the webhook signature/token.  Raise on failure."""

    @abstractmethod
    def parse_webhook(self, body: dict[str, Any]) -> MeetingEvent:
        """Convert a raw webhook payload into a normalised MeetingEvent."""

    # ── Recording retrieval ────────────────────────────────────────────────────

    @abstractmethod
    async def list_recordings(
        self, access_token: str, provider_meeting_id: str
    ) -> list[RecordingInfo]:
        """Return all available recordings for a meeting."""

    @abstractmethod
    async def download_recording(
        self, access_token: str, recording: RecordingInfo, dest_path: str
    ) -> str:
        """Download *recording* to *dest_path*; return the local path."""

    # ── Native transcript ──────────────────────────────────────────────────────

    @abstractmethod
    async def get_native_transcript(
        self, access_token: str, provider_meeting_id: str
    ) -> list[TranscriptSegment]:
        """Return the provider's native transcript (may be empty list)."""

    # ── Subscription management ────────────────────────────────────────────────

    @abstractmethod
    async def create_meeting_subscription(self, access_token: str) -> dict[str, Any]:
        """Subscribe to meeting events via the provider's event API."""
