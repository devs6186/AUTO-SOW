"""Normalise and clean raw ASR transcript into a single string."""
import re
import logging
from dataclasses import dataclass

logger = logging.getLogger("app.pipeline.transcript_cleaning")


@dataclass
class CleanedTranscript:
    full_text: str
    speaker_turns: list[dict]   # [{speaker, timestamp, text}]


def clean_transcript(segments: list[dict]) -> CleanedTranscript:
    """
    Normalise ASR segments into a readable transcript.

    Each segment is: {"speaker": str, "timestamp": str, "text": str}
    """
    cleaned_turns: list[dict] = []

    for seg in segments:
        text = _clean_text(seg.get("text", ""))
        if not text:
            continue
        cleaned_turns.append(
            {
                "speaker": seg.get("speaker", "Speaker").strip(),
                "timestamp": seg.get("timestamp", ""),
                "text": text,
            }
        )

    # Merge consecutive turns from the same speaker
    merged = _merge_consecutive(cleaned_turns)

    # Build the full text
    lines = [f"[{t['timestamp']}] {t['speaker']}: {t['text']}" for t in merged]
    full_text = "\n".join(lines)

    logger.info("Cleaned transcript: %d turns, %d chars", len(merged), len(full_text))
    return CleanedTranscript(full_text=full_text, speaker_turns=merged)


def _clean_text(text: str) -> str:
    """Remove filler artifacts from ASR output."""
    # Remove repeated punctuation
    text = re.sub(r"[.]{3,}", "...", text)
    # Remove Whisper artifacts like "[BLANK_AUDIO]", "(music)", etc.
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\([^)]*\)", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _merge_consecutive(turns: list[dict]) -> list[dict]:
    """Merge back-to-back turns from the same speaker."""
    if not turns:
        return []
    merged = [dict(turns[0])]
    for turn in turns[1:]:
        if turn["speaker"] == merged[-1]["speaker"]:
            merged[-1]["text"] += " " + turn["text"]
        else:
            merged.append(dict(turn))
    return merged
