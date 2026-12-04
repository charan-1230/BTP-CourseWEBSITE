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
| `SECRET_KEY` | random string used to sign session cookies (use a long random value in production; changing it logs everyone out). Login needs a user with a password; the Phase 2 scripts create them. Generate: `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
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
pytest tests/integration/test_concurrency.py   # only the real-race tests (they commit, then empty the test DB)
pytest tests/workflows tests/api       # journeys and the route sweeps
```

## 4b. View the frontend locally
1. Start the app (section 4) and create a professor with `scripts/bootstrap_professor.py` (section 4a). Log in at http://127.0.0.1:8000/login; the professor adds a TA on the Team page (the temporary password is shown once) and `scripts/provision_users.py` creates students.
2. Look at each role: professor (Team page), TA (modules, papers, submissions), student (discussions, summaries, proposals, term papers).
3. Check small screens with the browser device toolbar (F12, then Ctrl+Shift+M) at 375px and 768px.
4. Supported browsers: current Chrome, Edge, Firefox, Safari and mobile Safari/Chrome (Bootstrap 5.3 range). No Internet Explorer.
5. Bootstrap, Bootstrap Icons, htmx and the fonts load from CDNs, so the pages need Internet access (without it they fall back to system fonts and lose icons and the interactive parts).

## 4a. Create users (run from the repo root, venv active)
There is no public registration. Accounts are created for `CURRENT_SEMESTER`:
```bash
python -m scripts.bootstrap_professor --name "Prof Name" --email prof@iiit.ac.in   # asks for a password (min 8 chars); one professor per semester
python -m scripts.provision_users students.csv                                     # CSV header: full_name,email
```
`provision_users` prints `email,password` for each new student: hand these out privately and do not commit the output. The professor adds TAs in the app at `/users`; the temporary password is shown once. (Windows: same commands; use `py -m scripts...` if `python` is not on PATH.)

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
