"""Download and store a meeting recording from a provider."""
import logging
import uuid
from pathlib import Path

from app.storage import get_storage

logger = logging.getLogger("app.pipeline.recording_ingest")


def ingest_recording(
    download_url: str,
    meeting_id: str,
    access_token: str = "",
    file_type: str = "mp4",
) -> str:
    """
    Download a recording from *download_url* into the configured storage backend.

    Returns:
        Storage key (relative path) for the saved file.
    """
    import httpx

    storage = get_storage()
    key = f"recordings/{meeting_id}/{uuid.uuid4().hex}.{file_type}"

    logger.info("Ingesting recording for meeting %s", meeting_id)

    headers = {}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    with httpx.Client(follow_redirects=True, timeout=600) as client:
        with client.stream("GET", download_url, headers=headers) as resp:
            resp.raise_for_status()
            chunks: list[bytes] = []
            for chunk in resp.iter_bytes(chunk_size=8192):
                chunks.append(chunk)
            data = b"".join(chunks)

    storage.save(data, key)
    logger.info("Recording saved: %s (%d bytes)", key, len(data))
    return key


def ingest_local_file(local_path: str, meeting_id: str) -> str:
    """Copy an already-downloaded file into storage. Returns storage key."""
    src = Path(local_path)
    if not src.exists():
        raise FileNotFoundError(f"Recording not found: {local_path}")

    storage = get_storage()
    key = f"recordings/{meeting_id}/{src.name}"
    storage.save(src.read_bytes(), key)
    return key
