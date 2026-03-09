"""Tests for prompt building functions."""
import pytest
from app.models import MeetingInput, TemplateFieldMap
from app.prompts import build_user_prompt, load_agent_rule


def test_build_user_prompt_minimal():
    """Test user prompt building with minimal input."""
    input_data = MeetingInput(
        transcript="This is a test meeting transcript."
    )
    prompt = build_user_prompt(input_data)
    
    assert "Generate the four required blocks" in prompt
    assert "approved_for_client: False" in prompt
    assert "This is a test meeting transcript." in prompt
    assert "Screenshot OCR texts" not in prompt


def test_build_user_prompt_with_screenshots():
    """Test user prompt building with screenshot OCR texts."""
    input_data = MeetingInput(
        transcript="Meeting transcript.",
        screenshot_ocr_texts=["First screenshot text", "Second screenshot text"]
    )
    prompt = build_user_prompt(input_data)
    
    assert "Screenshot OCR texts (in order)" in prompt
    assert "First screenshot text" in prompt
    assert "Second screenshot text" in prompt


def test_build_user_prompt_with_templates():
    """Test user prompt building with templates."""
    input_data = MeetingInput(
        transcript="Meeting transcript.",
        template_sow={"project_name": "", "timeline": ""},
        template_mom={"attendees": "", "decisions": ""}
    )
    prompt = build_user_prompt(input_data)
    
    assert "SOW template field names" in prompt
    assert "- project_name" in prompt
    assert "- timeline" in prompt
    assert "MOM template field names" in prompt
    assert "- attendees" in prompt
    assert "- decisions" in prompt


def test_build_user_prompt_with_field_map():
    """Test user prompt building with explicit field map."""
    input_data = MeetingInput(
        transcript="Meeting transcript.",
        template_sow={"project_name": "placeholder", "extra_field": "ignored"},
        template_mom={"attendees": "placeholder", "extra_field": "ignored"},
        field_map=TemplateFieldMap(
            sow_fields=["project_name"],
            mom_fields=["attendees"]
        )
    )
    prompt = build_user_prompt(input_data)
    
    assert "- project_name" in prompt
    assert "extra_field" not in prompt  # Should not include fields not in map
    assert "- attendees" in prompt


def test_build_user_prompt_approved():
    """Test user prompt building with approved flag."""
    input_data = MeetingInput(
        transcript="Meeting transcript.",
        approved_for_client=True
    )
    prompt = build_user_prompt(input_data)
    
    assert "approved_for_client: True" in prompt


def test_load_agent_rule():
    """Test loading the agent rule file."""
    rule = load_agent_rule()
    
    assert "Enterprise Meeting Documentation Agent" in rule
    assert "Statement of Work (SOW)" in rule
    assert "Minutes of Meeting (MOM)" in rule
    assert "Needs Confirmation" in rule
    assert "Evidence Map" in rule
    assert "BLOCK 1" in rule
    assert "BLOCK 2" in rule
    assert "BLOCK 3" in rule
    assert "BLOCK 4" in rule


def test_load_agent_rule_no_frontmatter():
    """Test that rule content excludes YAML frontmatter."""
    rule = load_agent_rule()
    
    # Should not start with "---" or contain frontmatter keys
    assert not rule.startswith("---")
    assert "description:" not in rule
    assert "alwaysApply:" not in rule
