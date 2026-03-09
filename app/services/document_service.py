"""Document generation service — bridges pipeline output to agent + template renderer."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import generate
from app.database.models import (
    DocumentFormat,
    DocumentType,
    GeneratedDocument,
    Meeting,
    ProcessedMeeting,
    TemplateSet,
)
from app.models import MeetingInput, TemplateFieldMap
from app.storage import get_storage
from app.templates.template_renderer import TemplateRenderer
from app.utils.metrics import record_latency, increment, LLM_LATENCY, DOCUMENTS_GENERATED

logger = logging.getLogger("app.services.document")


class DocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._storage = get_storage()

    async def generate_for_meeting(
        self,
        meeting: Meeting,
        approved_for_client: bool = False,
    ) -> list[GeneratedDocument]:
        """
        Run the agent on meeting transcript + OCR, then render documents.

        Returns:
            List of persisted GeneratedDocument records.
        """
        # Build agent input
        template_sow, template_mom, field_map = await self._build_template_input(meeting)

        input_data = MeetingInput(
            transcript=meeting.asr_transcript or meeting.native_transcript or "",
            screenshot_ocr_texts=meeting.ocr_results or [],
            template_sow=template_sow,
            template_mom=template_mom,
            field_map=field_map,
            approved_for_client=approved_for_client,
        )

        # Call the existing Phase-1 agent
        t0 = time.monotonic()
        result = generate(input_data)
        llm_latency_ms = (time.monotonic() - t0) * 1000
        record_latency(LLM_LATENCY, llm_latency_ms)

        # Persist documents
        docs: list[GeneratedDocument] = []
        meeting_dir = f"documents/{meeting.id}"

        if not result.insufficient_evidence:
            docs.append(await self._save_text_doc(
                meeting, result.sow_document, DocumentType.sow,
                f"{meeting_dir}/sow.txt", result.status_header,
            ))
            docs.append(await self._save_text_doc(
                meeting, result.mom_document, DocumentType.mom,
                f"{meeting_dir}/mom.txt", result.status_header,
            ))
            docs.append(await self._save_text_doc(
                meeting, result.reviewer_question_list, DocumentType.reviewer_questions,
                f"{meeting_dir}/reviewer_questions.txt", result.status_header,
            ))
            # Evidence map as JSON
            evidence_json = json.dumps(
                [e.model_dump() for e in result.evidence_map], indent=2
            )
            docs.append(await self._save_text_doc(
                meeting, evidence_json, DocumentType.evidence_map,
                f"{meeting_dir}/evidence_map.json", result.status_header,
                fmt=DocumentFormat.json,
            ))

        # Attempt DOCX rendering if template is available
        if meeting.template_set and not result.insufficient_evidence:
            docs.extend(await self._render_docx(meeting, result, meeting_dir))

        # Persist ProcessedMeeting record
        processed = ProcessedMeeting(
            meeting_id=meeting.id,
            llm_latency_ms=llm_latency_ms,
            transcript_length=len(input_data.transcript),
            screenshot_count=len(input_data.screenshot_ocr_texts),
            approved_for_client=approved_for_client,
        )
        self._db.add(processed)
        await self._db.flush()

        increment(DOCUMENTS_GENERATED, len(docs))
        logger.info("Generated %d documents for meeting %s", len(docs), meeting.id)
        return docs

    # ── Private helpers ────────────────────────────────────────────────────────

    async def _build_template_input(
        self, meeting: Meeting
    ) -> tuple[dict[str, str], dict[str, str], TemplateFieldMap | None]:
        ts: TemplateSet | None = meeting.template_set
        if ts is None:
            return {}, {}, None
        template_sow = {f: "" for f in (ts.sow_fields or [])}
        template_mom = {f: "" for f in (ts.mom_fields or [])}
        field_map = TemplateFieldMap(
            sow_fields=ts.sow_fields or [],
            mom_fields=ts.mom_fields or [],
        )
        return template_sow, template_mom, field_map

    async def _save_text_doc(
        self,
        meeting: Meeting,
        content: str,
        doc_type: DocumentType,
        key: str,
        status_header: str,
        fmt: DocumentFormat = DocumentFormat.txt,
    ) -> GeneratedDocument:
        self._storage.save(content.encode("utf-8"), key)
        doc = GeneratedDocument(
            meeting_id=meeting.id,
            document_type=doc_type,
            format=fmt,
            file_path=key,
            status_header=status_header,
        )
        self._db.add(doc)
        await self._db.flush()
        return doc

    async def _render_docx(
        self, meeting: Meeting, result, meeting_dir: str
    ) -> list[GeneratedDocument]:
        ts: TemplateSet = meeting.template_set
        docs: list[GeneratedDocument] = []

        def _field_values_from_text(text: str, fields: list[str]) -> dict[str, str]:
            """Naïve field extraction: look for 'FIELD_NAME: value' lines."""
            values: dict[str, str] = {}
            for field in fields:
                import re
                pattern = re.compile(rf"{re.escape(field)}\s*[:\-]\s*(.+)", re.IGNORECASE)
                m = pattern.search(text)
                values[field] = m.group(1).strip() if m else "Needs Confirmation"
            return values

        for template_path, doc_type, content, fields in [
            (ts.sow_template_path, DocumentType.sow, result.sow_document, ts.sow_fields or []),
            (ts.mom_template_path, DocumentType.mom, result.mom_document, ts.mom_fields or []),
        ]:
            if not template_path:
                continue
            try:
                local_template = self._storage.public_url(template_path)
                renderer = TemplateRenderer(local_template)
                field_values = _field_values_from_text(content, fields)

                docx_key = f"{meeting_dir}/{doc_type.value}.docx"
                docx_local = f"/tmp/{meeting.id}_{doc_type.value}.docx"
                renderer.render_docx(field_values, docx_local)

                with open(docx_local, "rb") as fh:
                    self._storage.save(fh.read(), docx_key)

                doc = GeneratedDocument(
                    meeting_id=meeting.id,
                    document_type=doc_type,
                    format=DocumentFormat.docx,
                    file_path=docx_key,
                    status_header=result.status_header,
                )
                self._db.add(doc)
                await self._db.flush()
                docs.append(doc)
            except Exception as exc:
                logger.warning("DOCX rendering failed for %s: %s", doc_type, exc)

        return docs
