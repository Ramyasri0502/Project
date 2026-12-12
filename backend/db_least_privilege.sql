-- Optional hardening for production PostgreSQL deployments:
-- Create a dedicated application role that can INSERT and SELECT audit_logs,
-- but has NO database-level UPDATE or DELETE privilege on audit_logs.

-- Replace 'CHANGE_STRONG_PASSWORD' before running as a PostgreSQL superuser.
CREATE ROLE trustvault_app WITH LOGIN PASSWORD 'CHANGE_STRONG_PASSWORD';

GRANT CONNECT ON DATABASE trustvault TO trustvault_app;
GRANT USAGE ON SCHEMA public TO trustvault_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON users, user_sessions, documents, document_shares TO trustvault_app;
GRANT SELECT, INSERT ON audit_logs TO trustvault_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO trustvault_app;

REVOKE UPDATE, DELETE, TRUNCATE ON audit_logs FROM trustvault_app;
