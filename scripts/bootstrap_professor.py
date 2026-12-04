"""Create the professor for CURRENT_SEMESTER. Run from the repo root:
    python -m scripts.bootstrap_professor --name "Prof Name" --email prof@iiit.ac.in
"""
import argparse
import getpass

from app.core.database import get_session_factory
from app.core.exceptions import AppError
from app.services import users


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords do not match.")
    with get_session_factory()() as db:
        try:
            user = users.bootstrap_professor(db, args.name, args.email, password)
        except AppError as exc:
            raise SystemExit(exc.message)
        print(f"Created professor {user.email} for {user.semester}.")


if __name__ == "__main__":
    main()
