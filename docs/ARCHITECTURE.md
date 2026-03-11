# Auto-SOW Architecture

This document describes the architecture and design of the Auto-SOW application.

## Overview

Auto-SOW is an enterprise-grade FastAPI application that generates Statement of Work (SOW) and Minutes of Meeting (MOM) documents from meeting transcripts and screenshots using AI.

## System Architecture

```
┌─────────────────┐
│   Client App    │
│  (Web/Mobile)   │
└────────┬────────┘
         │ HTTP/JSON
         ▼
┌─────────────────┐
│  FastAPI Server │
│  (app/api.py)   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Agent Layer    │
│  (app/agent.py) │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   LLM API       │
│    (Gemini)     │
└─────────────────┘
```

## Components

### 1. API Layer (`app/api.py`)

**Responsibilities:**
- HTTP request handling
- Input validation via Pydantic models
- Response formatting (plain text and JSON)
- CORS handling
- Request logging

**Endpoints:**
- `GET /health` - Health check
- `POST /generate` - Generate SOW/MOM (plain text)
- `POST /generate/json` - Generate SOW/MOM (JSON)

**Middleware:**
- CORS middleware for cross-origin requests
- Request logging middleware
- Error handling middleware

### 2. Agent Layer (`app/agent.py`)

**Responsibilities:**
- LLM client initialization and configuration
- Prompt construction
- LLM API calls
- Response parsing
- Input validation
- Error handling

**Key Functions:**
- `_client()` - Create Gemini client
- `_validate_input()` - Validate meeting input
- `generate()` - Main generation function
- `_parse_four_blocks()` - Parse LLM response

### 3. Models (`app/models.py`)

**Pydantic Models:**
- `MeetingInput` - Request payload
- `TemplateFieldMap` - Template field definitions
- `EvidenceMapEntry` - Evidence mapping
- `GenerationResult` - Response payload

### 4. Prompts (`app/prompts.py`)

**Responsibilities:**
- Load agent rules from `.cursor/rules/`
- Build user prompts from meeting data
- Handle YAML frontmatter stripping

### 5. Configuration (`config.py`)

**Settings:**
- Gemini API configuration
- Model selection
- API version
- Logging level

### 6. Logging (`app/logging_config.py`)

**Features:**
- Structured logging to console and files
- Separate log files per component
- Configurable log levels
- Log rotation (via file management)

## Data Flow

### Request Flow

```
1. Client sends POST /generate
   ↓
2. API validates input (Pydantic)
   ↓
3. API calls agent.generate()
   ↓
4. Agent validates input
   ↓
5. Agent builds prompts (system + user)
   ↓
6. Agent calls LLM API
   ↓
7. LLM returns response
   ↓
8. Agent parses response into 4 blocks
   ↓
9. API formats response
   ↓
10. Client receives response
```

### Response Structure

The API returns one of two formats:

**Plain Text (`/generate`):**
```
STATUS: [HEADER]

---
BLOCK 1 — SOW Document
---
[SOW content]

---
BLOCK 2 — MOM Document
---
[MOM content]

---
BLOCK 3 — Reviewer Question List
---
[Questions]

---
BLOCK 4 — Internal Evidence Map
---
[JSON]
```

**JSON (`/generate/json`):**
```json
{
  "status_header": "STATUS: ...",
  "sow_document": "...",
  "mom_document": "...",
  "reviewer_question_list": "...",
  "evidence_map": [...],
  "insufficient_evidence": false,
  "insufficient_message": ""
}
```

## LLM Integration

### Prompt Structure

**System Prompt:**
- Loaded from `.cursor/rules/enterprise-meeting-documentation-agent.mdc`
- Contains agent rules, extraction guidelines, and anti-hallucination rules
- ~94 lines of instructions

**User Prompt:**
```
Generate the four required blocks from the following meeting evidence.

## Approval flag
approved_for_client: [true/false]

## Transcript
---
[transcript content]
---

## Screenshot OCR texts (in order)
### Screenshot 1
[OCR content]

## SOW template field names
- field1
- field2

## MOM template field names
- field1
- field2
```

### LLM Settings

- **Temperature:** 0.2 (low for consistency)
- **Model:** Configurable (default: gemini-2.5-flash)
- **Response Format:** Structured text with four blocks

### Error Handling

1. **Validation Errors:** Caught and returned as 400 errors
2. **LLM Errors:** Caught and returned as 500 errors
3. **Parsing Errors:** Gracefully handle malformed JSON
4. **Insufficient Evidence:** Detected and handled specially

## Security Considerations

### API Key Management
- Stored in environment variables
- Never logged or exposed
- Configurable via `.env` file

### Input Validation
- Pydantic models enforce schema
- Transcript cannot be empty
- Field validation on all inputs

### CORS
- Configurable origins (default: all)
- Can be restricted for production

### Rate Limiting
- Not implemented (can be added with middleware)
- Depends on deployment environment

## Deployment Architecture

### Docker Deployment

```
Docker Container
├── Python 3.11 runtime
├── Application code
├── Dependencies
└── Configuration
```

**Dockerfile Features:**
- Multi-stage build for smaller image
- Non-root user for security
- Health check endpoint
- Optimized layer caching

### Docker Compose

```
Services:
├── autosow (API server)
└── autosow-network (network)
```

**Volume Mounts:**
- Logs directory persisted

## Logging Strategy

### Log Levels

- **INFO:** Normal operations, request/response logging
- **WARNING:** Insufficient evidence, unusual patterns
- **ERROR:** Validation errors, LLM failures
- **DEBUG:** Detailed execution flow (development)

### Log Files

- `logs/app.log` - Application logs
- `logs/app.api.log` - API-specific logs
- `logs/app.agent.log` - Agent-specific logs
- `logs/uvicorn.access.log` - HTTP access logs
- `logs/uvicorn.error.log` - HTTP error logs

### Log Format

```
YYYY-MM-DD HH:MM:SS - logger_name - LEVEL - message
```

## Testing Architecture

### Test Structure

```
tests/
├── conftest.py           # Pytest fixtures
├── test_models.py        # Model validation tests
├── test_prompts.py       # Prompt building tests
├── test_agent.py         # Agent logic tests
├── test_api.py           # API endpoint tests
└── fixtures/
    ├── sample_meeting_transcript.txt
    ├── sample_sow_template.json
    └── sample_mom_template.json
```

### Test Coverage

- **Unit Tests:** Individual functions and classes
- **Integration Tests:** API endpoints
- **Mocking:** LLM calls mocked for tests
- **Fixtures:** Sample data for repeatable tests

## Performance Considerations

### Latency Sources

1. **LLM API Call:** ~1-10 seconds (depends on model)
2. **Response Parsing:** < 100ms
3. **Network Overhead:** ~50-200ms

### Optimization Opportunities

1. **Caching:** Cache similar transcripts (careful with privacy)
2. **Async/Await:** Already using async FastAPI
3. **Streaming:** Stream LLM responses (not implemented)
4. **Batch Processing:** Process multiple meetings (not implemented)

### Scalability

- **Horizontal Scaling:** Stateless design allows multiple instances
- **Load Balancing:** Can use nginx, AWS ALB, etc.
- **Rate Limiting:** Add middleware for production
- **Queue System:** Use Celery/Redis for async processing

## Future Enhancements

1. **Streaming Responses:** Stream LLM output for faster feedback
2. **Batch Processing:** Generate multiple SOW/MOMs in parallel
3. **Version History:** Track document revisions
4. **Webhook Integration:** Send results to external systems
5. **User Authentication:** Add API key authentication
6. **Audit Logging:** Detailed audit trail for compliance
7. **Custom Models:** Fine-tune models for specific industries
8. **Multi-language Support:** Support transcripts in other languages

## Technology Stack

- **Language:** Python 3.11+
- **Web Framework:** FastAPI
- **Server:** Uvicorn
- **Validation:** Pydantic
- **LLM Integration:** OpenAI SDK
- **Configuration:** python-dotenv
- **Testing:** pytest
- **Deployment:** Docker

## Compliance & Legal

### Data Privacy
- No data storage by default
- Transcript never logged
- LLM API handles data per provider's policy

### Audit Trail
- Evidence map provides traceability
- All sources referenced
- Confidence levels documented

### Anti-Hallucination
- Strict evidence-only extraction
- "Needs Confirmation" for missing data
- No fabrication of legal/financial terms
