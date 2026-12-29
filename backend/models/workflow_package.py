"""WorkflowPackage internal metadata ORM model (no ZIP import/export or Rings claims)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.enums import PackageValidationStatus
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class WorkflowPackage(Base):
    __tablename__ = "workflow_packages"
    __table_args__ = (
        CheckConstraint(
            "validation_status IN ('PENDING_VALIDATION', 'VALIDATED', 'REJECTED', 'UNSUPPORTED')",
            name="ck_workflow_packages_val_status",
        ),
        CheckConstraint("package_size_bytes >= 0", name="ck_workflow_packages_size"),
        Index("ix_workflow_packages_version_id", "workflow_version_id"),
    )

    id: Mapped[UUIDPK]
    workflow_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_versions.id", ondelete="RESTRICT"), nullable=False
    )
    package_schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    package_name: Mapped[str] = mapped_column(String(160), nullable=False)
    package_format: Mapped[str] = mapped_column(String(64), default="ringcraft_internal", nullable=False)
    package_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    package_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    storage_reference: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="LOCAL", nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(32), default=PackageValidationStatus.PENDING_VALIDATION.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    imported_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    workflow_version = relationship("WorkflowVersion", back_populates="packages")
