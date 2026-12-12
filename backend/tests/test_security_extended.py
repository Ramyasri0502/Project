from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.audit_log import AuditAction, AuditLog
from app.models.document import Document
from app.models.session import UserSession
from app.services.audit import record_audit_event, verify_audit_chain
from tests.conftest import create_admin_and_login, register_and_login

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def test_unauthenticated_access_rejected(client_factory):
    client = client_factory()
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/documents/mine").status_code == 401
    assert client.get("/api/audit").status_code == 401
    assert client.post("/api/documents/upload").status_code == 401


def test_expired_session_rejected(client_factory, db_session):
    client = client_factory()
    user, _ = register_and_login(
        client, email="expired@example.com", full_name="Expired User"
    )

    session_row = db_session.execute(
        select(UserSession).where(UserSession.user_id == uuid.UUID(user["id"]))
    ).scalar_one()
    session_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/documents/mine").status_code == 401


def test_invalid_file_uploads_rejected(client_factory):
    client = client_factory()
    _, csrf = register_and_login(
        client, email="uploader@example.com", full_name="Uploader"
    )

    # Disallowed extension
    resp_exe = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert resp_exe.status_code == 400

    # Extension/MIME mismatch
    resp_mime = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("fake.pdf", VALID_PDF, "text/plain")},
    )
    assert resp_mime.status_code == 400

    # Spoofed magic bytes (claims PDF, actually HTML script)
    resp_sig = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("xss.pdf", b"<script>alert(1)</script>", "application/pdf")},
    )
    assert resp_sig.status_code == 400

    # Oversized file rejected (respecting configurable MAX_FILE_SIZE_BYTES)
    from app.config import get_settings

    max_size = get_settings().MAX_FILE_SIZE_BYTES
    oversized = b"%PDF-1.4\n" + (b"A" * max_size)
    resp_big = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert resp_big.status_code == 413


def test_sql_injection_attempts_safe(client_factory):
    client = client_factory()
    register_and_login(client, email="victim@example.com", full_name="Victim")

    sqli_login = client.post(
        "/api/auth/login",
        json={"email": "' OR '1'='1", "password": "' OR '1'='1"},
    )
    assert sqli_login.status_code == 422 or sqli_login.status_code == 401

    client_authed = client_factory()
    _, csrf = register_and_login(
        client_authed, email="normal@example.com", full_name="Normal"
    )
    resp = client_authed.get(
        "/api/auth/users/lookup",
        params={"email": "victim@example.com' OR '1'='1"},
    )
    assert resp.status_code == 404


def test_csrf_protection_enforced(client_factory):
    client = client_factory()
    _, csrf = register_and_login(
        client, email="csrf@example.com", full_name="CSRF User"
    )

    # Missing CSRF header on upload
    no_csrf = client.post(
        "/api/documents/upload",
        files={"file": ("doc.pdf", VALID_PDF, "application/pdf")},
    )
    assert no_csrf.status_code == 403

    # Wrong CSRF header on logout
    bad_csrf = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert bad_csrf.status_code == 403

    # Valid CSRF header succeeds
    ok_logout = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_logout.status_code == 204


def test_privilege_escalation_and_admin_rbac(client_factory, db_session):
    client_user = client_factory()
    # Self-registration cannot supply role=ADMIN.
    reg_resp = client_user.post(
        "/api/auth/register",
        json={
            "email": "attacker@example.com",
            "full_name": "Attacker",
            "password": "Password123!",
            "role": "ADMIN",
        },
    )
    assert reg_resp.status_code == 201
    assert reg_resp.json()["user"]["role"] == "USER"

    # Regular user blocked from admin endpoints.
    assert client_user.get("/api/admin/users").status_code == 403
    assert client_user.get("/api/admin/documents").status_code == 403

    # Real admin succeeds and writes ADMIN_ACTION audit record.
    client_admin = client_factory()
    create_admin_and_login(db_session, client_admin)
    assert client_admin.get("/api/admin/users").status_code == 200

    admin_logs = (
        db_session.execute(
            select(AuditLog).where(AuditLog.action == AuditAction.ADMIN_ACTION.value)
        )
        .scalars()
        .all()
    )
    assert len(admin_logs) == 1


def test_duplicate_active_share_prevented(client_factory):
    client_a = client_factory()
    client_b = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="dup_a@example.com", full_name="Dup A"
    )
    register_and_login(client_b, email="dup_b@example.com", full_name="Dup B")

    doc = client_a.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf_a},
        files={"file": ("dup.pdf", VALID_PDF, "application/pdf")},
    ).json()

    first = client_a.post(
        f"/api/documents/{doc['id']}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "dup_b@example.com", "permission": "VIEW"},
    )
    assert first.status_code == 201

    second = client_a.post(
        f"/api/documents/{doc['id']}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "dup_b@example.com", "permission": "DOWNLOAD"},
    )
    assert second.status_code == 409


def test_concurrent_audit_writes_preserve_hash_chain(db_session, test_engine):
    SessionMaker = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)

    def _worker(idx: int) -> None:
        with SessionMaker() as s:
            record_audit_event(
                s,
                actor_user_id=None,
                action=AuditAction.VIEW,
                details=f"concurrent-worker-{idx}",
            )
            s.commit()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(_worker, range(12)))

    verification = verify_audit_chain(db_session)
    assert verification.valid is True
    assert verification.total_entries == 12


def test_transaction_rollback_when_audit_fails(db_session, monkeypatch, client_factory):
    client = client_factory()
    _, csrf = register_and_login(
        client, email="txfail@example.com", full_name="Tx Fail"
    )

    from app.routers import documents as docs_router

    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated audit write failure")

    monkeypatch.setattr(docs_router, "record_audit_event", _boom)

    try:
        client.post(
            "/api/documents/upload",
            headers={"X-CSRF-Token": csrf},
            files={"file": ("atomic.pdf", VALID_PDF, "application/pdf")},
        )
    except RuntimeError:
        pass

    # Document must NOT be committed if audit write failed.
    docs = db_session.execute(select(Document)).scalars().all()
    assert len(docs) == 0


def test_pdf_upload_view_download_delete_workflow(client_factory):
    """End-to-end private PDF (<10MB) upload, listing, view, download, and delete."""
    client = client_factory()
    _, csrf = register_and_login(
        client, email="pdfuser@example.com", full_name="PDF User"
    )

    upload_resp = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("sample.pdf", VALID_PDF, "application/pdf")},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    doc = upload_resp.json()
    assert doc["original_filename"] == "sample.pdf"
    assert "storage_path" not in doc

    mine = client.get("/api/documents/mine")
    assert mine.status_code == 200
    assert len(mine.json()) == 1

    view_resp = client.get(f"/api/documents/{doc['id']}/view")
    assert view_resp.status_code == 200
    assert view_resp.content == VALID_PDF

    dl_resp = client.get(f"/api/documents/{doc['id']}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.content == VALID_PDF

    del_resp = client.delete(
        f"/api/documents/{doc['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert del_resp.status_code == 204


def test_missing_supabase_storage_config_returns_503_with_cors(
    client_factory, monkeypatch
):
    """Missing Supabase storage credentials must return structured 503 with CORS headers."""
    client = client_factory()
    _, csrf = register_and_login(
        client, email="supamiss@example.com", full_name="Supa Miss"
    )

    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")

    resp = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:5173"},
        files={"file": ("sample.pdf", VALID_PDF, "application/pdf")},
    )
    assert resp.status_code == 503
    assert "Private storage is not configured" in resp.json()["detail"]
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_supabase_sb_secret_key_omits_bearer_authorization_header():
    """New sb_secret_ keys must only set apikey (sending Bearer triggers 400 Invalid JWT)."""
    from app.services.storage import SupabasePrivateStorage

    secret_storage = SupabasePrivateStorage(
        url="https://example.supabase.co/",
        service_role_key="sb_secret_dummy_opaque_key",
        bucket="trustvault-private",
    )
    headers_secret = secret_storage._headers({"Content-Type": "application/pdf"})
    assert headers_secret["apikey"] == "sb_secret_dummy_opaque_key"
    assert "Authorization" not in headers_secret
    assert (
        secret_storage._object_url("docs/abc.pdf")
        == "https://example.supabase.co/storage/v1/object/trustvault-private/docs/abc.pdf"
    )

    legacy_storage = SupabasePrivateStorage(
        url="https://example.supabase.co",
        service_role_key="eyJhbGciOiJIUzI1NiJ9.dummy.sig",
        bucket="trustvault-private",
    )
    headers_legacy = legacy_storage._headers()
    assert headers_legacy["apikey"] == "eyJhbGciOiJIUzI1NiJ9.dummy.sig"
    assert headers_legacy["Authorization"] == "Bearer eyJhbGciOiJIUzI1NiJ9.dummy.sig"
