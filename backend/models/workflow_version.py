"""Immutable WorkflowVersion ORM model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class WorkflowVersion(Base):
    __tablename__ = "workflow_versions"
    __table_args__ = (
        UniqueConstraint("workflow_id", "version_number", name="uq_workflow_versions_wf_ver"),
        CheckConstraint("version_number >= 1", name="ck_workflow_versions_ver_pos"),
        Index("ix_workflow_versions_content_hash", "content_hash"),
    )

    id: Mapped[UUIDPK]
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    goal_template: Mapped[str] = mapped_column(Text, nullable=False)
    workflow_definition: Mapped[dict] = mapped_column(JSON, nullable=False)
    input_schema: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_schema: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    permission_manifest: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    supported_languages: Mapped[list] = mapped_column(JSON, default=lambda: ["en"], nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    created_by_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )

    workflow = relationship("WorkflowDefinition", back_populates="versions")
    packages = relationship("WorkflowPackage", back_populates="workflow_version")
