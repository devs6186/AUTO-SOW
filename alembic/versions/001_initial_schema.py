"""Initial schema — all Phase-2 tables.

Revision ID: 001
Revises:
Create Date: 2026-03-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON, UUID

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────
    op.execute("CREATE TYPE user_role AS ENUM ('admin', 'project_manager', 'legal_reviewer')")
    op.execute("CREATE TYPE meeting_status AS ENUM ('scheduled', 'in_progress', 'capturing', 'processing', 'ready', 'failed')")
    op.execute("CREATE TYPE provider_type AS ENUM ('zoom', 'teams', 'google_meet')")
    op.execute("CREATE TYPE connection_provider_type AS ENUM ('zoom', 'teams', 'google_meet')")
    op.execute("CREATE TYPE document_type AS ENUM ('sow', 'mom', 'reviewer_questions', 'evidence_map')")
    op.execute("CREATE TYPE document_format AS ENUM ('docx', 'pdf', 'json', 'txt')")

    # ── organizations ──────────────────────────────────────────────────────────
    op.create_table(
        "organizations",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    # ── users ──────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("organization_id", UUID(as_uuid=False), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255)),
        sa.Column("role", sa.Enum("admin", "project_manager", "legal_reviewer", name="user_role"), nullable=False, server_default="project_manager"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_organization_id", "users", ["organization_id"])

    # ── template_sets ──────────────────────────────────────────────────────────
    op.create_table(
        "template_sets",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("organization_id", UUID(as_uuid=False), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sow_template_path", sa.String(1000)),
        sa.Column("mom_template_path", sa.String(1000)),
        sa.Column("sow_fields", JSON, server_default="[]"),
        sa.Column("mom_fields", JSON, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # ── meetings ───────────────────────────────────────────────────────────────
    op.create_table(
        "meetings",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("organization_id", UUID(as_uuid=False), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("template_set_id", UUID(as_uuid=False), sa.ForeignKey("template_sets.id"), nullable=True),
        sa.Column("provider_type", sa.Enum("zoom", "teams", "google_meet", name="provider_type")),
        sa.Column("provider_meeting_id", sa.String(500)),
        sa.Column("title", sa.String(500)),
        sa.Column("status", sa.Enum("scheduled","in_progress","capturing","processing","ready","failed", name="meeting_status"), nullable=False, server_default="scheduled"),
        sa.Column("recording_path", sa.String(1000)),
        sa.Column("transcript_path", sa.String(1000)),
        sa.Column("slides_path", sa.String(1000)),
        sa.Column("ocr_results", JSON, server_default="[]"),
        sa.Column("asr_transcript", sa.Text()),
        sa.Column("native_transcript", sa.Text()),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("error_message", sa.Text()),
    )
    op.create_index("ix_meetings_organization_id", "meetings", ["organization_id"])
    op.create_index("ix_meetings_status", "meetings", ["status"])
    op.create_index("ix_meetings_provider_meeting_id", "meetings", ["provider_meeting_id"])

    # ── processed_meetings ─────────────────────────────────────────────────────
    op.create_table(
        "processed_meetings",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("meeting_id", UUID(as_uuid=False), sa.ForeignKey("meetings.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("asr_latency_ms", sa.Float()),
        sa.Column("ocr_latency_ms", sa.Float()),
        sa.Column("llm_latency_ms", sa.Float()),
        sa.Column("total_latency_ms", sa.Float()),
        sa.Column("frames_extracted", sa.Integer(), server_default="0"),
        sa.Column("transcript_length", sa.Integer()),
        sa.Column("screenshot_count", sa.Integer()),
        sa.Column("approved_for_client", sa.Boolean(), server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # ── generated_documents ────────────────────────────────────────────────────
    op.create_table(
        "generated_documents",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("meeting_id", UUID(as_uuid=False), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_type", sa.Enum("sow","mom","reviewer_questions","evidence_map", name="document_type"), nullable=False),
        sa.Column("format", sa.Enum("docx","pdf","json","txt", name="document_format"), nullable=False),
        sa.Column("file_path", sa.String(1000)),
        sa.Column("status_header", sa.String(200)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_generated_documents_meeting_id", "generated_documents", ["meeting_id"])

    # ── provider_connections ───────────────────────────────────────────────────
    op.create_table(
        "provider_connections",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=False), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider_type", sa.Enum("zoom","teams","google_meet", name="connection_provider_type"), nullable=False),
        sa.Column("access_token", sa.Text()),
        sa.Column("refresh_token", sa.Text()),
        sa.Column("token_expires_at", sa.DateTime(timezone=True)),
        sa.Column("provider_user_id", sa.String(255)),
        sa.Column("provider_account_id", sa.String(255)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_provider_connections_user_id", "provider_connections", ["user_id"])


def downgrade() -> None:
    op.drop_table("provider_connections")
    op.drop_table("generated_documents")
    op.drop_table("processed_meetings")
    op.drop_table("meetings")
    op.drop_table("template_sets")
    op.drop_table("users")
    op.drop_table("organizations")

    op.execute("DROP TYPE IF EXISTS document_format")
    op.execute("DROP TYPE IF EXISTS document_type")
    op.execute("DROP TYPE IF EXISTS connection_provider_type")
    op.execute("DROP TYPE IF EXISTS provider_type")
    op.execute("DROP TYPE IF EXISTS meeting_status")
    op.execute("DROP TYPE IF EXISTS user_role")
