"""Phase 13 .ringflow Workflow Portability: Single-File Export, Safe Import & Target-Profile Installation."""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import stat
import zipfile
from typing import Any

from fastapi import status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.core.exceptions import RingCraftAPIError
from backend.domain.enums import (
    AuditEventType,
    PackageValidationStatus,
    WorkflowSource,
    WorkflowStatus,
)
from backend.domain.identifiers import utc_now
from backend.repositories import (
    AuditLogRepository,
    EnvironmentBindingRepository,
    UserProfileRepository,
    WorkflowPackageRepository,
    WorkflowRepository,
    WorkflowVersionRepository,
)
from backend.schemas.cloud import _assert_cloud_safe_value
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.schemas.package import (
    PackageExportResponse,
    PackageImportResponse,
    PackageInstallResponse,
    RingflowPackageManifest,
    RingflowPackagePayload,
)
from backend.schemas.workflow import PortableWorkflowDefinition
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.adaptive_planner import AdaptiveWorkflowService
from backend.workflow.guarded_tools import TOOL_INPUT_SCHEMAS
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec
from backend.workflow.scanner_service import DeterministicScannerService

MAX_RINGFLOW_PACKAGE_BYTES = 2 * 1024 * 1024  # 2 MiB compressed
MAX_RINGFLOW_ENTRY_BYTES = 5 * 1024 * 1024    # 5 MiB uncompressed per entry
ALLOWED_ARCHIVE_ENTRIES = {"manifest.json", "workflow.json"}


class WorkflowPackageService:
    """Exports, validates, imports, and installs .ringflow packages without leaking secrets or grants."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.profiles = UserProfileRepository(session)
        self.bindings = EnvironmentBindingRepository(session)
        self.workflows = WorkflowRepository(session)
        self.versions = WorkflowVersionRepository(session)
        self.packages = WorkflowPackageRepository(session)
        self.audit = AuditLogRepository(session)
        self.domain = WorkflowDomainService(session)

    def _require_profile(self, profile_id: str) -> None:
        if self.profiles.get_by_id(profile_id) is None:
            raise RingCraftAPIError(
                code="PROFILE_NOT_FOUND",
                message="User profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    def export_ringflow(
        self,
        *,
        profile_id: str,
        workflow_version_id: str,
        package_name: str | None = None,
        request_id: str | None = None,
    ) -> PackageExportResponse:
        self._require_profile(profile_id)
        ver = self.versions.get_version(workflow_version_id)
        if ver is None:
            raise RingCraftAPIError(
                code="VERSION_NOT_FOUND",
                message="Workflow version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        wf = self.workflows.get_by_id(ver.workflow_id)
        if wf is None or wf.owner_profile_id != profile_id:
            raise RingCraftAPIError(
                code="VERSION_NOT_FOUND",
                message="Workflow version not found for this profile.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if ver.schema_version != "1.0.0":
            raise RingCraftAPIError(
                code="UNSUPPORTED_SCHEMA_VERSION",
                message=f"Unsupported schema_version '{ver.schema_version}'.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        steps_template = list(ver.workflow_definition.get("steps_template", []))
        tools = sorted({str(s.get("action", "")) for s in steps_template if s.get("action")})
        for t in tools:
            if t not in TOOL_INPUT_SCHEMAS:
                raise RingCraftAPIError(
                    code="UNSUPPORTED_TOOL",
                    message=f"Workflow contains unsupported tool '{t}'.",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )

        required_bindings = list(ver.workflow_definition.get("required_binding_keys", []))
        required_inputs = list((ver.input_schema or {}).get("required_inputs", []))
        expected_outputs = list((ver.output_schema or {}).get("expected_outputs", []))
        pkg_name = (package_name or wf.name).strip()

        try:
            portable = PortableWorkflowDefinition(
                schema_version="1.0.0",
                name=pkg_name,
                description=wf.description,
                category=wf.category,
                goal_template=ver.goal_template,
                required_binding_keys=required_bindings,
                steps_template=steps_template,
                input_schema=dict(ver.input_schema or {}),
                output_schema=dict(ver.output_schema or {}),
                permission_manifest=dict(ver.permission_manifest or {}),
                supported_languages=list(ver.supported_languages or ["en", "hi"]),
            )
            payload_obj = RingflowPackagePayload(
                portable_definition=portable,
                required_inputs=required_inputs,
                expected_outputs=expected_outputs,
            )
            workflow_bytes = json.dumps(
                payload_obj.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            content_checksum = hashlib.sha256(workflow_bytes).hexdigest()

            manifest_obj = RingflowPackageManifest(
                package_name=pkg_name,
                description=wf.description,
                category=wf.category,
                exported_at=utc_now(),
                content_checksum=content_checksum,
                supported_tools=tools,
                required_binding_keys=required_bindings,
                required_inputs=required_inputs,
                expected_outputs=expected_outputs,
                permission_manifest=dict(ver.permission_manifest or {}),
            )
            manifest_bytes = json.dumps(
                manifest_obj.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        except (ValidationError, ValueError) as exc:
            raise RingCraftAPIError(
                code="UNSAFE_PACKAGE_CONTENT",
                message=f"Workflow contains non-portable or unsafe data: {exc}",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            ) from exc

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", manifest_bytes)
            zf.writestr("workflow.json", workflow_bytes)
        archive_bytes = buf.getvalue()
        pkg_checksum = hashlib.sha256(archive_bytes).hexdigest()

        pkg_row = self.packages.create_metadata(
            workflow_version_id=ver.id,
            package_name=pkg_name,
            package_checksum=pkg_checksum,
            package_size_bytes=len(archive_bytes),
            package_format="ringcraft_internal",
            package_schema_version="1.0.0",
            storage_reference=f"{pkg_name}.ringflow",
            source_type="LOCAL",
            validation_status=PackageValidationStatus.VALIDATED,
        )

        return PackageExportResponse(
            package_id=pkg_row.id,
            workflow_version_id=ver.id,
            package_name=pkg_name,
            package_checksum=pkg_checksum,
            package_size_bytes=len(archive_bytes),
            package_base64=base64.b64encode(archive_bytes).decode("ascii"),
        )

    def _reject_package(self, code: str, message: str) -> RingCraftAPIError:
        return RingCraftAPIError(
            code=code,
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    def import_ringflow(
        self,
        *,
        profile_id: str,
        package_base64: str,
        source_type: str = "LOCAL",
        request_id: str | None = None,
    ) -> PackageImportResponse:
        self._require_profile(profile_id)

        try:
            raw_bytes = base64.b64decode(package_base64.encode("ascii"), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise self._reject_package("INVALID_PACKAGE_ENCODING", "Package is not valid base64.") from exc

        if len(raw_bytes) == 0 or len(raw_bytes) > MAX_RINGFLOW_PACKAGE_BYTES:
            raise self._reject_package(
                "PACKAGE_SIZE_INVALID",
                f"Package size must be between 1 and {MAX_RINGFLOW_PACKAGE_BYTES} bytes.",
            )

        pkg_checksum = hashlib.sha256(raw_bytes).hexdigest()

        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_bytes), "r")
        except (zipfile.BadZipFile, OSError) as exc:
            raise self._reject_package("INVALID_PACKAGE_ARCHIVE", "Package is not a valid .ringflow ZIP archive.") from exc

        with zf:
            infos = zf.infolist()
            names: set[str] = set()
            for info in infos:
                # Reject symlinks, traversal, absolute paths, backslashes, and extra entries
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise self._reject_package("UNSAFE_ARCHIVE_ENTRY", f"Symlink entry rejected: {info.filename}")
                if "\\" in info.filename or info.filename.startswith("/") or ".." in info.filename.split("/"):
                    raise self._reject_package("UNSAFE_ARCHIVE_ENTRY", f"Unsafe path in archive: {info.filename}")
                if info.filename not in ALLOWED_ARCHIVE_ENTRIES:
                    raise self._reject_package("UNSAFE_ARCHIVE_ENTRY", f"Unexpected entry in package: {info.filename}")
                if info.file_size > MAX_RINGFLOW_ENTRY_BYTES:
                    raise self._reject_package("PACKAGE_SIZE_INVALID", f"Entry '{info.filename}' exceeds size limit.")
                names.add(info.filename)

            if names != ALLOWED_ARCHIVE_ENTRIES:
                raise self._reject_package("MALFORMED_PACKAGE", "Package must contain manifest.json and workflow.json.")

            manifest_raw = zf.read("manifest.json")
            workflow_raw = zf.read("workflow.json")
            if len(manifest_raw) > MAX_RINGFLOW_ENTRY_BYTES or len(workflow_raw) > MAX_RINGFLOW_ENTRY_BYTES:
                raise self._reject_package("PACKAGE_SIZE_INVALID", "Decompressed entry exceeds limit.")

        try:
            manifest_dict = json.loads(manifest_raw.decode("utf-8"))
            workflow_dict = json.loads(workflow_raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._reject_package("MALFORMED_PACKAGE", "Package JSON is malformed.") from exc

        # Pre-check format/version before full model validation for clear error codes
        if manifest_dict.get("package_format") != "ringcraft_internal":
            raise self._reject_package("UNSUPPORTED_PACKAGE_FORMAT", "Unsupported package_format.")
        if manifest_dict.get("package_schema_version") != "1.0.0":
            raise self._reject_package("UNSUPPORTED_SCHEMA_VERSION", "Unsupported package_schema_version.")

        actual_content_checksum = hashlib.sha256(workflow_raw).hexdigest()
        if manifest_dict.get("content_checksum") != actual_content_checksum:
            raise self._reject_package(
                "PACKAGE_CHECKSUM_MISMATCH",
                "Package integrity verification failed (content_checksum mismatch).",
            )

        try:
            _assert_cloud_safe_value(manifest_dict, "manifest")
            _assert_cloud_safe_value(workflow_dict, "workflow")
            manifest = RingflowPackageManifest.model_validate(manifest_dict)
            payload = RingflowPackagePayload.model_validate(workflow_dict)
        except (ValidationError, ValueError) as exc:
            raise self._reject_package("UNSAFE_PACKAGE_CONTENT", f"Package failed safety/schema check: {exc}") from exc

        portable = payload.portable_definition
        for step in portable.steps_template:
            action = str(step.get("action", ""))
            if action not in TOOL_INPUT_SCHEMAS:
                raise self._reject_package("UNSUPPORTED_TOOL", f"Unsupported tool '{action}' in imported package.")

        # Persist workflow under the importing profile with ZERO inherited permission grants
        wf, ver = self.domain.create_workflow_with_initial_version(
            owner_profile_id=profile_id,
            name=portable.name,
            description=portable.description,
            category=portable.category,
            source=WorkflowSource.IMPORTED,
            schema_version=portable.schema_version,
            goal_template=portable.goal_template,
            workflow_definition={
                "required_binding_keys": portable.required_binding_keys,
                "steps_template": portable.steps_template,
            },
            input_schema=portable.input_schema,
            output_schema=portable.output_schema,
            permission_manifest=portable.permission_manifest,
            supported_languages=portable.supported_languages,
        )
        self.workflows.transition_status(wf.id, WorkflowStatus.ACTIVE)

        pkg_row = self.packages.create_metadata(
            workflow_version_id=ver.id,
            package_name=manifest.package_name,
            package_checksum=pkg_checksum,
            package_size_bytes=len(raw_bytes),
            package_format=manifest.package_format,
            package_schema_version=manifest.package_schema_version,
            storage_reference=f"{manifest.package_name}.ringflow",
            source_type=source_type,
            validation_status=PackageValidationStatus.VALIDATED,
        )
        pkg_row.imported_at = utc_now()
        self.session.flush()

        self.audit.append(
            event_type=AuditEventType.WORKFLOW_CREATED,
            workflow_run_id=None,
            profile_id=profile_id,
            message=f"Imported .ringflow package '{manifest.package_name}' as workflow '{wf.name}'.",
            structured_metadata={"package_id": pkg_row.id, "package_checksum": pkg_checksum},
            request_id=request_id,
        )

        req_perms = list((portable.permission_manifest or {}).get("requests", []))
        return PackageImportResponse(
            package_id=pkg_row.id,
            workflow_id=wf.id,
            workflow_version_id=ver.id,
            workflow_name=wf.name,
            package_checksum=pkg_checksum,
            validation_status=PackageValidationStatus.VALIDATED,
            required_binding_keys=portable.required_binding_keys,
            required_permissions_count=len(req_perms),
            inherited_permissions_count=0,
        )

    def install_workflow_for_profile(
        self,
        *,
        profile_id: str,
        workflow_version_id: str,
        goal_override: str | None = None,
        request_id: str | None = None,
    ) -> PackageInstallResponse:
        """Resolve local EnvironmentBindings for an imported workflow and create a draft ExecutionPlan (requires fresh consent)."""
        self._require_profile(profile_id)
        ver = self.versions.get_version(workflow_version_id)
        if ver is None:
            raise RingCraftAPIError(
                code="VERSION_NOT_FOUND",
                message="Workflow version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        wf = self.workflows.get_by_id(ver.workflow_id)
        if wf is None or wf.owner_profile_id != profile_id:
            raise RingCraftAPIError(
                code="VERSION_NOT_FOUND",
                message="Workflow version not found for this profile.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        required_keys = list(ver.workflow_definition.get("required_binding_keys", []))
        steps_template = list(ver.workflow_definition.get("steps_template", []))
        if not required_keys:
            refs: set[str] = set()
            for s in steps_template:
                for r in s.get("resource_references", []):
                    refs.add(str(r))
            required_keys = sorted(refs)

        user_bindings = {b.binding_key: b for b in self.bindings.list_by_profile(profile_id)}
        missing_bindings = [k for k in required_keys if k not in user_bindings]
        if missing_bindings:
            return PackageInstallResponse(
                status="clarification_required",
                workflow_version_id=ver.id,
                missing_bindings=missing_bindings,
                clarification_requirements=[
                    f"Configure local environment binding for '{k}' before installing." for k in missing_bindings
                ],
                requires_fresh_consent=True,
                inherited_permissions_count=0,
            )

        trusted_bindings = {
            k: TrustedResourceBinding(binding_key=k, local_root_path=user_bindings[k].local_reference)
            for k in required_keys
        }
        ctx = SecurityContext(
            application_mode="LOCAL",
            authenticated_local_profile_id=profile_id,
            workflow_version_id=ver.id,
            allowed_resource_bindings=trusted_bindings,
            approved_scope_references=list(trusted_bindings.keys()),
            request_id=request_id or "pkg-install",
        )
        scan_res, _ = DeterministicScannerService().scan_environment(context=ctx)

        planned_specs = [
            PlannedTaskSpec(
                step_key=str(s["step_key"]),
                sequence_number=int(s["sequence_number"]),
                action=s["action"],
                parameters=dict(s.get("parameters", {})),
                resource_references=list(s.get("resource_references", [])),
                dependency_keys=list(s.get("dependency_keys", [])),
                reasoning_summary=str(s.get("reasoning_summary", "")),
                expected_postconditions=list(s.get("expected_postconditions", [])),
            )
            for s in steps_template
        ]

        adapter = AdaptiveWorkflowService(session=self.session)
        outcome = adapter.adapt_and_plan_for_profile(
            profile_id=profile_id,
            workflow_version_id=ver.id,
            scanner_result=scan_res,
            llm_adapter=lambda _g, _p, _prefs, _s: DynamicPlanProposal(
                workflow_name=wf.name,
                goal_summary=goal_override or ver.goal_template,
                required_inputs=list((ver.input_schema or {}).get("required_inputs", [])),
                expected_outputs=list((ver.output_schema or {}).get("expected_outputs", [])),
                steps=planned_specs,
            ),
        )
        if outcome.status != "planned":
            return PackageInstallResponse(
                status=outcome.status,
                workflow_version_id=ver.id,
                clarification_requirements=outcome.clarification_requirements,
                requires_fresh_consent=True,
                inherited_permissions_count=0,
                errors=outcome.errors,
            )

        return PackageInstallResponse(
            status="planned",
            workflow_version_id=ver.id,
            execution_plan_id=outcome.execution_plan_id,
            plan_hash=outcome.plan_hash,
            requires_fresh_consent=True,
            inherited_permissions_count=0,
        )
