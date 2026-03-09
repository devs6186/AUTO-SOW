"""Provider connection management service."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import ProviderConnection, ProviderType, User
from app.providers.base_provider import BaseProvider
from app.providers.zoom_provider import ZoomProvider
from app.providers.teams_provider import TeamsProvider
from app.providers.google_meet_provider import GoogleMeetProvider

logger = logging.getLogger("app.services.provider")

_PROVIDER_MAP: dict[str, type[BaseProvider]] = {
    "zoom": ZoomProvider,
    "teams": TeamsProvider,
    "google_meet": GoogleMeetProvider,
}


def get_provider(provider_type: str) -> BaseProvider:
    cls = _PROVIDER_MAP.get(provider_type)
    if cls is None:
        raise ValueError(f"Unknown provider: {provider_type!r}")
    return cls()


class ProviderService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_oauth_url(self, provider_type: str, state: str) -> str:
        provider = get_provider(provider_type)
        return await provider.get_oauth_url(state)

    async def handle_callback(
        self,
        provider_type: str,
        code: str,
        user_id: str,
    ) -> ProviderConnection:
        provider = get_provider(provider_type)
        tokens = await provider.exchange_code(code)

        existing = await self._get_connection(user_id, provider_type)
        if existing:
            existing.access_token = tokens.get("access_token", "")
            existing.refresh_token = tokens.get("refresh_token", "")
            existing.is_active = True
            await self._db.flush()
            return existing

        conn = ProviderConnection(
            user_id=user_id,
            provider_type=provider_type,
            access_token=tokens.get("access_token", ""),
            refresh_token=tokens.get("refresh_token", ""),
        )
        self._db.add(conn)
        await self._db.flush()
        logger.info("Created provider connection: user=%s provider=%s", user_id, provider_type)
        return conn

    async def get_active_connection(
        self, user_id: str, provider_type: str
    ) -> ProviderConnection | None:
        conn = await self._get_connection(user_id, provider_type)
        if conn and not conn.is_active:
            return None
        return conn

    async def refresh_token_if_needed(
        self, connection: ProviderConnection
    ) -> ProviderConnection:
        if connection.token_expires_at and connection.token_expires_at <= datetime.now(timezone.utc):
            provider = get_provider(connection.provider_type)
            tokens = await provider.refresh_access_token(connection.refresh_token or "")
            connection.access_token = tokens.get("access_token", "")
            if "refresh_token" in tokens:
                connection.refresh_token = tokens["refresh_token"]
            await self._db.flush()
        return connection

    async def _get_connection(
        self, user_id: str, provider_type: str
    ) -> ProviderConnection | None:
        result = await self._db.execute(
            select(ProviderConnection).where(
                ProviderConnection.user_id == user_id,
                ProviderConnection.provider_type == provider_type,
            )
        )
        return result.scalar_one_or_none()
