"""Tests for the media processing pipeline modules."""
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ── transcript_cleaning ────────────────────────────────────────────────────────


class TestTranscriptCleaning:
    def test_clean_single_segment(self):
        from app.pipeline.transcript_cleaning import clean_transcript

        segments = [{"speaker": "Alice", "timestamp": "00:00:05", "text": "Hello everyone."}]
        result = clean_transcript(segments)
        assert "Alice" in result.full_text
        assert "Hello everyone." in result.full_text

    def test_merge_consecutive_speakers(self):
        from app.pipeline.transcript_cleaning import clean_transcript

        segments = [
            {"speaker": "Bob", "timestamp": "00:00:01", "text": "Hi"},
            {"speaker": "Bob", "timestamp": "00:00:03", "text": "there"},
            {"speaker": "Alice", "timestamp": "00:00:05", "text": "Hello"},
        ]
        result = clean_transcript(segments)
        # Bob's two turns should be merged into one
        assert len(result.speaker_turns) == 2
        assert result.speaker_turns[0]["speaker"] == "Bob"
        assert "Hi there" in result.speaker_turns[0]["text"]

    def test_empty_segments(self):
        from app.pipeline.transcript_cleaning import clean_transcript

        result = clean_transcript([])
        assert result.full_text == ""
        assert result.speaker_turns == []

    def test_strips_whisper_artifacts(self):
        from app.pipeline.transcript_cleaning import clean_transcript

        segments = [
            {"speaker": "A", "timestamp": "00:00:00", "text": "[BLANK_AUDIO] Hello (music) world"}
        ]
        result = clean_transcript(segments)
        assert "[BLANK_AUDIO]" not in result.full_text
        assert "(music)" not in result.full_text
        assert "Hello" in result.full_text


# ── ocr_processing ────────────────────────────────────────────────────────────


class TestOCRProcessing:
    def test_ocr_frames_empty_list(self):
        from app.pipeline.ocr_processing import ocr_frames

        result = ocr_frames([])
        assert result == []

    @patch("pytesseract.image_to_string", return_value="Hello Slide")
    @patch("PIL.Image.open")
    def test_ocr_single_frame(self, mock_open, mock_ocr):
        from app.pipeline.ocr_processing import ocr_frames

        mock_open.return_value = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake")
            path = f.name
        try:
            results = ocr_frames([path])
            assert len(results) == 1
            assert "Hello Slide" in results[0]
        finally:
            os.unlink(path)


# ── asr_transcription ─────────────────────────────────────────────────────────


class TestASRTranscription:
    @patch("app.pipeline.asr_transcription.settings")
    def test_transcribe_dispatches_local(self, mock_settings):
        mock_settings.use_openai_whisper_api = False
        mock_settings.whisper_model = "base"
        mock_settings.whisper_device = "cpu"

        fake_model = MagicMock()
        fake_model.transcribe.return_value = {
            "text": "Hello world",
            "segments": [{"start": 0.0, "text": "Hello world"}],
            "language": "en",
        }

        with patch("app.pipeline.asr_transcription._transcribe_local") as mock_local:
            from app.pipeline.asr_transcription import ASRResult

            mock_local.return_value = ASRResult(
                segments=[{"speaker": "Speaker", "timestamp": "00:00:00", "text": "Hello world"}],
                full_text="Hello world",
                language="en",
            )
            from app.pipeline.asr_transcription import transcribe

            result = transcribe("/fake/audio.wav")
            assert result.full_text == "Hello world"
            assert result.language == "en"


# ── pipeline orchestrator ─────────────────────────────────────────────────────


class TestPipelineOrchestrator:
    def test_run_with_native_transcript_skips_asr(self):
        from app.pipeline.orchestrator import PipelineOrchestrator

        orchestrator = PipelineOrchestrator()

        with (
            patch("app.pipeline.orchestrator.extract_audio") as mock_audio,
            patch("app.pipeline.orchestrator.detect_slide_frames", return_value=[]) as mock_slides,
            patch("app.pipeline.orchestrator.ocr_frames", return_value=[]) as mock_ocr,
        ):
            result = orchestrator.run(
                recording_path="/fake/video.mp4",
                native_transcript="This is the native transcript.",
            )

        assert result.full_transcript == "This is the native transcript."
        assert result.ocr_texts == []

    def test_run_records_errors_non_fatally(self):
        from app.pipeline.orchestrator import PipelineOrchestrator

        orchestrator = PipelineOrchestrator()

        with (
            patch("app.pipeline.orchestrator.extract_audio", side_effect=RuntimeError("ffmpeg missing")),
            patch("app.pipeline.orchestrator.detect_slide_frames", return_value=[]),
        ):
            result = orchestrator.run(
                recording_path="/fake/video.mp4",
                native_transcript="Transcript text",
            )

        assert len(result.errors) >= 1
        assert "audio_extraction" in result.errors[0]
        # Pipeline should still return the native transcript
        assert result.full_transcript == "Transcript text"
