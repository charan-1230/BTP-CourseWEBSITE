# BTP Course Website

A course website organised around research papers: modules and ordered papers, discussions, paper summaries, proposals, term papers with collaboration, and (later) grading, feedback and objections.

**Stack:** FastAPI, Jinja2 + HTMX, Bootstrap 5, PostgreSQL 14, SQLAlchemy 2.x, Alembic, pytest. Layered modular monolith.

## Quick start
```bash
python3 -m venv .venv && source .venv/bin/activate     # Windows: py -3 -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env                                   # then edit
uvicorn app.main:app --reload
```
Create the first professor with `python -m scripts.bootstrap_professor --name ... --email ...` (see SETUP section 4a).

Full instructions (database, Windows, tests, Alembic): [docs/SETUP.md](docs/SETUP.md). Code layout and rules: [docs/CONVENTIONS.md](docs/CONVENTIONS.md).

Working principles: easy to maintain/extend/understand, and the minimal code that meets the requirement (see `docs/CONVENTIONS.md`).

## Documents
- `docs/PROJECT_CONTEXT_FOR_BACKEND.md`: all decisions so far (start here).
- `docs/BTP_Final_Database_Design_Revised.md`: database design (section 19.3 lists backend rules B1–B26).
- `docs/backend_implementation_plan_v1.md`: implementation phases.
