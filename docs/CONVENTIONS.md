# Code conventions and how to extend the project

## Engineering principles (apply to every phase)
1. **Easy to maintain, extend and understand.** One file per feature per layer, thin routers, business rules only in services, names that say what the code does, comments only for the non-obvious "why".
2. **Write the minimal code that satisfies the requirement.** No speculative options, abstractions or extra layers. Add generality only when a second real use appears. Prefer reusing what exists in `core/` and `utils/`. Build the smallest number of routes that covers the requirement (for example one toggle route for activate and deactivate).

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
- Authorization is checked in the service with `services.auth.ensure_role(actor, ...)`, first thing (B1, B2, B3, B6...). Routers may also use `require_role` for coarse gating, but the service check is the authority.
- Scripts in `scripts/` are thin CLIs (run as `python -m scripts.<name>`) that call service functions; no rules live in them.
- Services own the transaction: `with transaction(db): ...`. Do not call `commit()` elsewhere.
- Refuse in the service with a friendly `AppError`; the DB constraint is only the safety net. A raw `IntegrityError` is translated in `core/error_handlers.py`.
- Check permissions first, then preconditions, then write (R8).
- Validate every URL and length with `utils/validators.py` and `utils/limits.py`; render Markdown only through the `markdown` Jinja filter.
- Server time (`utils.time.utcnow`) decides deadlines. Store UTC, display with the `local_time` filter.
- Audit logging is deferred: do not write to `audit_logs`.
- Schema changes need an Alembic migration plus an update to `db/init_db.sql` and the design doc, and only when the project owner asks.
- Tests never touch the real `course` database; they use `course_test`.

## Backend rules per phase
Start each phase from its list; every rule needs a service check and a test. B26 (friendly refusals, URL/Markdown validation, length limits) applies in every phase. B25 (audit) is deferred.

| Phase | Rules |
|---|---|
| 1 Auth | B4, B5 (+ `require_role` mechanism used for B2, B3, B6) |
| 2 Users | B1, B4, B5 |
| 3 Modules | B6, B7, B8 |
| 4 Papers | B6-B10 |
| 5 Discussions | B11, B12 |
| 6 Submissions | B2, B13, B20 |
| 7 Proposals | B19, B20, B26 |
| 8 Term papers | B19, B20 |
| 9 Collaboration | B21, B22, B23 |
| Reviews, objections, feedback (when built) | B3, B14-B18, B24 |

## Ordered lists (modules, and papers inside a module)
`services/modules.py` is the reference feature: copy its layout. For anything with a gap-free order: append at `count+1`; move by swapping with the neighbour; renumber `1..n` after a delete; do it all in one `transaction(db)` after `repo.lock_ordering(...)` (a transaction-level advisory lock, needed because the DB has no unique on the order column). `ordering_locked` is enforced only by the service (B7): check it before any change to the locked item or its neighbours. `services/papers.py` follows the same recipe with one shared advisory lock per semester; moving between lists = renumber the source, append to the destination, and check the lock on both.

## User-generated content (discussions now; reused for summaries, feedback, objections)
Reference: `services/discussions.py`. Any role may create unless a rule says otherwise; only the author edits (the service compares `author_user_id`); TA/professor moderate by deleting. Lengths come from `utils/limits.py`, text is required and stripped, and it is shown only through the `markdown` filter. The service sets `updated_at` on edit (NULL = never edited) and never changes a parent link. For "delete only if nobody depends on it" rules, load the parent row `FOR UPDATE` inside the transaction so a concurrent post cannot slip in.

## Time windows and locked items (submissions now; proposals, term papers, feedback later)
Reference: `services/submissions.py`. Compare deadlines only in the service, with `utcnow()` (never in templates or routers). Deadlines are entered in the display timezone and converted by `utils/time.parse_local_datetime`. Put the whole "can this still be changed?" rule in one `_closed_reason(...)` that returns the friendly message or `None`; the service raises it and the template shows it, so the rule and its text never drift. A graded item is locked through its review row (`grade IS NOT NULL`); load the item `FOR UPDATE` before checking so a concurrent grade cannot slip in. Shared text validation: `utils/validators.required_text`.

## Auth, session and CSRF
- Routes get the user only through `Depends(get_current_user)` or `Depends(require_role("professor", "TA"))` from `app/routers/deps.py`. Never read the session or passwords elsewhere; only `services/auth.py` knows about passwords (so IIIT CAS can replace it later).
- The user is re-loaded each request: deactivation (B4) or a `CURRENT_SEMESTER` change ends sessions immediately.
- CSRF is global: every POST/PUT/PATCH/DELETE needs the session token, sent by HTMX automatically (`hx-headers` on `<body>`) or as a hidden `csrf_token` field in plain forms.
- Deferred: login rate limiting, password reset/change, IIIT CAS.
