"""System and user prompts for the Meeting Documentation Agent."""
from pathlib import Path

RULE_PATH = Path(__file__).resolve().parent.parent / ".cursor" / "rules" / "enterprise-meeting-documentation-agent.mdc"


def load_agent_rule() -> str:
    """Load the enterprise meeting documentation agent rule (content only, no frontmatter)."""
    text = RULE_PATH.read_text(encoding="utf-8")
    # Strip YAML frontmatter (between --- and ---)
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2].strip()
    return text.strip()


def build_user_prompt(input_data: "MeetingInput") -> str:
    """Build the user prompt from meeting input (transcript, OCR, templates, approval)."""
    lines = [
        "Generate the four required blocks from the following meeting evidence.",
        "",
        "## Approval flag",
        f"approved_for_client: {input_data.approved_for_client}",
        "",
        "## Transcript",
        "---",
        input_data.transcript.strip() or "(empty transcript)",
        "---",
        "",
    ]

    if input_data.screenshot_ocr_texts:
        lines.append("## Screenshot OCR texts (in order)")
        for i, ocr in enumerate(input_data.screenshot_ocr_texts, 1):
            lines.append(f"### Screenshot {i}")
            lines.append(ocr.strip() or "(no text)")
            lines.append("")
        lines.append("")

    if input_data.template_sow:
        lines.append("## SOW template field names (fill with extracted values or 'Needs Confirmation — Not Found in Meeting Evidence')")
        for name in (input_data.field_map.sow_fields if input_data.field_map else input_data.template_sow.keys()):
            lines.append(f"- {name}")
        lines.append("")

    if input_data.template_mom:
        lines.append("## MOM template field names (fill with extracted values or 'Needs Confirmation — Not Found in Meeting Evidence')")
        for name in (input_data.field_map.mom_fields if input_data.field_map else input_data.template_mom.keys()):
            lines.append(f"- {name}")
        lines.append("")

    lines.append("---")
    lines.append("Respond with exactly four blocks as specified. Even if the meeting evidence is short or incomplete, do your best to generate the SOW and MOM blocks using the available context. Use 'Needs Confirmation' generously for missing fields.")
    return "\n".join(lines)
