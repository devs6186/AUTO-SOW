# Auto-SOW Usage Examples

This document provides comprehensive examples of how to use the Auto-SOW API.

## Table of Contents

1. [Quick Start](#quick-start)
2. [Basic Usage](#basic-usage)
3. [Advanced Usage](#advanced-usage)
4. [Example Requests](#example-requests)
5. [Example Responses](#example-responses)

## Quick Start

### 1. Start the Server

```bash
# On Linux/Mac
./start.sh

# On Windows
start.bat
```

The API will be available at `http://localhost:8000`

### 2. Test Health Endpoint

```bash
curl http://localhost:8000/health
```

Response:
```json
{"status": "ok"}
```

## Basic Usage

### Minimal Request

Generate SOW/MOM with just a transcript:

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting: Project Kickoff\n\nParticipants: John, Jane\n\n[00:05] John: We need to discuss the website project.\n[00:10] Jane: Yes, the budget is $50,000 and timeline is 3 months."
  }'
```

### Using the JSON Endpoint

For structured JSON output:

```bash
curl -X POST http://localhost:8000/generate/json \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting transcript here...",
    "approved_for_client": false
  }'
```

## Advanced Usage

### With Screenshot OCR

```bash
curl -X POST http://localhost:8000/generate/json \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting about project timeline...",
    "screenshot_ocr_texts": [
      "Project Timeline\nMonth 1: Planning\nMonth 2: Development\nMonth 3: Testing",
      "Budget Breakdown\nDevelopment: $30,000\nDesign: $10,000\nTesting: $10,000"
    ]
  }'
```

### With Custom Templates

```bash
curl -X POST http://localhost:8000/generate/json \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting transcript...",
    "template_sow": {
      "project_name": "",
      "scope": "",
      "timeline": "",
      "budget": "",
      "deliverables": ""
    },
    "template_mom": {
      "meeting_date": "",
      "attendees": "",
      "decisions": "",
      "action_items": ""
    }
  }'
```

### With Field Map

When you want to limit which template fields are used:

```bash
curl -X POST http://localhost:8000/generate/json \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting transcript...",
    "template_sow": {
      "project_name": "",
      "scope": "",
      "timeline": "",
      "budget": "",
      "extra_field": "ignored"
    },
    "field_map": {
      "sow_fields": ["project_name", "scope", "timeline", "budget"],
      "mom_fields": ["meeting_date", "attendees", "decisions"]
    }
  }'
```

### Approved for Client Delivery

```bash
curl -X POST http://localhost:8000/generate/json \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Meeting transcript...",
    "approved_for_client": true
  }'
```

## Example Requests

### Complete Example

```json
{
  "transcript": "Meeting: Project Kickoff for Website Redesign\nDate: January 15, 2024\n\nParticipants:\n- John Doe (Client)\n- Jane Smith (Project Manager)\n\n[00:05] John: We need to discuss the website redesign project.\n[00:10] Jane: Yes, we've prepared a proposal. The project will include a complete redesign.\n[00:15] John: What's the timeline?\n[00:20] Jane: We estimate about 3 months for completion.\n[00:25] John: And the budget?\n[00:30] Jane: The estimated budget is $50,000, but we'll confirm exact pricing with finance.",
  "screenshot_ocr_texts": [
    "Project Timeline\nMonth 1: Discovery\nMonth 2: Development\nMonth 3: Deployment",
    "Technical Stack\nFrontend: React\nBackend: Node.js\nDatabase: PostgreSQL"
  ],
  "template_sow": {
    "project_name": "",
    "project_overview": "",
    "scope_of_work": "",
    "timeline": "",
    "budget": "",
    "technical_stack": ""
  },
  "template_mom": {
    "meeting_title": "",
    "meeting_date": "",
    "attendees": "",
    "key_decisions": "",
    "action_items": ""
  },
  "field_map": {
    "sow_fields": ["project_name", "project_overview", "scope_of_work", "timeline", "budget", "technical_stack"],
    "mom_fields": ["meeting_title", "meeting_date", "attendees", "key_decisions", "action_items"]
  },
  "approved_for_client": false
}
```

## Example Responses

### Successful Generation (Plain Text)

```
STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND

---
BLOCK 1 — SOW Document (template-filled)
---
Project Name: Website Redesign

Project Overview: Complete redesign of company website including new visual design and improved user experience.

Scope of Work: 
- Design phase: Create new visual identity
- Development phase: Implement responsive web pages
- Testing phase: Quality assurance and bug fixes

Timeline: 3 months

Budget: $50,000 (to be confirmed with finance team)

Technical Stack: React (frontend), Node.js (backend), PostgreSQL (database)

---
BLOCK 2 — MOM Document (template-filled)
---
Meeting Title: Project Kickoff for Website Redesign

Meeting Date: January 15, 2024

Attendees: John Doe (Client), Jane Smith (Project Manager)

Key Decisions:
- Approved website redesign project initiation
- Confirmed 3-month timeline
- Budget estimate: $50,000 (pending finance confirmation)

Action Items:
- Project Manager: Prepare detailed project plan
- Finance Team: Confirm exact budget amount

---
BLOCK 3 — Reviewer Question List
---
1. What is the exact budget amount? (Currently listed as "$50,000 (to be confirmed with finance team)")
2. When will the project officially start?
3. What are the specific deliverables for each phase?

---
BLOCK 4 — Internal Evidence Map (structured JSON)
---
[
  {
    "field_name": "project_name",
    "extracted_value": "Website Redesign",
    "transcript_quote": "We need to discuss the website redesign project.",
    "transcript_line_ref": "[00:05]",
    "screenshot_ref_id": "",
    "confidence": "High"
  },
  {
    "field_name": "timeline",
    "extracted_value": "3 months",
    "transcript_quote": "We estimate about 3 months for completion.",
    "transcript_line_ref": "[00:20]",
    "screenshot_ref_id": "screen_001",
    "confidence": "High"
  },
  {
    "field_name": "budget",
    "extracted_value": "$50,000 (to be confirmed)",
    "transcript_quote": "The estimated budget is $50,000, but we'll confirm exact pricing with finance.",
    "transcript_line_ref": "[00:30]",
    "screenshot_ref_id": "",
    "confidence": "Medium"
  }
]
```

### Insufficient Evidence

```
Insufficient verifiable meeting evidence to generate compliant SOW/MOM.
```

### Successful Generation (JSON)

```json
{
  "status_header": "STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND",
  "sow_document": "Project Name: Website Redesign\n\nProject Overview: Complete redesign...",
  "mom_document": "Meeting Title: Project Kickoff for Website Redesign\n\nMeeting Date:...",
  "reviewer_question_list": "1. What is the exact budget amount?\n2. When will the project start?",
  "evidence_map": [
    {
      "field_name": "project_name",
      "extracted_value": "Website Redesign",
      "transcript_quote": "We need to discuss the website redesign project.",
      "transcript_line_ref": "[00:05]",
      "screenshot_ref_id": "",
      "confidence": "High"
    }
  ],
  "insufficient_evidence": false,
  "insufficient_message": ""
}
```

## Using with Python

```python
import requests

url = "http://localhost:8000/generate/json"
payload = {
    "transcript": "Meeting transcript here...",
    "template_sow": {
        "project_name": "",
        "timeline": ""
    },
    "approved_for_client": False
}

response = requests.post(url, json=payload)
result = response.json()

print(f"Status: {result['status_header']}")
print(f"SOW: {result['sow_document']}")
print(f"MOM: {result['mom_document']}")
print(f"Questions: {result['reviewer_question_list']}")
print(f"Evidence entries: {len(result['evidence_map'])}")
```

## Using with JavaScript

```javascript
const response = await fetch('http://localhost:8000/generate/json', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    transcript: 'Meeting transcript here...',
    template_sow: {
      project_name: '',
      timeline: ''
    },
    approved_for_client: false
  })
});

const result = await response.json();
console.log('Status:', result.status_header);
console.log('SOW:', result.sow_document);
console.log('MOM:', result.mom_document);
console.log('Questions:', result.reviewer_question_list);
```

## Best Practices

1. **Always include transcript**: The transcript is the primary source of truth
2. **Use proper timestamps**: Include timestamps like `[00:05]` for better traceability
3. **Provide clear OCR text**: Ensure screenshot OCR is accurate and readable
4. **Use templates**: Templates help structure the output consistently
5. **Set approval flag correctly**: Use `true` only after human review
6. **Handle "Needs Confirmation"**: Review and fill in fields marked for confirmation
7. **Check evidence map**: Use the evidence map to verify sources
