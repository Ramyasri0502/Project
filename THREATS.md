# TrustVault – Threat Model & Security Verification Matrix

## 1. Security Assets & Trust Boundaries

- **Confidential Documents**: User-uploaded files stored in private object storage (`storage_path` is confidential and never returned to clients).
- **Session Credentials**: Random cookie tokens (stored only as SHA-256 hashes in `user_sessions`) and session-bound `csrf_token`.
- **Authorization State**: Ownership (`documents.owner_id`), active shares (`document_shares.revoked_at IS NULL`), and user role (`users.role`).
- **Audit Trail**: Append-only `audit_logs` table chained via SHA-256 hashes.

Untrusted boundary: All browser inputs, query parameters, document IDs, filenames, MIME headers, cookies, and JSON payloads.

---

## 2. Attack Scenarios, Mitigations & Automated Proof

| Threat / Attack | Attack Vector | Mitigation in TrustVault | Proven By Test |
|---|---|---|---|
| **IDOR (Insecure Direct Object Reference)** | Authenticated User B swaps `document_id` in `/api/documents/{id}`, `/view`, `/download`, or `/shares`. | Centralized `authorize_document_access()` queries PostgreSQL for ownership, admin role, or active share on every request; UUID primary keys prevent sequential guessing. | `test_g1_unauthorized_access_blocked` |
| **Unauthorized Document Access** | Unauthenticated caller or non-shared user requests document bytes or metadata. | `get_auth_context` enforces valid non-revoked non-expired session cookie; `authorize_document_access` rejects unauthorized callers with `403`/`404` and logs `UNAUTHORIZED_ACCESS`. | `test_g1_unauthorized_access_blocked`, `test_unauthenticated_access_rejected` |
| **Horizontal Privilege Escalation** | Shared recipient (`VIEW` or `DOWNLOAD`) tries to share, update permissions, revoke shares, or delete the owner's document. | `_OWNER_ONLY_ACTIONS` strictly allows only `document.owner_id == user.id` or `ADMIN` (audited as `ADMIN_ACTION`). | `test_g4_owner_only_control`, `test_g3_permission_enforcement_view_vs_download` |
| **Vertical Privilege Escalation** | Attacker passes `"role": "ADMIN"` during registration or calls `/api/admin/*` as a regular `USER`. | `/api/auth/register` hardcodes `UserRole.USER.value` and ignores client role fields; `require_admin` / `require_csrf_admin` verify `user.role == 'ADMIN'` from PostgreSQL. | `test_privilege_escalation_and_admin_rbac` |
| **Session Theft / Replay After Expiry** | Stolen expired cookie or logged-out cookie replayed to API; plaintext token leak from DB dump. | `user_sessions` stores `SHA-256(token)` instead of raw token; cookies are `HttpOnly`, `SameSite`, and `Secure` in production; `expires_at` and `revoked_at` checked on every request. | `test_expired_session_rejected`, `test_csrf_protection_enforced` |
| **CSRF (Cross-Site Request Forgery)** | Malicious third-party site triggers `POST`/`PATCH`/`DELETE` using victim's browser cookie. | `verify_csrf` requires `X-CSRF-Token` header matching `user_session.csrf_token` via `hmac.compare_digest` on all state-changing requests. | `test_csrf_protection_enforced` |
| **Malicious File Upload** | Uploading `.exe`, `.html`, disguised script with `.pdf` extension, spoofed `Content-Type`, or oversized payload. | `validate_upload_file()` checks extension whitelist, matching MIME type, magic-byte/archive structure signature, size cap (`MAX_FILE_SIZE_BYTES`), sanitizes filename, and assigns random `docs/{uuid}{ext}` object path. | `test_invalid_file_uploads_rejected` |
| **Reusable URL / Storage Bypass Attacks** | User bookmarks a storage URL or reuses an old link after losing permission. | Public storage URLs and signed URLs are never generated or exposed; `storage_path` is omitted from API responses; every request streams through `/api/documents/{id}/view` or `/download` with live DB authorization. | `test_g1_unauthorized_access_blocked`, `test_g2_immediate_access_revocation` |
| **Revocation Bypass** | Recipient keeps using previously working API endpoint or cached response after owner revokes share. | `DELETE /api/documents/{id}/shares/{share_id}` sets `revoked_at = NOW()`. Every view/download checks `revoked_at IS NULL` in PostgreSQL; responses set `Cache-Control: no-store, no-cache, must-revalidate, private`. *(Already-downloaded local files cannot be remotely erased after leaving the server, which is documented as an inherent HTTP boundary.)* | `test_g2_immediate_access_revocation` |
| **Audit Log Tampering** | Attacker or rogue process runs `UPDATE`/`DELETE` on `audit_logs`, or concurrent requests race to break the hash chain. | PostgreSQL `BEFORE UPDATE` and `BEFORE DELETE` triggers raise exceptions; `record_audit_event()` acquires `pg_advisory_xact_lock` for race-free SHA-256 chaining; `verify_audit_chain()` recomputes every link; optional `db_least_privilege.sql` revokes DB `UPDATE`/`DELETE` grants. | `test_g5_audit_integrity_hash_chain_and_immutability`, `test_concurrent_audit_writes_preserve_hash_chain`, `test_transaction_rollback_when_audit_fails` |
| **SQL Injection** | Attacker injects SQL payloads in login, lookup, or share endpoints. | SQLAlchemy parameterized queries and Pydantic validation (`EmailStr`, `UUID` path typing) prevent SQL syntax injection. | `test_sql_injection_attempts_safe` |
| **Database Compromise (Credentials)** | Read-only SQL leak exposes user table or session table. | Passwords hashed with Argon2id; session tokens hashed with SHA-256. | Verified in `password.py` and `session.py` |
