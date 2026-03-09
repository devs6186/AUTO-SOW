"""Tests for the provider abstraction layer."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestZoomProvider:
    def test_parse_webhook_meeting_ended(self):
        from app.providers.zoom_provider import ZoomProvider

        provider = ZoomProvider()
        payload = {
            "event": "meeting.ended",
            "payload": {
                "object": {
                    "id": "12345",
                    "host_email": "host@example.com",
                    "topic": "Q1 Planning",
                }
            },
        }
        event = provider.parse_webhook(payload)
        assert event.provider == "zoom"
        assert event.event_type == "meeting.ended"
        assert event.provider_meeting_id == "12345"
        assert event.host_email == "host@example.com"
        assert event.title == "Q1 Planning"

    def test_verify_webhook_with_token(self):
        from app.providers.zoom_provider import ZoomProvider

        with patch("app.providers.zoom_provider.settings") as mock_settings:
            mock_settings.zoom_verification_token = "secret-token"
            provider = ZoomProvider()
            assert provider.verify_webhook({"authorization": "secret-token"}, b"body")
            assert not provider.verify_webhook({"authorization": "wrong-token"}, b"body")

    @pytest.mark.asyncio
    async def test_get_oauth_url(self):
        from app.providers.zoom_provider import ZoomProvider

        with patch("app.providers.zoom_provider.settings") as mock_settings:
            mock_settings.zoom_client_id = "client123"
            mock_settings.zoom_redirect_uri = "http://localhost/cb"
            provider = ZoomProvider()
            url = await provider.get_oauth_url("state-abc")
            assert "client123" in url
            assert "state-abc" in url


class TestTeamsProvider:
    def test_parse_webhook(self):
        from app.providers.teams_provider import TeamsProvider

        provider = TeamsProvider()
        payload = {
            "value": [
                {
                    "changeType": "created",
                    "resourceData": {"id": "teams-meeting-001"},
                }
            ]
        }
        event = provider.parse_webhook(payload)
        assert event.provider == "teams"
        assert event.provider_meeting_id == "teams-meeting-001"


class TestGoogleMeetProvider:
    def test_parse_webhook(self):
        from app.providers.google_meet_provider import GoogleMeetProvider

        provider = GoogleMeetProvider()
        payload = {
            "resourceName": "conferenceRecords/abc-123",
            "eventType": "google.workspace.meet.conference.v2.ended",
        }
        event = provider.parse_webhook(payload)
        assert event.provider == "google_meet"
        assert event.provider_meeting_id == "abc-123"


class TestVTTParsing:
    def test_parse_vtt_with_speaker(self):
        from app.providers.zoom_provider import _parse_vtt

        vtt = """WEBVTT

1
00:00:01.000 --> 00:00:05.000
Alice: Hello team, welcome to the meeting.

2
00:00:06.000 --> 00:00:10.000
Bob: Thanks Alice, glad to be here.
"""
        segments = _parse_vtt(vtt)
        assert len(segments) == 2
        assert segments[0].speaker == "Alice"
        assert "Hello team" in segments[0].text
        assert segments[1].speaker == "Bob"

    def test_parse_vtt_no_speaker(self):
        from app.providers.zoom_provider import _parse_vtt

        vtt = """WEBVTT

1
00:00:01.000 --> 00:00:03.000
Some text without a speaker label.
"""
        segments = _parse_vtt(vtt)
        assert len(segments) == 1
        assert segments[0].speaker == "Unknown"
