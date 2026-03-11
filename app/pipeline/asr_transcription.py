"""ASR transcription using local Whisper or OpenAI Whisper API."""
import logging
from dataclasses import dataclass
from pathlib import Path

from config import settings

logger = logging.getLogger("app.pipeline.asr_transcription")


@dataclass
class ASRResult:
    segments: list[dict]    # [{speaker, timestamp, text}]
    full_text: str
    language: str


def transcribe(audio_path: str) -> ASRResult:
    """
    Transcribe *audio_path* using the configured ASR backend (local).

    Returns:
        ASRResult with full_text and per-segment details.
    """
    return _transcribe_local(audio_path)


# ── Local Whisper ──────────────────────────────────────────────────────────────


def _transcribe_local(audio_path: str) -> ASRResult:
    try:
        import whisper  # type: ignore[import]
    except ImportError as exc:
        raise RuntimeError(
            "openai-whisper is not installed. Run: pip install openai-whisper"
        ) from exc

    logger.info("Loading Whisper model '%s' on %s", settings.whisper_model, settings.whisper_device)
    model = whisper.load_model(settings.whisper_model, device=settings.whisper_device)

    logger.info("Transcribing %s with local Whisper", audio_path)
    result = model.transcribe(audio_path, verbose=False)

    segments = [
        {
            "speaker": "Speaker",           # Whisper base does not do diarisation
            "timestamp": _fmt_ts(seg["start"]),
            "text": seg["text"].strip(),
        }
        for seg in result.get("segments", [])
        if seg.get("text", "").strip()
    ]

    return ASRResult(
        segments=segments,
        full_text=result.get("text", "").strip(),
        language=result.get("language", "en"),
    )


# ── Helpers ────────────────────────────────────────────────────────────────────


def _fmt_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
