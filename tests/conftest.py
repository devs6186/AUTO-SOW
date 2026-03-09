"""Pytest configuration and fixtures."""
import pytest
from app.models import MeetingInput, TemplateFieldMap


@pytest.fixture
def sample_transcript():
    """Sample meeting transcript for testing."""
    return """
Meeting: Project Kickoff for Website Redesign
Date: January 15, 2024
Time: 10:00 AM - 11:30 AM

Participants:
- John Doe (Client)
- Jane Smith (Project Manager)
- Bob Johnson (Technical Lead)

[00:05] John: Thanks everyone for joining. We need to discuss the website redesign project.
[00:10] Jane: Yes, we've prepared a proposal. The project will include a complete redesign of the company website.
[00:15] Bob: From a technical perspective, we'll be using React for the frontend and Node.js for the backend.
[00:20] John: What's the timeline for this project?
[00:25] Jane: We estimate about 3 months for completion, with monthly milestones.
[00:30] John: And the budget?
[00:35] Jane: The estimated budget is $50,000, but we'll need to confirm the exact pricing with the finance team.
[00:40] Bob: We'll also need access to the current website analytics.
[00:45] John: I'll have my team share those by end of week.
[00:50] Jane: Great. Let's schedule a follow-up meeting next Tuesday to review the detailed scope.
[00:55] John: Sounds good. I think we're ready to move forward with the project.

[01:00] Jane: So, to summarize:
         - Project: Website Redesign
         - Tech stack: React + Node.js
         - Timeline: 3 months with monthly milestones
         - Budget: Approximately $50,000 (to be confirmed)
         - Next steps: Detailed scope review next Tuesday

[01:05] John: Approved. Let's get started.
"""


@pytest.fixture
def sample_sow_template():
    """Sample SOW template."""
    return {
        "project_name": "",
        "project_overview": "",
        "scope_of_work": "",
        "deliverables": "",
        "timeline": "",
        "milestones": "",
        "dependencies": "",
        "assumptions": "",
        "risks": "",
        "pricing": ""
    }


@pytest.fixture
def sample_mom_template():
    """Sample MOM template."""
    return {
        "meeting_title": "",
        "meeting_date": "",
        "meeting_time": "",
        "attendees": "",
        "key_decisions": "",
        "discussion_points": "",
        "action_items": "",
        "action_owners": "",
        "deadlines": "",
        "follow_ups": ""
    }


@pytest.fixture
def sample_ocr_texts():
    """Sample OCR texts from screenshots."""
    return [
        """
Project Timeline
Month 1: Discovery & Planning
Month 2: Development
Month 3: Testing & Deployment
""",
        """
Technical Stack
Frontend: React 18
Backend: Node.js 20
Database: PostgreSQL 14
"""
    ]


@pytest.fixture
def minimal_meeting_input():
    """Minimal valid meeting input."""
    return MeetingInput(
        transcript="Sample meeting transcript."
    )


@pytest.fixture
def complete_meeting_input(sample_transcript, sample_sow_template, sample_mom_template, sample_ocr_texts):
    """Complete meeting input with all fields."""
    return MeetingInput(
        transcript=sample_transcript,
        screenshot_ocr_texts=sample_ocr_texts,
        template_sow=sample_sow_template,
        template_mom=sample_mom_template,
        field_map=TemplateFieldMap(
            sow_fields=list(sample_sow_template.keys()),
            mom_fields=list(sample_mom_template.keys())
        ),
        approved_for_client=False
    )
