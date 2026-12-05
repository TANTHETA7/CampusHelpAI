"""Administrative CLI helper to bootstrap an initial organization and admin user."""

from __future__ import annotations

import argparse
import sys

from backend.core.config import get_settings
from backend.core.security import hash_password
from backend.db.session import get_session_factory
from backend.repositories.auth_repo import AuthRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap a CampusHelpAI organization and admin user.")
    parser.add_argument("--org-slug", required=True, help="Organization slug (e.g. demo-university)")
    parser.add_argument("--org-name", required=True, help="Organization display name")
    parser.add_argument("--admin-email", required=True, help="Admin email address")
    parser.add_argument("--admin-name", default="Campus Administrator", help="Admin full name")
    parser.add_argument("--admin-password", required=True, help="Admin password (>= 8 chars, letters + digits)")
    args = parser.parse_args()

    get_settings()
    factory = get_session_factory()
    with factory() as db:
        repo = AuthRepository(db)
        org = repo.get_organization_by_slug(args.org_slug)
        if org is None:
            org = repo.create_organization(slug=args.org_slug, name=args.org_name)

        existing = repo.get_user_by_email(organization_id=org.id, email=args.admin_email)
        if existing is not None:
            print(f"User {args.admin_email} already exists in {args.org_slug} (role={existing.role}).")
            return 0

        user = repo.create_user(
            organization_id=org.id,
            email=args.admin_email,
            full_name=args.admin_name,
            password_hash=hash_password(args.admin_password),
            role="admin",
        )
        db.commit()
        print(f"Created admin {user.email} (id={user.id}) in organization {org.slug} (id={org.id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
