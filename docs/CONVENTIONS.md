# Code conventions and how to extend the project

## Layers (modular monolith)
`routers → services → repositories → models`. Imports only go downward; `tests/unit/test_layering.py` fails if a lower layer imports a higher one.

| Layer | Folder | Responsibility |
|---|---|---|
| Router | `app/routers/<feature>.py` | HTTP only: parse the request, call one service function, render a template or fragment. No SQL, no business rules. |
| Service | `app/services/<feature>.py` | Business rules (B1–B26), authorization, validation, transactions (`app.core.unit_of_work.transaction`). Raises `AppError` subclasses. |
| Repository | `app/repositories/<feature>.py` | The only place that runs queries. Never commits. |
| Model | `app/models/*.py` | SQLAlchemy mapping that mirrors `db/init_db.sql` exactly. |
| Schema | `app/schemas/<feature>.py` | Pydantic request/response shapes. |
| Utils | `app/utils/` | Pure helpers: `validators.py`, `limits.py` (length limits), `markdown.py`, `time.py`. |
| Core | `app/core/` | Settings, DB session, security, errors, templating. |

## Adding a feature (e.g. "papers")
1. `schemas/papers.py`, `repositories/papers.py`, `services/papers.py`, `routers/papers.py`, `templates/papers/`.
2. Register the router in `app/routers/__init__.py` (one line).
3. Tests: `tests/integration/test_papers_service.py` (one test per B-rule), `tests/api/test_papers_routes.py`.
Because every layer has one file per feature, developers on different features rarely touch the same file. Shared files (`core/`, `models/`, `routers/__init__.py`) change rarely; keep those edits small and review them.

## Rules
- Primary keys are `GENERATED ALWAYS` identity: never insert an id.
- Services own the transaction: `with transaction(db): ...`. Do not call `commit()` elsewhere.
- Refuse in the service with a friendly `AppError`; the DB constraint is only the safety net. A raw `IntegrityError` is translated in `core/error_handlers.py`.
- Check permissions first, then preconditions, then write (R8).
- Validate every URL and length with `utils/validators.py` and `utils/limits.py`; render Markdown only through the `markdown` Jinja filter.
- Server time (`utils.time.utcnow`) decides deadlines. Store UTC, display with the `local_time` filter.
- Audit logging is deferred: do not write to `audit_logs`.
- Schema changes need an Alembic migration plus an update to `db/init_db.sql` and the design doc, and only when the project owner asks.
- Tests never touch the real `course` database; they use `course_test`.
