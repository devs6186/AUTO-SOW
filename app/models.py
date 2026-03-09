"""Pydantic models for meeting inputs, template, and outputs."""
from pydantic import BaseModel, Field


# --- Input ---

class TemplateFieldMap(BaseModel):
    """Schema describing template field names (e.g. for SOW/MOM)."""
    sow_fields: list[str] = Field(default_factory=list, description="SOW template field names")
    mom_fields: list[str] = Field(default_factory=list, description="MOM template field names")


class MeetingInput(BaseModel):
    """Request payload for SOW/MOM generation."""
    transcript: str = Field(..., description="Full native meeting transcript")
    screenshot_ocr_texts: list[str] = Field(
        default_factory=list,
        description="OCR text per screenshot, in order; empty if no screenshots",
    )
    template_sow: dict[str, str] = Field(
        default_factory=dict,
        description="SOW template: field name -> placeholder or empty value",
    )
    template_mom: dict[str, str] = Field(
        default_factory=dict,
        description="MOM template: field name -> placeholder or empty value",
    )
    field_map: TemplateFieldMap | None = Field(
        default=None,
        description="Optional explicit list of SOW/MOM field names; else derived from template keys",
    )
    approved_for_client: bool = Field(
        default=False,
        description="Approval flag: True = APPROVED FOR CLIENT DELIVERY, False = INTERNAL REVIEW REQUIRED",
    )


# --- Evidence (internal) ---

class EvidenceMapEntry(BaseModel):
    """Single entry in the internal Evidence Map."""
    field_name: str
    extracted_value: str
    transcript_quote: str = ""
    transcript_line_ref: str = ""
    screenshot_ref_id: str = ""
    confidence: str = "Low"  # High | Medium | Low


# --- Output blocks ---

class GenerationResult(BaseModel):
    """Structured result containing the four required blocks."""
    status_header: str = Field(
        ...,
        description="STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND | APPROVED FOR CLIENT DELIVERY",
    )
    sow_document: str = Field(..., description="BLOCK 1 — SOW (template-filled)")
    mom_document: str = Field(..., description="BLOCK 2 — MOM (template-filled)")
    reviewer_question_list: str = Field(..., description="BLOCK 3 — Reviewer Question List")
    evidence_map: list[EvidenceMapEntry] = Field(
        default_factory=list,
        description="BLOCK 4 — Internal Evidence Map (JSON-serializable)",
    )
    insufficient_evidence: bool = Field(
        default=False,
        description="True if transcript was insufficient; only message returned",
    )
    insufficient_message: str = Field(
        default="",
        description="Insufficient verifiable meeting evidence to generate compliant SOW/MOM.",
    )
