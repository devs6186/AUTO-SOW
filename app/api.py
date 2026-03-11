"""FastAPI app for the Meeting Documentation Agent."""
import json
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.agent import generate
from app.logging_config import get_logger
from app.models import EvidenceMapEntry, GenerationResult, MeetingInput

# Phase-2 routers
from app.routers import auth, providers, meetings, templates, documents
from app.utils.metrics import get_snapshot

logger = get_logger("app.api")

app = FastAPI(
    title="Auto-SOW",
    description="Enterprise Meeting Documentation Agent — SOW and MOM from meeting evidence",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Phase-2 routers
app.include_router(auth.router)
app.include_router(providers.router)
app.include_router(meetings.router)
app.include_router(templates.router)
app.include_router(documents.router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    logger.info(f"{request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"{request.method} {request.url.path} - Status: {response.status_code}")
    return response


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0"}


@app.get("/metrics")
def metrics():
    """Expose in-process counters and latency percentiles."""
    return get_snapshot()


@app.post("/generate", response_class=PlainTextResponse)
def generate_documents(input_data: MeetingInput) -> str:
    """
    Generate the four required blocks: SOW, MOM, Reviewer Question List, Evidence Map.
    Returns plain text in the required format (no extra commentary).
    """
    try:
        logger.info("Processing /generate request")
        result = generate(input_data)
    except ValueError as e:
        logger.error(f"Validation error in /generate: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error in /generate: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    if result.insufficient_evidence:
        logger.warning("Insufficient evidence for SOW/MOM generation")
        return result.insufficient_message

    logger.info("Successfully generated SOW/MOM documents")
    lines = [
        result.status_header,
        "",
        "---",
        "BLOCK 1 — SOW Document (template-filled)",
        "---",
        result.sow_document,
        "",
        "---",
        "BLOCK 2 — MOM Document (template-filled)",
        "---",
        result.mom_document,
        "",
        "---",
        "BLOCK 3 — Reviewer Question List",
        "---",
        result.reviewer_question_list,
        "",
        "---",
        "BLOCK 4 — Internal Evidence Map (structured JSON)",
        "---",
        _evidence_map_json(result.evidence_map),
    ]
    return "\n".join(lines)


def _evidence_map_json(entries: list[EvidenceMapEntry]) -> str:
    data = [
        {
            "field_name": e.field_name,
            "extracted_value": e.extracted_value,
            "transcript_quote": e.transcript_quote,
            "transcript_line_ref": e.transcript_line_ref,
            "screenshot_ref_id": e.screenshot_ref_id,
            "confidence": e.confidence,
        }
        for e in entries
    ]
    return json.dumps(data, indent=2)


@app.post("/generate/json", response_model=GenerationResult)
def generate_documents_json(input_data: MeetingInput) -> GenerationResult:
    """Same as /generate but returns structured JSON (all four blocks + status)."""
    try:
        logger.info("Processing /generate/json request")
        result = generate(input_data)
        logger.info("Successfully generated SOW/MOM documents in JSON format")
        return result
    except ValueError as e:
        logger.error(f"Validation error in /generate/json: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error in /generate/json: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Mount the static frontend mapping to '/'
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
