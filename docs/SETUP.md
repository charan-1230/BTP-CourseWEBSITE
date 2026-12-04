# Developer setup

Works on Linux, macOS and Windows. You need: **Python 3.10 or newer**, **Git**, and **PostgreSQL 14+** (server and `psql`). Nothing else: all Python packages ship prebuilt wheels, so no compiler is needed.

## 1. Clone and create the virtual environment

Linux / macOS:
```bash
git clone <repo-url> && cd BTP-CourseWEBSITE
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements-dev.txt        # use requirements.txt for production
```
Windows (PowerShell):
```powershell
git clone <repo-url>; cd BTP-CourseWEBSITE
py -3 -m venv .venv
.venv\Scripts\Activate.ps1                 # cmd.exe: .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```
`constraints.txt` records the exact versions the project was last tested with. For a fully reproducible install use `pip install -r requirements-dev.txt -c constraints.txt`.

## 2. Create the database (one time)

Follow `db/db_commands.txt`: create roles `admin` and `general_user`, run `db/init_db.sql` as `admin`, then apply the grants. Check with `psql -h localhost -U general_user -d course -c "\dt"` (18 tables).

For the automated tests, also create the separate test database (as the `postgres` superuser; it also gives `admin` ownership of the schema, like step 3 of `db/db_commands.txt`):
```bash
sudo -u postgres psql -f scripts/create_test_db.sql      # Windows: psql -U postgres -f scripts/create_test_db.sql
```

## 3. Configure the environment

Copy `.env.example` to `.env` (git-ignored) and edit it.

| Key | Meaning |
|---|---|
| `APP_ENV` | `development`, `test` or `production` |
| `SECRET_KEY` | random string used to sign sessions. Generate: `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `DATABASE_URL` | app runtime connection, role `general_user` |
| `MIGRATION_DATABASE_URL` | Alembic connection, role `admin` |
| `TEST_DATABASE_URL` | pytest database (`course_test`). Its name must contain `test`; it is wiped on every test session |
| `CURRENT_SEMESTER` | e.g. `Monsoon2026`; login and new rows use it |
| `SESSION_MAX_AGE_SECONDS` | login session lifetime (default 28800) |
| `TIMEZONE_DISPLAY` | display time zone (default `Asia/Kolkata`) |
| `PAPER_ORDERING_API_URL` | paper-ordering service; leave empty (deferred) |

URLs may start with `postgresql://`; the code selects the `psycopg2` driver itself.

## 4. Run

```bash
uvicorn app.main:app --reload          # http://127.0.0.1:8000/health  and  /docs
pytest                                 # unit + API tests; DB tests need TEST_DATABASE_URL
```

## 5. Alembic (migrations)

The schema was created by `db/init_db.sql`, so Alembic starts from an empty baseline (`alembic/versions/0001_baseline.py`). On an existing database run once, as the migration role:
```bash
alembic stamp head
```
Never run `alembic upgrade` to create the initial tables. After changing a model run `alembic revision --autogenerate -m "what changed"`, review the file, then `alembic upgrade head`. `alembic revision --autogenerate` on an untouched schema must produce an empty migration; that proves models and database match.

## Troubleshooting
- `ModuleNotFoundError: app`: run commands from the repository root with the venv active.
- `password authentication failed`: check the role passwords in `.env` against `db/db_commands.txt`.
- Tests are skipped: `TEST_DATABASE_URL` is not set or the test database does not exist.
- Windows `Activate.ps1` blocked: run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
