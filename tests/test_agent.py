"""Tests for agent parsing functions."""
import pytest
from app.agent import _parse_four_blocks, _status_header
from app.models import EvidenceMapEntry


def test_status_header_approved():
    """Test status header for approved documents."""
    header = _status_header(True)
    assert header == "STATUS: APPROVED FOR CLIENT DELIVERY"


def test_status_header_internal_review():
    """Test status header for internal review."""
    header = _status_header(False)
    assert header == "STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND"


def test_parse_four_blocks_insufficient():
    """Test parsing insufficient evidence response."""
    response = "Insufficient verifiable meeting evidence to generate compliant SOW/MOM."
    result = _parse_four_blocks(response, False)
    
    assert result.insufficient_evidence is True
    assert result.insufficient_message != ""
    assert result.sow_document == ""
    assert result.mom_document == ""


def test_parse_four_blocks_insufficient_lowercase():
    """Test parsing insufficient evidence with different case."""
    response = "insufficient verifiable meeting evidence to generate compliant sow/mom."
    result = _parse_four_blocks(response, False)
    
    assert result.insufficient_evidence is True


def test_parse_four_blocks_complete():
    """Test parsing complete four-block response."""
    response = """
BLOCK 1 — SOW Document (template-filled)
Project: Website Redesign
Timeline: 3 months
Budget: Needs Confirmation

BLOCK 2 — MOM Document (template-filled)
Meeting Date: 2024-01-15
Attendees: John Doe, Jane Smith
Decisions: Approved project start

BLOCK 3 — Reviewer Question List
1. What is the exact budget amount?
2. When will the project start?

BLOCK 4 — Internal Evidence Map (structured JSON)
```json
[
  {
    "field_name": "project_name",
    "extracted_value": "Website Redesign",
    "transcript_quote": "We're doing a website redesign project.",
    "transcript_line_ref": "Line 15",
    "screenshot_ref_id": "screen_001",
    "confidence": "High"
  }
]
```
"""
    result = _parse_four_blocks(response, False)
    
    assert result.insufficient_evidence is False
    assert "Project: Website Redesign" in result.sow_document
    assert "Meeting Date: 2024-01-15" in result.mom_document
    assert "budget amount" in result.reviewer_question_list.lower()
    assert len(result.evidence_map) == 1
    assert result.evidence_map[0].field_name == "project_name"
    assert result.evidence_map[0].confidence == "High"


def test_parse_four_blocks_json_array():
    """Test parsing JSON array in block 4."""
    response = """
BLOCK 1 — SOW Document (template-filled)
SOW Content

BLOCK 2 — MOM Document (template-filled)
MOM Content

BLOCK 3 — Reviewer Question List
Questions

BLOCK 4 — Internal Evidence Map (structured JSON)
[{"field_name": "test", "extracted_value": "value", "transcript_quote": "quote", "transcript_line_ref": "Line 1", "screenshot_ref_id": "", "confidence": "High"}]
"""
    result = _parse_four_blocks(response, False)
    
    assert len(result.evidence_map) == 1
    assert result.evidence_map[0].field_name == "test"


def test_parse_four_blocks_json_dict_with_evidence():
    """Test parsing JSON dict with evidence key."""
    response = """
BLOCK 1 — SOW Document (template-filled)
SOW

BLOCK 2 — MOM Document (template-filled)
MOM

BLOCK 3 — Reviewer Question List
Questions

BLOCK 4 — Internal Evidence Map (structured JSON)
{"evidence": [{"field_name": "test", "extracted_value": "value", "transcript_quote": "", "transcript_line_ref": "", "screenshot_ref_id": "", "confidence": "Medium"}]}
"""
    result = _parse_four_blocks(response, False)
    
    assert len(result.evidence_map) == 1
    assert result.evidence_map[0].confidence == "Medium"


def test_parse_four_blocks_invalid_json():
    """Test parsing with invalid JSON (should not crash)."""
    response = """
BLOCK 1 — SOW Document (template-filled)
SOW

BLOCK 2 — MOM Document (template-filled)
MOM

BLOCK 3 — Reviewer Question List
Questions

BLOCK 4 — Internal Evidence Map (structured JSON)
This is not valid JSON
"""
    result = _parse_four_blocks(response, False)
    
    assert len(result.evidence_map) == 0
    assert result.sow_document == "SOW"
    assert result.mom_document == "MOM"


def test_parse_four_blocks_missing_blocks():
    """Test parsing with missing blocks."""
    response = """
BLOCK 1 — SOW Document (template-filled)
SOW Content
"""
    result = _parse_four_blocks(response, False)
    
    assert result.sow_document == "SOW Content"
    assert result.mom_document == ""
    assert result.reviewer_question_list == ""
    assert len(result.evidence_map) == 0


def test_parse_four_blocks_extra_preamble():
    """Test parsing with extra text before blocks."""
    response = """
Here is some preamble text.

BLOCK 1 — SOW Document (template-filled)
SOW Content

BLOCK 2 — MOM Document (template-filled)
MOM Content

BLOCK 3 — Reviewer Question List
Questions

BLOCK 4 — Internal Evidence Map (structured JSON)
[]
"""
    result = _parse_four_blocks(response, False)
    
    assert result.sow_document == "SOW Content"
    assert result.mom_document == "MOM Content"
