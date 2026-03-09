"""Tests for Pydantic models."""
import pytest
from app.models import MeetingInput, TemplateFieldMap, GenerationResult, EvidenceMapEntry


def test_template_field_map():
    """Test TemplateFieldMap creation."""
    field_map = TemplateFieldMap(
        sow_fields=["project_name", "timeline", "budget"],
        mom_fields=["attendees", "decisions"]
    )
    assert len(field_map.sow_fields) == 3
    assert len(field_map.mom_fields) == 2


def test_template_field_map_defaults():
    """Test TemplateFieldMap with default values."""
    field_map = TemplateFieldMap()
    assert field_map.sow_fields == []
    assert field_map.mom_fields == []


def test_meeting_input_minimal():
    """Test MeetingInput with minimal required fields."""
    input_data = MeetingInput(
        transcript="This is a test meeting transcript."
    )
    assert input_data.transcript == "This is a test meeting transcript."
    assert input_data.screenshot_ocr_texts == []
    assert input_data.template_sow == {}
    assert input_data.template_mom == {}
    assert input_data.field_map is None
    assert input_data.approved_for_client is False


def test_meeting_input_complete():
    """Test MeetingInput with all fields."""
    input_data = MeetingInput(
        transcript="Meeting transcript here.",
        screenshot_ocr_texts=["Screenshot 1 text", "Screenshot 2 text"],
        template_sow={"project_name": "", "timeline": ""},
        template_mom={"attendees": "", "decisions": ""},
        field_map=TemplateFieldMap(
            sow_fields=["project_name", "timeline"],
            mom_fields=["attendees", "decisions"]
        ),
        approved_for_client=True
    )
    assert len(input_data.screenshot_ocr_texts) == 2
    assert input_data.approved_for_client is True
    assert input_data.field_map is not None


def test_evidence_map_entry():
    """Test EvidenceMapEntry creation."""
    entry = EvidenceMapEntry(
        field_name="project_name",
        extracted_value="Website Redesign",
        transcript_quote="We're doing a website redesign project.",
        transcript_line_ref="Line 15",
        screenshot_ref_id="screen_001",
        confidence="High"
    )
    assert entry.field_name == "project_name"
    assert entry.confidence == "High"


def test_evidence_map_entry_defaults():
    """Test EvidenceMapEntry with default values."""
    entry = EvidenceMapEntry(
        field_name="budget",
        extracted_value="$50,000"
    )
    assert entry.transcript_quote == ""
    assert entry.transcript_line_ref == ""
    assert entry.screenshot_ref_id == ""
    assert entry.confidence == "Low"


def test_generation_result():
    """Test GenerationResult creation."""
    result = GenerationResult(
        status_header="STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND",
        sow_document="SOW content here...",
        mom_document="MOM content here...",
        reviewer_question_list="Questions: \n1. Budget amount?",
        evidence_map=[
            EvidenceMapEntry(
                field_name="project_name",
                extracted_value="Website Redesign",
                confidence="High"
            )
        ]
    )
    assert result.status_header == "STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND"
    assert len(result.evidence_map) == 1
    assert result.insufficient_evidence is False


def test_generation_result_insufficient():
    """Test GenerationResult with insufficient evidence."""
    result = GenerationResult(
        status_header="STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND",
        sow_document="",
        mom_document="",
        reviewer_question_list="",
        evidence_map=[],
        insufficient_evidence=True,
        insufficient_message="Insufficient verifiable meeting evidence to generate compliant SOW/MOM."
    )
    assert result.insufficient_evidence is True
    assert result.insufficient_message != ""
