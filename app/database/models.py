"""SQLAlchemy ORM models for Auto-SOW Phase 2."""
import uuid
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


def _new_uuid() -> str:
    return str(uuid.uuid4())


# ── Enumerations ───────────────────────────────────────────────────────────────


class MeetingStatus(str, PyEnum):
    scheduled = "scheduled"
    in_progress = "in_progress"
    capturing = "capturing"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class UserRole(str, PyEnum):
    admin = "admin"
    project_manager = "project_manager"
    legal_reviewer = "legal_reviewer"


class ProviderType(str, PyEnum):
    zoom = "zoom"
    teams = "teams"
    google_meet = "google_meet"


class DocumentType(str, PyEnum):
    sow = "sow"
    mom = "mom"
    reviewer_questions = "reviewer_questions"
    evidence_map = "evidence_map"


class DocumentFormat(str, PyEnum):
    docx = "docx"
    pdf = "pdf"
    json = "json"
    txt = "txt"


# ── ORM Models ─────────────────────────────────────────────────────────────────


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    users = relationship("User", back_populates="organization", lazy="selectin")
    meetings = relationship("Meeting", back_populates="organization", lazy="selectin")
    template_sets = relationship("TemplateSet", back_populates="organization", lazy="selectin")


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    organization_id = Column(
        UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    role = Column(Enum(UserRole, name="user_role"), default=UserRole.project_manager, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    organization = relationship("Organization", back_populates="users")
    provider_connections = relationship("ProviderConnection", back_populates="user", lazy="selectin")


class TemplateSet(Base):
    __tablename__ = "template_sets"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    organization_id = Column(
        UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = Column(String(255), nullable=False)
    sow_template_path = Column(String(1000))
    mom_template_path = Column(String(1000))
    sow_fields = Column(JSON, default=list)   # List[str]
    mom_fields = Column(JSON, default=list)   # List[str]
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    organization = relationship("Organization", back_populates="template_sets")


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    organization_id = Column(
        UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_set_id = Column(UUID(as_uuid=False), ForeignKey("template_sets.id"), nullable=True)
    provider_type = Column(Enum(ProviderType, name="provider_type"))
    provider_meeting_id = Column(String(500), index=True)
    title = Column(String(500))
    status = Column(
        Enum(MeetingStatus, name="meeting_status"),
        default=MeetingStatus.scheduled,
        nullable=False,
        index=True,
    )

    # Media storage paths
    recording_path = Column(String(1000))
    transcript_path = Column(String(1000))
    slides_path = Column(String(1000))

    # Processed data
    ocr_results = Column(JSON, default=list)   # List[str]
    asr_transcript = Column(Text)
    native_transcript = Column(Text)

    # Timestamps
    scheduled_at = Column(DateTime(timezone=True))
    started_at = Column(DateTime(timezone=True))
    ended_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Error tracking
    error_message = Column(Text)

    organization = relationship("Organization", back_populates="meetings")
    documents = relationship("GeneratedDocument", back_populates="meeting", lazy="selectin")
    processed = relationship("ProcessedMeeting", back_populates="meeting", uselist=False, lazy="selectin")
    template_set = relationship("TemplateSet")


class ProcessedMeeting(Base):
    __tablename__ = "processed_meetings"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    meeting_id = Column(
        UUID(as_uuid=False), ForeignKey("meetings.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    # Latency metrics
    asr_latency_ms = Column(Float)
    ocr_latency_ms = Column(Float)
    llm_latency_ms = Column(Float)
    total_latency_ms = Column(Float)
    frames_extracted = Column(Integer, default=0)

    # Agent input audit snapshot
    transcript_length = Column(Integer)
    screenshot_count = Column(Integer)
    approved_for_client = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    meeting = relationship("Meeting", back_populates="processed")


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    meeting_id = Column(
        UUID(as_uuid=False), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type = Column(Enum(DocumentType, name="document_type"), nullable=False)
    format = Column(Enum(DocumentFormat, name="document_format"), nullable=False)
    file_path = Column(String(1000))
    status_header = Column(String(200))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    meeting = relationship("Meeting", back_populates="documents")


class ProviderConnection(Base):
    __tablename__ = "provider_connections"

    id = Column(UUID(as_uuid=False), primary_key=True, default=_new_uuid)
    user_id = Column(
        UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_type = Column(Enum(ProviderType, name="connection_provider_type"), nullable=False)
    access_token = Column(Text)       # store encrypted in production
    refresh_token = Column(Text)      # store encrypted in production
    token_expires_at = Column(DateTime(timezone=True))
    provider_user_id = Column(String(255))
    provider_account_id = Column(String(255))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="provider_connections")
