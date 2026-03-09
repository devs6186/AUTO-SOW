"""Meeting Documentation Agent: LLM orchestration and response parsing."""
import json
import re
from openai import OpenAI, OpenAIError

from app.logging_config import get_logger
from app.models import EvidenceMapEntry, GenerationResult, MeetingInput
from app.prompts import build_user_prompt, load_agent_rule
from config import settings


INSUFFICIENT_PHRASE = "Insufficient verifiable meeting evidence to generate compliant SOW/MOM."
NEEDS_CONFIRMATION = "Needs Confirmation — Not Found in Meeting Evidence"
logger = get_logger("app.agent")


def _client() -> OpenAI:
    """Create and return an OpenAI client instance."""
    kwargs = {
        "api_key": settings.openai_api_key or "not-set",
        "base_url": settings.openai_api_base,
    }
    if settings.openai_api_version:
        kwargs["api_version"] = settings.openai_api_version
    return OpenAI(**kwargs)


def _validate_input(input_data: MeetingInput) -> None:
    """Validate meeting input data before processing."""
    if not input_data.transcript or not input_data.transcript.strip():
        raise ValueError("Transcript cannot be empty")
    
    logger.info(f"Validated input: transcript length={len(input_data.transcript)}, "
                f"screenshots={len(input_data.screenshot_ocr_texts)}, "
                f"sow_fields={len(input_data.template_sow)}, "
                f"mom_fields={len(input_data.template_mom)}")


def _status_header(approved: bool) -> str:
    if approved:
        return "STATUS: APPROVED FOR CLIENT DELIVERY"
    return "STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND"


def _parse_four_blocks(response_text: str, approved: bool) -> GenerationResult:
    """Parse LLM response into the four required blocks."""
    status = _status_header(approved)
    sow = ""
    mom = ""
    reviewer = ""
    raw_json = ""
    evidence_map: list[EvidenceMapEntry] = []

    # Detect insufficient evidence (exact or near-exact)
    normalized = response_text.strip().lower()
    if INSUFFICIENT_PHRASE.lower() in normalized or "insufficient verifiable meeting evidence" in normalized:
        return GenerationResult(
            status_header=status,
            sow_document="",
            mom_document="",
            reviewer_question_list="",
            evidence_map=[],
            insufficient_evidence=True,
            insufficient_message=INSUFFICIENT_PHRASE,
        )

    # Split by block headers (BLOCK 1, BLOCK 2, BLOCK 3, BLOCK 4)
    block_headers = re.compile(r"\bBLOCK\s*[1234]\b[^\n]*\n?", re.IGNORECASE)
    parts = block_headers.split(response_text)
    blocks = [p.strip() for p in parts if p.strip()]
    # Index 0 may be preamble; content blocks start at 0 or 1
    start = 1 if len(blocks) >= 5 else 0
    if len(blocks) >= start + 1:
        sow = blocks[start]
    if len(blocks) >= start + 2:
        mom = blocks[start + 1]
    if len(blocks) >= start + 3:
        reviewer = blocks[start + 2]
    if len(blocks) >= start + 4:
        raw_json = blocks[start + 3]
        # Try to extract JSON (might be inside markdown code block)
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw_json)
        if json_match:
            raw_json = json_match.group(1).strip()
        try:
            data = json.loads(raw_json)
            if isinstance(data, list):
                evidence_map = [EvidenceMapEntry(**e) for e in data if isinstance(e, dict)]
            elif isinstance(data, dict) and "evidence" in data:
                evidence_map = [EvidenceMapEntry(**e) for e in data["evidence"] if isinstance(e, dict)]
            else:
                evidence_map = []
        except (json.JSONDecodeError, TypeError):
            evidence_map = []

    return GenerationResult(
        status_header=status,
        sow_document=sow,
        mom_document=mom,
        reviewer_question_list=reviewer,
        evidence_map=evidence_map,
        insufficient_evidence=False,
        insufficient_message="",
    )


def generate(input_data: MeetingInput) -> GenerationResult:
    """
    Run the Meeting Documentation Agent: prompt LLM with rule + inputs,
    then parse response into the four blocks.
    
    Args:
        input_data: Meeting input containing transcript, OCR texts, templates, and approval flag.
    
    Returns:
        GenerationResult containing the four output blocks.
    
    Raises:
        ValueError: If input validation fails.
        OpenAIError: If LLM API call fails.
        Exception: For other unexpected errors.
    """
    try:
        logger.info("Starting SOW/MOM generation")
        
        # Validate input
        _validate_input(input_data)
        
        # Prepare prompts
        system = load_agent_rule()
        user = build_user_prompt(input_data)
        client = _client()
        
        logger.info(f"Calling LLM model: {settings.openai_model}")
        
        # Call LLM
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
        )
        
        content = (response.choices[0].message.content or "").strip()
        
        logger.info(f"LLM response received, length: {len(content)}")
        
        # Parse response
        result = _parse_four_blocks(content, input_data.approved_for_client)
        
        if result.insufficient_evidence:
            logger.warning("LLM returned insufficient evidence")
        else:
            logger.info(f"Successfully parsed {len(result.evidence_map)} evidence entries")
        
        return result
        
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise
    except OpenAIError as e:
        logger.error(f"OpenAI API error: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during generation: {e}")
        raise
