"""
Pipeline orchestrator — drives the full recording→document flow.

Flow:
  recording path
      ↓
  audio extraction (ffmpeg)
      ↓
  ASR transcription (Whisper)
      ↓
  slide frame extraction (OpenCV)
      ↓
  OCR (Tesseract)
      ↓
  transcript cleaning
      ↓
  agent generation (existing Phase-1 agent)
"""
import logging
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.pipeline.audio_extraction import extract_audio
from app.pipeline.asr_transcription import transcribe
from app.pipeline.frame_extraction import extract_frames
from app.pipeline.slide_detection import detect_slide_frames
from app.pipeline.ocr_processing import ocr_frames
from app.pipeline.transcript_cleaning import clean_transcript
from app.utils.metrics import record_latency, increment, ASR_LATENCY, OCR_LATENCY, LLM_LATENCY

logger = logging.getLogger("app.pipeline.orchestrator")


@dataclass
class PipelineResult:
    full_transcript: str
    ocr_texts: list[str]
    speaker_turns: list[dict]
    frame_paths: list[str]
    asr_latency_ms: float = 0.0
    ocr_latency_ms: float = 0.0
    frames_extracted: int = 0
    errors: list[str] = field(default_factory=list)


class PipelineOrchestrator:
    """Stateless orchestrator; call `.run()` for each meeting."""

    def run(
        self,
        recording_path: str,
        native_transcript: str | None = None,
        use_slide_detection: bool = True,
    ) -> PipelineResult:
        """
        Process *recording_path* through the full pipeline.

        Args:
            recording_path: Local path to the video/audio file.
            native_transcript: Provider-supplied transcript text (skips ASR if given).
            use_slide_detection: If True uses scene-change detection; else uniform sampling.

        Returns:
            PipelineResult ready to pass to the agent.
        """
        errors: list[str] = []
        frame_paths: list[str] = []
        ocr_texts: list[str] = []
        asr_latency_ms = 0.0
        ocr_latency_ms = 0.0
        full_transcript = ""
        speaker_turns: list[dict] = []

        with tempfile.TemporaryDirectory() as tmp:
            # ── Step 1: Audio extraction ───────────────────────────────────────
            audio_path = str(Path(tmp) / "audio.wav")
            try:
                extract_audio(recording_path, audio_path)
            except Exception as exc:
                logger.error("Audio extraction failed: %s", exc)
                errors.append(f"audio_extraction: {exc}")

            # ── Step 2: ASR ────────────────────────────────────────────────────
            if native_transcript:
                full_transcript = native_transcript
                logger.info("Using native transcript (%d chars)", len(full_transcript))
            elif Path(audio_path).exists():
                t0 = time.monotonic()
                try:
                    asr_result = transcribe(audio_path)
                    cleaned = clean_transcript(asr_result.segments)
                    full_transcript = cleaned.full_text
                    speaker_turns = cleaned.speaker_turns
                except Exception as exc:
                    logger.error("ASR failed: %s", exc)
                    errors.append(f"asr: {exc}")
                finally:
                    asr_latency_ms = (time.monotonic() - t0) * 1000
                    record_latency(ASR_LATENCY, asr_latency_ms)

            # ── Step 3: Frame extraction ───────────────────────────────────────
            frames_dir = str(Path(tmp) / "frames")
            try:
                if use_slide_detection:
                    frame_paths = detect_slide_frames(recording_path, frames_dir)
                else:
                    frame_paths = extract_frames(recording_path, frames_dir)
            except Exception as exc:
                logger.warning("Frame extraction failed (non-fatal): %s", exc)
                errors.append(f"frame_extraction: {exc}")

            # ── Step 4: OCR ────────────────────────────────────────────────────
            if frame_paths:
                t0 = time.monotonic()
                try:
                    ocr_texts = ocr_frames(frame_paths)
                except Exception as exc:
                    logger.warning("OCR failed (non-fatal): %s", exc)
                    errors.append(f"ocr: {exc}")
                finally:
                    ocr_latency_ms = (time.monotonic() - t0) * 1000
                    record_latency(OCR_LATENCY, ocr_latency_ms)

        return PipelineResult(
            full_transcript=full_transcript,
            ocr_texts=ocr_texts,
            speaker_turns=speaker_turns,
            frame_paths=frame_paths,
            asr_latency_ms=asr_latency_ms,
            ocr_latency_ms=ocr_latency_ms,
            frames_extracted=len(frame_paths),
            errors=errors,
        )
