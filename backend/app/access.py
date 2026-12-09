"""Local operator role assignment. Run inside the backend container or venv."""

import argparse
from sqlalchemy import select
from .db import Session
from .models import User, Role, Audit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("role", choices=["administrator", "reviewer", "contributor"])
    args = parser.parse_args()
    with Session() as db:
        user = db.scalar(select(User).where(User.email == args.email.casefold()))
        if not user:
            parser.error("Register this account first")
        user.role_id = db.scalar(select(Role.id).where(Role.name == args.role))
        db.add(
            Audit(
                user_id=user.id,
                entity_id=user.id,
                event="operator assigned " + args.role,
            )
        )
        db.commit()


if __name__ == "__main__":
    main()
