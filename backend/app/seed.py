"""Seed demo accounts into PostgreSQL for local testing.

Run from backend/:
    python -m app.seed
"""

import os
from sqlalchemy import select

from app.database import SessionLocal
from app.models.audit_log import AuditAction
from app.models.user import User, UserRole
from app.security.password import hash_password
from app.services.audit import record_audit_event


def seed_demo_users() -> None:
    demo_password = os.environ.get("DEMO_USER_PASSWORD", "TrustVaultDemo!2026")
    demo_admin_password = os.environ.get("DEMO_ADMIN_PASSWORD", "TrustVaultAdmin!2026")

    accounts = [
        ("alice@trustvault.demo", "Alice Owner", UserRole.USER.value, demo_password),
        ("bob@trustvault.demo", "Bob Recipient", UserRole.USER.value, demo_password),
        ("admin@trustvault.demo", "Security Admin", UserRole.ADMIN.value, demo_admin_password),
    ]

    with SessionLocal() as db:
        for email, full_name, role, raw_pw in accounts:
            existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if existing is not None:
                continue
            user = User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(raw_pw),
                role=role,
                is_active=True,
            )
            db.add(user)
            db.flush()
            record_audit_event(
                db,
                actor_user_id=user.id,
                action=AuditAction.REGISTER,
                details=f"Seeded demo account ({role})",
            )
        db.commit()
    print("Demo users ready.")


if __name__ == "__main__":
    seed_demo_users()
