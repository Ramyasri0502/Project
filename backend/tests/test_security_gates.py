import uuid

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.models.audit_log import AuditAction, AuditLog
from app.services.audit import verify_audit_chain
from tests.conftest import create_admin_and_login, register_and_login

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _upload_pdf(client, csrf_token: str, filename: str = "secret.pdf") -> dict:
    resp = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": (filename, VALID_PDF_BYTES, "application/pdf")},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_g1_unauthorized_access_blocked(client_factory):
    """G1: Unauthenticated callers and non-shared User B cannot access User A's private document."""
    client_anon = client_factory()
    client_a = client_factory()
    client_b = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="alice@example.com", full_name="Alice Owner"
    )
    register_and_login(client_b, email="bob@example.com", full_name="Bob Intruder")

    doc = _upload_pdf(client_a, csrf_a, "confidential.pdf")
    assert "storage_path" not in doc

    doc_id = doc["id"]
    view_url = f"/api/documents/{doc_id}/view"
    download_url = f"/api/documents/{doc_id}/download"
    meta_url = f"/api/documents/{doc_id}"
    shares_url = f"/api/documents/{doc_id}/shares"

    # Unauthenticated requests to an existing private document must fail (401).
    assert client_anon.get(meta_url).status_code == 401
    assert client_anon.get(view_url).status_code == 401
    assert client_anon.get(download_url).status_code == 401
    assert client_anon.get(shares_url).status_code == 401

    # Bob without an active share must be denied on every endpoint (403) and see nothing shared.
    assert client_b.get(view_url).status_code == 403
    assert client_b.get(download_url).status_code == 403
    assert client_b.get(meta_url).status_code == 403
    assert client_b.get(shares_url).status_code == 403
    assert client_b.get("/api/documents/shared-with-me").json() == []

    # IDOR / random document ID probing must also be rejected (404).
    fake_id = str(uuid.uuid4())
    assert client_b.get(f"/api/documents/{fake_id}/view").status_code == 404
    assert client_b.get(f"/api/documents/{fake_id}/download").status_code == 404


def test_g2_immediate_access_revocation(client_factory):
    """G2: Revoking a share immediately blocks previously working URLs via live DB checks."""
    client_a = client_factory()
    client_b = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="owner@example.com", full_name="Owner A"
    )
    register_and_login(client_b, email="recipient@example.com", full_name="Recipient B")

    doc = _upload_pdf(client_a, csrf_a, "contract.pdf")
    doc_id = doc["id"]
    view_url = f"/api/documents/{doc_id}/view"
    download_url = f"/api/documents/{doc_id}/download"
    meta_url = f"/api/documents/{doc_id}"

    share_resp = client_a.post(
        f"/api/documents/{doc_id}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "recipient@example.com", "permission": "DOWNLOAD"},
    )
    assert share_resp.status_code == 201, share_resp.text
    share_id = share_resp.json()["id"]

    # Before revocation: Bob succeeds on exact URLs.
    assert client_b.get(view_url).status_code == 200
    assert client_b.get(download_url).status_code == 200
    assert len(client_b.get("/api/documents/shared-with-me").json()) == 1

    # Owner revokes access immediately.
    revoke_resp = client_a.delete(
        f"/api/documents/{doc_id}/shares/{share_id}",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert revoke_resp.status_code == 204

    # After revocation: same URLs and document ID fail immediately.
    assert client_b.get(view_url).status_code == 403
    assert client_b.get(download_url).status_code == 403
    assert client_b.get(meta_url).status_code == 403
    assert client_b.get("/api/documents/shared-with-me").json() == []

    # Re-share with VIEW and revoke again to confirm per-request DB enforcement.
    reshare_resp = client_a.post(
        f"/api/documents/{doc_id}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "recipient@example.com", "permission": "VIEW"},
    )
    assert reshare_resp.status_code == 201
    new_share_id = reshare_resp.json()["id"]
    assert client_b.get(view_url).status_code == 200

    assert (
        client_a.delete(
            f"/api/documents/{doc_id}/shares/{new_share_id}",
            headers={"X-CSRF-Token": csrf_a},
        ).status_code
        == 204
    )
    assert client_b.get(view_url).status_code == 403


def test_g3_permission_enforcement_view_vs_download(client_factory):
    """G3: VIEW allows viewing only; DOWNLOAD allows both; downgrade re-blocks download."""
    client_a = client_factory()
    client_b = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="alice3@example.com", full_name="Alice Three"
    )
    register_and_login(client_b, email="bob3@example.com", full_name="Bob Three")

    doc = _upload_pdf(client_a, csrf_a, "report.pdf")
    doc_id = doc["id"]

    share_resp = client_a.post(
        f"/api/documents/{doc_id}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "bob3@example.com", "permission": "VIEW"},
    )
    assert share_resp.status_code == 201
    share_id = share_resp.json()["id"]

    # VIEW works (inline + no-store), DOWNLOAD fails (403).
    view_resp = client_b.get(f"/api/documents/{doc_id}/view")
    assert view_resp.status_code == 200
    assert view_resp.headers["content-disposition"].startswith("inline;")
    assert "no-store" in view_resp.headers["cache-control"]
    assert client_b.get(f"/api/documents/{doc_id}/download").status_code == 403

    # Upgrade permission to DOWNLOAD: both view and download succeed.
    patch_resp = client_a.patch(
        f"/api/documents/{doc_id}/shares/{share_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"permission": "DOWNLOAD"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["permission"] == "DOWNLOAD"

    assert client_b.get(f"/api/documents/{doc_id}/view").status_code == 200
    dl_resp = client_b.get(f"/api/documents/{doc_id}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.headers["content-disposition"].startswith("attachment;")
    assert dl_resp.content == VALID_PDF_BYTES

    # Downgrade back to VIEW: download is blocked again immediately.
    downgrade_resp = client_a.patch(
        f"/api/documents/{doc_id}/shares/{share_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"permission": "VIEW"},
    )
    assert downgrade_resp.status_code == 200
    assert client_b.get(f"/api/documents/{doc_id}/view").status_code == 200
    assert client_b.get(f"/api/documents/{doc_id}/download").status_code == 403


def test_g4_owner_only_control(client_factory, db_session):
    """G4: Non-owners cannot share, list shares, update permissions, revoke, or delete; Admin actions are audited."""
    client_a = client_factory()
    client_b = client_factory()
    client_c = client_factory()
    client_admin = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="alice4@example.com", full_name="Alice Four"
    )
    _, csrf_b = register_and_login(
        client_b, email="bob4@example.com", full_name="Bob Four"
    )
    register_and_login(client_c, email="carol4@example.com", full_name="Carol Four")

    doc = _upload_pdf(client_a, csrf_a, "ip-policy.pdf")
    doc_id = doc["id"]

    share_resp = client_a.post(
        f"/api/documents/{doc_id}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "bob4@example.com", "permission": "DOWNLOAD"},
    )
    assert share_resp.status_code == 201
    share_id = share_resp.json()["id"]

    # Bob tries to list shares -> 403
    assert client_b.get(f"/api/documents/{doc_id}/shares").status_code == 403

    # Bob tries to share with Carol -> 403
    assert (
        client_b.post(
            f"/api/documents/{doc_id}/shares",
            headers={"X-CSRF-Token": csrf_b},
            json={"recipient_email": "carol4@example.com", "permission": "VIEW"},
        ).status_code
        == 403
    )

    # Bob tries to update share permission -> 403
    assert (
        client_b.patch(
            f"/api/documents/{doc_id}/shares/{share_id}",
            headers={"X-CSRF-Token": csrf_b},
            json={"permission": "VIEW"},
        ).status_code
        == 403
    )

    # Bob tries to revoke the share -> 403
    assert (
        client_b.delete(
            f"/api/documents/{doc_id}/shares/{share_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code
        == 403
    )

    # Bob tries to delete Alice's document -> 403
    assert (
        client_b.delete(
            f"/api/documents/{doc_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code
        == 403
    )

    # Authorized Admin can revoke/delete according to policy and generates ADMIN_ACTION audit logs.
    _, csrf_admin = create_admin_and_login(db_session, client_admin)
    assert (
        client_admin.delete(
            f"/api/documents/{doc_id}/shares/{share_id}",
            headers={"X-CSRF-Token": csrf_admin},
        ).status_code
        == 204
    )
    admin_actions = (
        db_session.execute(
            select(AuditLog).where(AuditLog.action == AuditAction.ADMIN_ACTION.value)
        )
        .scalars()
        .all()
    )
    assert len(admin_actions) == 1


def test_g5_audit_integrity_hash_chain_and_immutability(client_factory, db_session):
    """G5: Audit events cover all security actions, DB triggers block UPDATE/DELETE, and tampering is detected."""
    client_a = client_factory()
    client_b = client_factory()
    client_admin = client_factory()

    _, csrf_a = register_and_login(
        client_a, email="alice5@example.com", full_name="Alice Five"
    )
    register_and_login(client_b, email="bob5@example.com", full_name="Bob Five")

    # Explicit login to test LOGIN audit count.
    login_resp = client_a.post(
        "/api/auth/login",
        json={"email": "alice5@example.com", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    csrf_a = login_resp.json()["csrf_token"]

    doc = _upload_pdf(client_a, csrf_a, "audit-check.pdf")

    share_resp = client_a.post(
        f"/api/documents/{doc['id']}/shares",
        headers={"X-CSRF-Token": csrf_a},
        json={"recipient_email": "bob5@example.com", "permission": "VIEW"},
    )
    assert share_resp.status_code == 201
    share_id = share_resp.json()["id"]

    # Unauthorized download attempt by Bob with VIEW-only -> DENIED audit event
    assert client_b.get(f"/api/documents/{doc['id']}/download").status_code == 403

    # Permission update -> PERMISSION_UPDATE
    assert (
        client_a.patch(
            f"/api/documents/{doc['id']}/shares/{share_id}",
            headers={"X-CSRF-Token": csrf_a},
            json={"permission": "DOWNLOAD"},
        ).status_code
        == 200
    )

    assert client_b.get(f"/api/documents/{doc['id']}/view").status_code == 200
    assert client_b.get(f"/api/documents/{doc['id']}/download").status_code == 200
    assert (
        client_a.delete(
            f"/api/documents/{doc['id']}/shares/{share_id}",
            headers={"X-CSRF-Token": csrf_a},
        ).status_code
        == 204
    )
    assert (
        client_a.delete(
            f"/api/documents/{doc['id']}",
            headers={"X-CSRF-Token": csrf_a},
        ).status_code
        == 204
    )
    assert (
        client_a.post(
            "/api/auth/logout",
            headers={"X-CSRF-Token": csrf_a},
        ).status_code
        == 204
    )

    create_admin_and_login(db_session, client_admin)
    assert client_admin.get("/api/admin/users").status_code == 200

    def _count(action: AuditAction, outcome: str = "SUCCESS") -> int:
        return len(
            db_session.execute(
                select(AuditLog).where(
                    AuditLog.action == action.value, AuditLog.outcome == outcome
                )
            )
            .scalars()
            .all()
        )

    assert _count(AuditAction.REGISTER) == 2
    assert _count(AuditAction.LOGIN) == 2  # Alice explicit login + Admin login
    assert _count(AuditAction.LOGOUT) == 1
    assert _count(AuditAction.UPLOAD) == 1
    assert _count(AuditAction.SHARE) == 1
    assert _count(AuditAction.PERMISSION_UPDATE) == 1
    assert _count(AuditAction.VIEW) == 1
    assert _count(AuditAction.DOWNLOAD) == 1
    assert _count(AuditAction.REVOKE) == 1
    assert _count(AuditAction.DELETE) == 1
    assert _count(AuditAction.ADMIN_ACTION) == 1
    assert _count(AuditAction.UNAUTHORIZED_ACCESS, outcome="DENIED") == 1

    # Chain must verify cleanly via both service and API endpoint before tampering.
    result = verify_audit_chain(db_session)
    assert result.valid is True
    assert result.total_entries >= 14

    verify_api = client_admin.get("/api/audit/verify")
    assert verify_api.status_code == 200
    assert verify_api.json()["valid"] is True

    # Database triggers must reject UPDATE and DELETE on audit_logs.
    first_id = db_session.execute(
        select(AuditLog.id).order_by(AuditLog.id.asc()).limit(1)
    ).scalar_one()

    try:
        db_session.execute(
            text("UPDATE audit_logs SET details = 'tampered' WHERE id = :id"),
            {"id": first_id},
        )
        db_session.commit()
        raise AssertionError("Expected PostgreSQL trigger to reject UPDATE on audit_logs")
    except DBAPIError:
        db_session.rollback()

    try:
        db_session.execute(
            text("DELETE FROM audit_logs WHERE id = :id"),
            {"id": first_id},
        )
        db_session.commit()
        raise AssertionError("Expected PostgreSQL trigger to reject DELETE on audit_logs")
    except DBAPIError:
        db_session.rollback()

    # Controlled tampering test: simulate DB-level bypass and verify chain validation catches it.
    db_session.execute(text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_no_update"))
    db_session.execute(
        text("UPDATE audit_logs SET details = 'malicious_edit' WHERE id = :id"),
        {"id": first_id},
    )
    db_session.execute(text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_no_update"))
    db_session.commit()

    tampered_result = verify_audit_chain(db_session)
    assert tampered_result.valid is False
    assert tampered_result.broken_at_id == first_id

    tampered_api = client_admin.get("/api/audit/verify")
    assert tampered_api.status_code == 200
    assert tampered_api.json()["valid"] is False
    assert tampered_api.json()["broken_at_id"] == first_id
