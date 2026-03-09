"""
Celery task definitions.

All tasks use synchronous DB access via a sync session (Celery workers are
not asyncio-native).  Heavy async I/O (provider downloads) is handled by
running an event loop inside the task.
"""
from __future__ import annotations

import asyncio
import logging
import time

from celery import shared_task
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from config import settings
from app.utils.metrics import increment, MEETINGS_PROCESSED, MEETINGS_FAILED, PIPELINE_FAILURES

logger = logging.getLogger("app.workers.tasks")

# Synchronous engine for Celery tasks (asyncpg is async-only)
_sync_engine = create_engine(settings.database_url_sync, pool_pre_ping=True)
_SyncSession = sessionmaker(bind=_sync_engine, expire_on_commit=False)


def _get_sync_session() -> Session:
    return _SyncSession()


# ── Tasks ──────────────────────────────────────────────────────────────────────


@shared_task(bind=True, max_retries=3, default_retry_delay=60, name="app.workers.tasks.process_recording")
def process_recording(self, meeting_id: str) -> dict:
    """
    Full pipeline task:
    1. Load meeting from DB
    2. Run PipelineOrchestrator on the recording
    3. Persist transcript + OCR results
    4. Enqueue document generation
    """
    from app.database.models import Meeting, MeetingStatus
    from app.pipeline.orchestrator import PipelineOrchestrator
    from app.storage import get_storage

    session = _get_sync_session()
    try:
        meeting = session.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("Meeting %s not found", meeting_id)
            return {"status": "error", "reason": "meeting_not_found"}

        # Mark as processing
        meeting.status = MeetingStatus.processing
        session.commit()

        # Resolve recording file path
        storage = get_storage()
        if not meeting.recording_path:
            raise ValueError("Meeting has no recording_path")

        local_path = storage.public_url(meeting.recording_path)

        # Run pipeline
        orchestrator = PipelineOrchestrator()
        t0 = time.monotonic()
        result = orchestrator.run(
            recording_path=local_path,
            native_transcript=meeting.native_transcript,
        )
        total_ms = (time.monotonic() - t0) * 1000

        # Persist results
        meeting.asr_transcript = result.full_transcript
        meeting.ocr_results = result.ocr_texts
        meeting.status = MeetingStatus.ready
        session.commit()

        increment(MEETINGS_PROCESSED)
        logger.info("Pipeline complete for meeting %s in %.0fms", meeting_id, total_ms)

        # Enqueue document generation
        generate_documents.delay(meeting_id)
        return {"status": "ok", "meeting_id": meeting_id, "total_ms": total_ms}

    except Exception as exc:
        increment(PIPELINE_FAILURES)
        logger.exception("Pipeline failed for meeting %s: %s", meeting_id, exc)
        try:
            meeting = session.get(Meeting, meeting_id)
            if meeting:
                meeting.status = MeetingStatus.failed
                meeting.error_message = str(exc)
                session.commit()
        except Exception:
            pass
        raise self.retry(exc=exc)
    finally:
        session.close()


@shared_task(bind=True, max_retries=3, default_retry_delay=30, name="app.workers.tasks.generate_documents")
def generate_documents(self, meeting_id: str, approved_for_client: bool = False) -> dict:
    """Generate SOW + MOM documents from a processed meeting."""
    from app.database.models import Meeting, MeetingStatus
    from app.agent import generate
    from app.models import MeetingInput, TemplateFieldMap
    from app.services.document_service import DocumentService
    import json

    session = _get_sync_session()
    try:
        meeting = session.get(Meeting, meeting_id)
        if meeting is None:
            return {"status": "error", "reason": "meeting_not_found"}

        # Build template fields from template_set if available
        template_sow: dict[str, str] = {}
        template_mom: dict[str, str] = {}
        field_map = None
        if meeting.template_set_id:
            from app.database.models import TemplateSet
            ts = session.get(TemplateSet, meeting.template_set_id)
            if ts:
                template_sow = {f: "" for f in (ts.sow_fields or [])}
                template_mom = {f: "" for f in (ts.mom_fields or [])}
                field_map = TemplateFieldMap(
                    sow_fields=ts.sow_fields or [],
                    mom_fields=ts.mom_fields or [],
                )

        input_data = MeetingInput(
            transcript=meeting.asr_transcript or meeting.native_transcript or "",
            screenshot_ocr_texts=meeting.ocr_results or [],
            template_sow=template_sow,
            template_mom=template_mom,
            field_map=field_map,
            approved_for_client=approved_for_client,
        )

        result = generate(input_data)

        # Persist documents
        from app.database.models import GeneratedDocument, DocumentType, DocumentFormat
        from app.storage import get_storage

        storage = get_storage()
        base = f"documents/{meeting_id}"
        now_docs = []

        if not result.insufficient_evidence:
            for content, dtype, suffix in [
                (result.sow_document, DocumentType.sow, "sow.txt"),
                (result.mom_document, DocumentType.mom, "mom.txt"),
                (result.reviewer_question_list, DocumentType.reviewer_questions, "reviewer.txt"),
            ]:
                key = f"{base}/{suffix}"
                storage.save(content.encode(), key)
                doc = GeneratedDocument(
                    meeting_id=meeting_id,
                    document_type=dtype,
                    format=DocumentFormat.txt,
                    file_path=key,
                    status_header=result.status_header,
                )
                session.add(doc)
                now_docs.append(suffix)

            # Evidence map
            ev_key = f"{base}/evidence_map.json"
            storage.save(
                json.dumps([e.model_dump() for e in result.evidence_map], indent=2).encode(),
                ev_key,
            )
            doc = GeneratedDocument(
                meeting_id=meeting_id,
                document_type=DocumentType.evidence_map,
                format=DocumentFormat.json,
                file_path=ev_key,
                status_header=result.status_header,
            )
            session.add(doc)

        meeting.status = MeetingStatus.ready
        session.commit()

        logger.info("Documents generated for meeting %s: %s", meeting_id, now_docs)
        return {"status": "ok", "meeting_id": meeting_id, "documents": now_docs}

    except Exception as exc:
        logger.exception("Document generation failed for meeting %s: %s", meeting_id, exc)
        raise self.retry(exc=exc)
    finally:
        session.close()


@shared_task(bind=True, max_retries=3, default_retry_delay=60, name="app.workers.tasks.download_recording")
def download_recording(
    self,
    meeting_id: str,
    provider_type: str,
    download_url: str,
    access_token: str = "",
    file_type: str = "mp4",
) -> dict:
    """Download a recording and store it, then enqueue pipeline processing."""
    from app.database.models import Meeting, MeetingStatus
    from app.pipeline.recording_ingest import ingest_recording

    session = _get_sync_session()
    try:
        meeting = session.get(Meeting, meeting_id)
        if meeting is None:
            return {"status": "error", "reason": "meeting_not_found"}

        meeting.status = MeetingStatus.capturing
        session.commit()

        key = ingest_recording(download_url, meeting_id, access_token, file_type)
        meeting.recording_path = key
        meeting.status = MeetingStatus.processing
        session.commit()

        # Kick off the full pipeline
        process_recording.delay(meeting_id)
        return {"status": "ok", "meeting_id": meeting_id, "recording_key": key}

    except Exception as exc:
        increment(MEETINGS_FAILED)
        logger.exception("Recording download failed for meeting %s: %s", meeting_id, exc)
        raise self.retry(exc=exc)
    finally:
        session.close()
