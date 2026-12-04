"""Create student accounts from a CSV with header `full_name,email`. Run from the repo root:
    python -m scripts.provision_users students.csv
Prints `email,password` for each created account. Keep that output private; do not commit it.
"""
import argparse
import csv

from app.core.database import get_session_factory
from app.core.exceptions import AppError
from app.core.security import generate_password
from app.services import users


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_file")
    args = parser.parse_args()
    with open(args.csv_file, newline="", encoding="utf-8-sig") as f, get_session_factory()() as db:
        for row in csv.DictReader(f):
            password = generate_password()
            try:
                user = users.create_user(db, row["full_name"], row["email"], "student", password)
            except AppError as exc:
                print(f"SKIPPED {row['email']}: {exc.message}")
                continue
            print(f"{user.email},{password}")


if __name__ == "__main__":
    main()
