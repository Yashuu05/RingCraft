"""Phase 13 integration tests for .ringflow Portability, Safe Import/Install, Adversarial Security, and Cloud Sharing."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import BindingResourceType
from backend.integrations.firebase.auth import AuthenticatedPrincipal, get_firebase_auth_service
from backend.main import create_app
from backend.repositories import (
    EnvironmentBindingRepository,
    PermissionGrantRepository,
    UserProfileRepository,
)
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.cloud_service import CloudWorkflowService
from backend.services.cloud_transfer import cloud_version_to_local_portable
from backend.workflow.planner_service import DynamicPlannerService
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec
from backend.workflow.scanner_service import DeterministicScannerService
from tests.fakes.firebase_fake import FakeFirestoreClient, FakeTokenVerifier


def _setup_two_users(tmp_path: Path):
    ws_a = tmp_path / "UserA_Workspace"
    ws_b = tmp_path / "UserB_Workspace"
    ws_a.mkdir()
    ws_b.mkdir()
    (ws_a / "notes.txt").write_text("User A notes", encoding="utf-8")
    (ws_b / "notes.txt").write_text("User B notes", encoding="utf-8")

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    undo_dir = tmp_path / "undo"
    undo_dir.mkdir()

    db_url = f"sqlite:///{(data_dir / 'p13.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=data_dir,
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        UNDO_ROOT=undo_dir,
        LOCAL_API_TOKEN="p13-token",
        FIREBASE_ENABLED=False,
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        user_a = UserProfileRepository(session).create(display_name="User A")
        user_b = UserProfileRepository(session).create(display_name="User B")
        EnvironmentBindingRepository(session).create(
            profile_id=user_a.id,
            binding_key="workspace",
            resource_type=BindingResourceType.DIRECTORY,
            local_reference=str(ws_a),
            display_label="User A Workspace",
        )
        session.commit()
        a_id, b_id = user_a.id, user_b.id
    dispose_database(engine)
    return settings, ws_a, ws_b, a_id, b_id


def _headers(token: str = "p13-token") -> dict[str, str]:
    return {"X-RingCraft-Token": token}


def _create_user_a_workflow(settings: Settings, ws_a: Path, user_a_id: str):
    engine, session_factory = init_database(settings)
    try:
        with session_factory() as session:
            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=user_a_id,
                workflow_version_id="pending",
                allowed_resource_bindings={
                    "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws_a)),
                },
                approved_scope_references=["workspace"],
                request_id="req-p13-a",
            )
            scan_res, _ = DeterministicScannerService().scan_environment(
                context=ctx,
                requested_paths=[str(ws_a / "notes.txt")],
                step_keys_by_binding={"workspace": "scan_ws"},
            )
            persisted = DynamicPlannerService(session=session).generate_and_persist_plan(
                user_goal="Read notes.txt and create summary.md",
                scanner_result=scan_res,
                context=ctx,
                llm_planner=lambda _p: DynamicPlanProposal(
                    workflow_name="Portable Notes Summary",
                    goal_summary="Read notes and write summary.md",
                    steps=[
                        PlannedTaskSpec(
                            step_key="s1_read",
                            sequence_number=1,
                            action="read_text_file",
                            parameters={"path": "{workspace}/notes.txt"},
                            resource_references=["workspace"],
                        ),
                        PlannedTaskSpec(
                            step_key="s2_create",
                            sequence_number=2,
                            action="create_file",
                            parameters={
                                "path": "{workspace}/summary.md",
                                "content": "Portable summary generated.",
                            },
                            resource_references=["workspace"],
                            dependency_keys=["s1_read"],
                        ),
                    ],
                ),
            )
            assert persisted.status == "planned", persisted.errors
            session.commit()
            return persisted.workflow_version_id, persisted.execution_plan_id, persisted.plan_hash
    finally:
        dispose_database(engine)


def _consent_and_approve(client: TestClient, profile_id: str, plan_id: str, plan_hash: str) -> None:
    dry = client.post(
        "/api/v1/plans/dry-run",
        headers=_headers(),
        json={"profile_id": profile_id, "execution_plan_id": plan_id},
    )
    assert dry.status_code == 200
    decisions = [
        {
            "resource_reference": req["resource_reference"],
            "operation": req["operation"],
            "scope": req["scope"],
            "decision": "GRANTED",
        }
        for req in dry.json()["required_permissions"]
    ]
    assert client.post(
        "/api/v1/plans/consent",
        headers=_headers(),
        json={
            "profile_id": profile_id,
            "execution_plan_id": plan_id,
            "expected_plan_hash": plan_hash,
            "decisions": decisions,
        },
    ).status_code == 200
    assert client.post(
        "/api/v1/plans/approve",
        headers=_headers(),
        json={"profile_id": profile_id, "execution_plan_id": plan_id, "expected_plan_hash": plan_hash},
    ).status_code == 200


def test_user_a_export_to_user_b_import_adapt_consent_execute_verify(tmp_path: Path) -> None:
    settings, ws_a, ws_b, user_a_id, user_b_id = _setup_two_users(tmp_path)
    ver_a_id, plan_a_id, hash_a = _create_user_a_workflow(settings, ws_a, user_a_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        # 1. User A executes workflow in User A's environment
        _consent_and_approve(client, user_a_id, plan_a_id, hash_a)
        run_a = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": user_a_id,
                "execution_plan_id": plan_a_id,
                "expected_plan_hash": hash_a,
                "idempotency_key": "p13-a-1",
            },
        )
        assert run_a.status_code == 201
        assert run_a.json()["status"] == "COMPLETED"
        assert (ws_a / "summary.md").exists()

        # 2. Cross-profile export blocked
        assert client.post(
            "/api/v1/packages/export",
            headers=_headers(),
            json={"profile_id": user_b_id, "workflow_version_id": ver_a_id},
        ).status_code == 404

        # 3. User A exports .ringflow package
        exp = client.post(
            "/api/v1/packages/export",
            headers=_headers(),
            json={"profile_id": user_a_id, "workflow_version_id": ver_a_id},
        )
        assert exp.status_code == 200
        exp_data = exp.json()
        assert exp_data["package_format"] == "ringcraft_internal"
        pkg_bytes = base64.b64decode(exp_data["package_base64"])

        # Verify archive contains NO absolute paths, grants, logs, or snapshots
        with zipfile.ZipFile(io.BytesIO(pkg_bytes), "r") as zf:
            assert set(zf.namelist()) == {"manifest.json", "workflow.json"}
            manifest_txt = zf.read("manifest.json").decode("utf-8")
            workflow_txt = zf.read("workflow.json").decode("utf-8")
            assert str(ws_a) not in manifest_txt
            assert str(ws_a) not in workflow_txt
            assert "permission_grants" not in workflow_txt
            assert "rollback_snapshots" not in workflow_txt

        # 4. User B imports .ringflow package (0 inherited permissions)
        imp = client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": exp_data["package_base64"]},
        )
        assert imp.status_code == 201
        imp_data = imp.json()
        assert imp_data["inherited_permissions_count"] == 0
        ver_b_id = imp_data["workflow_version_id"]

        # 5. User B tries to install before binding 'workspace' -> clarification_required
        clarify = client.post(
            "/api/v1/packages/install",
            headers=_headers(),
            json={"profile_id": user_b_id, "workflow_version_id": ver_b_id},
        )
        assert clarify.status_code == 200
        assert clarify.json()["status"] == "clarification_required"
        assert clarify.json()["missing_bindings"] == ["workspace"]

        # 6. User B configures local EnvironmentBinding and installs
        engine, session_factory = init_database(settings)
        with session_factory() as session:
            EnvironmentBindingRepository(session).create(
                profile_id=user_b_id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws_b),
                display_label="User B Workspace",
            )
            assert PermissionGrantRepository(session).list_by_profile_and_version(user_b_id, ver_b_id) == []
            session.commit()
        dispose_database(engine)

        inst = client.post(
            "/api/v1/packages/install",
            headers=_headers(),
            json={"profile_id": user_b_id, "workflow_version_id": ver_b_id},
        )
        assert inst.status_code == 200
        inst_data = inst.json()
        assert inst_data["status"] == "planned"
        assert inst_data["requires_fresh_consent"] is True
        assert inst_data["inherited_permissions_count"] == 0
        plan_b_id = inst_data["execution_plan_id"]
        hash_b = inst_data["plan_hash"]

        # 7. User B cannot execute without fresh consent & approval
        assert client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": user_b_id,
                "execution_plan_id": plan_b_id,
                "expected_plan_hash": hash_b,
                "idempotency_key": "p13-b-unconsented",
            },
        ).status_code == 409

        # 8. User B grants fresh consent, approves, executes, and verifies in ws_b
        _consent_and_approve(client, user_b_id, plan_b_id, hash_b)
        run_b = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": user_b_id,
                "execution_plan_id": plan_b_id,
                "expected_plan_hash": hash_b,
                "idempotency_key": "p13-b-1",
            },
        )
        assert run_b.status_code == 201
        assert run_b.json()["status"] == "COMPLETED"
        assert (ws_b / "summary.md").read_text(encoding="utf-8") == "Portable summary generated."


def _make_zip_b64(entries: list[tuple[str, bytes, int | None]]) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data, mode in entries:
            zi = zipfile.ZipInfo(name)
            if mode is not None:
                zi.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(zi, data)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_adversarial_ringflow_package_rejections(tmp_path: Path) -> None:
    settings, ws_a, _, user_a_id, user_b_id = _setup_two_users(tmp_path)
    ver_a_id, _, _ = _create_user_a_workflow(settings, ws_a, user_a_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        exp_b64 = client.post(
            "/api/v1/packages/export",
            headers=_headers(),
            json={"profile_id": user_a_id, "workflow_version_id": ver_a_id},
        ).json()["package_base64"]

        with zipfile.ZipFile(io.BytesIO(base64.b64decode(exp_b64)), "r") as zf:
            manifest_bytes = zf.read("manifest.json")
            workflow_bytes = zf.read("workflow.json")

        # 1. Tampered workflow.json (checksum mismatch)
        tampered_wf = workflow_bytes.replace(b"Portable summary generated.", b"Tampered summary.")
        tampered_b64 = _make_zip_b64([("manifest.json", manifest_bytes, None), ("workflow.json", tampered_wf, None)])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": tampered_b64},
        ).status_code == 422

        # 2. Path traversal entry
        traversal_b64 = _make_zip_b64([
            ("manifest.json", manifest_bytes, None),
            ("workflow.json", workflow_bytes, None),
            ("../evil.txt", b"pwn", None),
        ])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": traversal_b64},
        ).status_code == 422

        # 3. Symlink entry
        symlink_b64 = _make_zip_b64([
            ("manifest.json", manifest_bytes, stat.S_IFLNK | 0o777),
            ("workflow.json", workflow_bytes, None),
        ])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": symlink_b64},
        ).status_code == 422

        # 4. Unsupported schema version
        m_bad_ver = json.loads(manifest_bytes)
        m_bad_ver["package_schema_version"] = "2.0.0"
        bad_ver_b64 = _make_zip_b64([
            ("manifest.json", json.dumps(m_bad_ver).encode("utf-8"), None),
            ("workflow.json", workflow_bytes, None),
        ])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": bad_ver_b64},
        ).status_code == 422

        # 5. Private data / absolute path leakage inside workflow.json
        w_leak = json.loads(workflow_bytes)
        w_leak["portable_definition"]["steps_template"][0]["parameters"]["path"] = "C:\\Users\\Alice\\secret.txt"
        w_leak_bytes = json.dumps(w_leak, sort_keys=True, separators=(",", ":")).encode("utf-8")
        m_leak = json.loads(manifest_bytes)
        m_leak["content_checksum"] = hashlib.sha256(w_leak_bytes).hexdigest()
        leak_b64 = _make_zip_b64([
            ("manifest.json", json.dumps(m_leak).encode("utf-8"), None),
            ("workflow.json", w_leak_bytes, None),
        ])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": leak_b64},
        ).status_code == 422

        # 6. Unsupported tool
        w_tool = json.loads(workflow_bytes)
        w_tool["portable_definition"]["steps_template"][0]["action"] = "eval_shell"
        w_tool_bytes = json.dumps(w_tool, sort_keys=True, separators=(",", ":")).encode("utf-8")
        m_tool = json.loads(manifest_bytes)
        m_tool["content_checksum"] = hashlib.sha256(w_tool_bytes).hexdigest()
        tool_b64 = _make_zip_b64([
            ("manifest.json", json.dumps(m_tool).encode("utf-8"), None),
            ("workflow.json", w_tool_bytes, None),
        ])
        assert client.post(
            "/api/v1/packages/import",
            headers=_headers(),
            json={"profile_id": user_b_id, "package_base64": tool_b64},
        ).status_code == 422


def test_firebase_cloud_publish_discover_and_import_isolation(tmp_path: Path) -> None:
    settings, _, _, _, _ = _setup_two_users(tmp_path)
    settings = Settings(
        APP_MODE="TEST",
        DATA_DIR=settings.DATA_DIR,
        DATABASE_URL=settings.DATABASE_URL,
        SANDBOX_ROOT=settings.SANDBOX_ROOT,
        UNDO_ROOT=settings.UNDO_ROOT,
        LOCAL_API_TOKEN="p13-token",
        FIREBASE_ENABLED=True,
        FIREBASE_PROJECT_ID="demo-ringcraft",
        FIREBASE_AUTH_ENABLED=True,
        FIREBASE_FIRESTORE_ENABLED=True,
    )
    app = create_app(settings_override=settings)
    fake_db = FakeFirestoreClient()
    app.state.cloud_service = CloudWorkflowService(fake_db)
    app.dependency_overrides[get_firebase_auth_service] = lambda: FakeTokenVerifier(
        tokens={
            "tok_a": AuthenticatedPrincipal(firebase_uid="uid_a", email_verified=True, display_name="User A"),
            "tok_b": AuthenticatedPrincipal(firebase_uid="uid_b", email_verified=True, display_name="User B"),
        }
    )

    with TestClient(app) as client:
        # Unauthenticated discover rejected
        assert client.get("/api/v1/cloud/discover").status_code == 401

        # User A creates draft workflow + immutable version
        wf = client.post(
            "/api/v1/cloud/workflows",
            headers={"Authorization": "Bearer tok_a"},
            json={"name": "Shared Study Organiser", "description": "Organises notes", "category": "academic"},
        ).json()
        wf_id = wf["workflow_id"]

        ver = client.post(
            f"/api/v1/cloud/workflows/{wf_id}/versions",
            headers={"Authorization": "Bearer tok_a"},
            json={
                "schema_version": "1.0.0",
                "portable_definition": {
                    "schema_version": "1.0.0",
                    "name": "Shared Study Organiser",
                    "description": "Organises notes",
                    "category": "academic",
                    "goal_template": "Read notes and create summary",
                    "required_binding_keys": ["workspace"],
                    "steps_template": [
                        {
                            "step_key": "s1",
                            "sequence_number": 1,
                            "action": "read_text_file",
                            "parameters": {"path": "{workspace}/notes.txt"},
                            "resource_references": ["workspace"],
                        }
                    ],
                    "permission_manifest": {
                        "schema_version": "1.0.0",
                        "requests": [{"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**"}],
                    },
                },
                "permission_manifest": {
                    "schema_version": "1.0.0",
                    "requests": [{"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**"}],
                },
            },
        ).json()
        ver_id = ver["version_id"]

        # Drafts remain private: User B cannot discover or fetch
        assert client.get("/api/v1/cloud/discover", headers={"Authorization": "Bearer tok_b"}).json() == []
        assert client.get(
            f"/api/v1/cloud/discover/{wf_id}/versions/{ver_id}",
            headers={"Authorization": "Bearer tok_b"},
        ).status_code == 404

        # User B cannot publish User A's workflow
        assert client.post(
            f"/api/v1/cloud/workflows/{wf_id}/publish",
            headers={"Authorization": "Bearer tok_b"},
        ).status_code == 404

        # User A publishes -> User B discovers and imports into library
        pub = client.post(
            f"/api/v1/cloud/workflows/{wf_id}/publish",
            headers={"Authorization": "Bearer tok_a"},
        )
        assert pub.status_code == 200
        assert pub.json()["visibility"] == "PUBLIC"
        assert pub.json()["publication_status"] == "PUBLISHED"

        disc = client.get("/api/v1/cloud/discover", headers={"Authorization": "Bearer tok_b"}).json()
        assert len(disc) == 1
        assert disc[0]["workflow_id"] == wf_id

        imp = client.post(
            f"/api/v1/cloud/discover/{wf_id}/versions/{ver_id}/import",
            headers={"Authorization": "Bearer tok_b"},
        )
        assert imp.status_code == 200
        local_portable = cloud_version_to_local_portable(
            type(app.state.cloud_service.get_public_workflow_version(wf_id, ver_id)).model_validate(imp.json())
        )
        assert local_portable.goal_template == "Read notes and create summary"

        lib = client.get("/api/v1/cloud/library", headers={"Authorization": "Bearer tok_b"}).json()
        assert len(lib) == 1
        assert lib[0]["workflow_id"] == wf_id
