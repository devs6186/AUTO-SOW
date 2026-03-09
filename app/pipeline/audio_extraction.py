"""Extract audio track from a video recording using ffmpeg."""
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger("app.pipeline.audio_extraction")


def extract_audio(video_path: str, output_path: str | None = None) -> str:
    """
    Extract audio from *video_path* as a 16 kHz mono WAV file.

    Returns:
        Path to the extracted WAV file.

    Raises:
        RuntimeError: If ffmpeg is not found or extraction fails.
    """
    src = Path(video_path)
    if output_path is None:
        dest = src.with_suffix(".wav")
    else:
        dest = Path(output_path)

    dest.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",                   # overwrite without prompt
        "-i", str(src),
        "-ac", "1",             # mono
        "-ar", "16000",         # 16 kHz (Whisper optimal)
        "-vn",                  # drop video stream
        "-f", "wav",
        str(dest),
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg is not installed or not on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("ffmpeg timed out during audio extraction") from exc

    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed (exit {result.returncode}): {result.stderr[-500:]}")

    logger.info("Extracted audio: %s → %s", video_path, dest)
    return str(dest)
