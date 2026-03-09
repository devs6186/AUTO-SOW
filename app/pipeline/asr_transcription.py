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
    Transcribe *audio_path* using the configured ASR backend.

    Returns:
        ASRResult with full_text and per-segment details.
    """
    if settings.use_openai_whisper_api:
        return _transcribe_openai_api(audio_path)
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


# ── OpenAI Whisper API ─────────────────────────────────────────────────────────


def _transcribe_openai_api(audio_path: str) -> ASRResult:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_api_base)
    logger.info("Transcribing %s via OpenAI Whisper API", audio_path)

    with open(audio_path, "rb") as fh:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=fh,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    segments = [
        {
            "speaker": "Speaker",
            "timestamp": _fmt_ts(seg.start),
            "text": seg.text.strip(),
        }
        for seg in (getattr(response, "segments", None) or [])
        if seg.text.strip()
    ]

    full_text = getattr(response, "text", "") or ""
    return ASRResult(segments=segments, full_text=full_text.strip(), language="en")


# ── Helpers ────────────────────────────────────────────────────────────────────


def _fmt_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
