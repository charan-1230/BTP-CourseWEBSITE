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
`services/modules.py` is the reference feature: copy its layout. For anything with a gap-free order: append at `count+1`; move by swapping with the neighbour; renumber `1..n` after a delete; do it all in one `transaction(db)` after `repo.lock_ordering(...)` (a transaction-level advisory lock, needed because the DB has no unique on the order column). Order is changed only by `modules.save_order` (the whole order is posted at once from the Edit page and validated against the current rows). **B7 (`ordering_locked`) is superseded**: the column stays in the database for later use but nothing reads or writes it. `services/papers.py` appends at `count+1` and renumbers after a delete under the same per-semester advisory lock.

## User-generated content (discussions now; reused for summaries, feedback, objections)
Reference: `services/discussions.py`. Any role may create unless a rule says otherwise; only the author edits (the service compares `author_user_id`); TA/professor moderate by deleting. Lengths come from `utils/limits.py`, text is required and stripped, and it is shown only through the `markdown` filter. The service sets `updated_at` on edit (NULL = never edited) and never changes a parent link. For "delete only if nobody depends on it" rules, load the parent row `FOR UPDATE` inside the transaction so a concurrent post cannot slip in.

## Time windows and locked items (submissions now; proposals, term papers, feedback later)
Reference: `services/submissions.py`. Compare deadlines only in the service, with `utcnow()` (never in templates or routers). Deadlines are entered in the display timezone and converted by `utils/time.parse_local_datetime`. Put the whole "can this still be changed?" rule in one `_closed_reason(...)` that returns the friendly message or `None`; the service raises it and the template shows it, so the rule and its text never drift. A graded item is locked through its review row (`grade IS NOT NULL`); load the item `FOR UPDATE` before checking so a concurrent grade cannot slip in. Shared text validation: `utils/validators.required_text`.

## Search, filters and status flips (proposals now; feedback and term papers later)
Reference: `services/proposals.py`. A list route doubles as its own filter: the form uses `hx-get` with `hx-select="#table-id"`, so no second route is needed. Text search is a plain `ILIKE` with `%`, `_` and `\` escaped in the repository (`_like`). A status that mirrors another row (B19: `proposal_status` follows the term paper) is never taken from a request; the code that creates or deletes the other row sets it in the same transaction, after loading the parent `FOR UPDATE`.
Reference: `services/term_papers.py`. **Lock order is always parent first, then child** (proposal, then term paper) in every service that touches both, so concurrent requests cannot deadlock. Validate input before opening the transaction so a bad request changes nothing.

## Membership and request rows (collaboration now)
Reference: `services/collaboration.py`. Move rows through states with a status column and never delete history; the only delete is a requester cancelling their own pending request. Exactly one private function (`_activate`) creates or reactivates a membership, so a rule like "the owner is never a member" is written once. Memberships start only from the user's own request. Lock the parent row (`FOR UPDATE`, parent before child) before any transition, then re-read the child row with `populate_existing` so you act on its current state. If the parent is graded, refuse every change to what hangs off it.

## Auth, session and CSRF
- Routes get the user only through `Depends(get_current_user)` or `Depends(require_role("professor", "TA"))` from `app/routers/deps.py`. Never read the session or passwords elsewhere; only `services/auth.py` knows about passwords (so IIIT CAS can replace it later).
- The user is re-loaded each request: deactivation (B4) or a `CURRENT_SEMESTER` change ends sessions immediately.
- CSRF is global: every POST/PUT/PATCH/DELETE needs the session token, sent by HTMX automatically (`hx-headers` on `<body>`) or as a hidden `csrf_token` field in plain forms.
- Deferred: login rate limiting, password reset/change, IIIT CAS.

## Frontend building blocks
- **Layout:** every page extends `base.html` and fills `title`, optional `breadcrumb` and `content`. The navbar, the toast area, the confirm dialog, the loading bar and the CSRF header come from the base; do not repeat them.
- **Macros:** `components/_macros.html` (`page_header`, `breadcrumb`, `status_badge`, `role_badge`, `empty_state`, `field`, `placeholder_card`). Add a macro only when three or more places need it. Inputs take `maxlength` from `limits` (`limits.MODULE_NAME`), the same constants the services check.
- **Style:** Bootstrap classes plus the helpers in `static/css/app.css` (colours are tokens in `:root`); no inline `style=`. Markdown output is wrapped in `<div class="prose">`.
- **Feedback (toasts):** every write route that answers an HTMX request calls `notify(response, "Saved.", focus="module-3")` (`core/templating.py`), which sets an `HX-Trigger-After-Swap` header that `static/js/app.js` turns into a toast, scrolls to `focus` and highlights it. A route that ends in `HX-Redirect` calls `flash(request, "...")` first; `base.html` shows it once on the next page. Errors send the same header with `kind="danger"`. Do not put "Saved." alerts inside partials.
- **`static/js/app.js`:** the only script file (no inline JS, no `onclick`/`hx-on`). It handles toasts, the styled confirm dialog (it reuses the `hx-confirm` text), the top loading bar, `form[data-reset]` (clear and close after success), `data-copy` buttons and the modules Edit mode.
- **Edit modes (modules page):** Edit opens a menu (Add, Reorder, Delete, Edit details); `data-mode` on `#modules-wrap` shows only the controls marked `.mode-add`, `.mode-reorder`, `.mode-delete` or `.mode-details`. Only Reorder is a draft (Save posts `POST /modules/order`, Cancel reloads); the others save at once. A paper delete from this page uses `DELETE /papers/{id}?from=modules`.
- **Inline edit:** a detail card holds two blocks, `div.collapse.show.edit-toggle` (the content, with icon buttons for edit and delete) and `div.collapse.edit-toggle` (the form with Save and Cancel). The pencil and Cancel are `data-bs-toggle="collapse" data-bs-target=".edit-toggle"`, which flips both blocks without JS. Icon-only buttons need an `aria-label` and a `title`; delete keeps `hx-confirm`. Style them `btn btn-link icon-btn` (add `danger` for the trash): no box, grey, cobalt/crimson on hover. The professor role colour is the purple token (`--sp-purple`).
- **Errors:** browsers get `errors/error.html`, HTMX gets a small alert body plus the error toast (not swapped), other clients get JSON; unexpected errors show a fixed message, never exception text. `base.html` carries an `htmx-config` meta that tells htmx not to swap 4xx/5xx bodies (the toast shows the message); do not remove it.
- **Repeated forms:** `field(..., uid=...)` appends a suffix to the element id so several forms on one page never share ids.
- **Contrast:** badge and button colours must keep 4.5:1 for text (white on `--sp-emerald`, white on amber `.text-bg-warning`); check new colours before adding them.
- **Page sweep:** `tests/api/test_page_sweep.py` renders every GET page as student, other student, TA and professor and checks status, internal links, one `<h1>`, unique ids, labelled inputs and `rel="noopener"`. **A new GET route must be added to `PAGES` there** (a guard test fails otherwise).

## Testing layers
| Folder | Proves | Session |
|---|---|---|
| `tests/unit` | pure helpers (validators, CSRF, import layering) | none |
| `tests/integration` | one service against the real schema, one rule per test | one rolled-back session (`db`) |
| `tests/api` | routes: status codes, partials, headers; plus the **sweeps** below | rolled-back session via `client` |
| `tests/workflows` | a whole user journey over HTTP, several roles in turn | rolled-back session |
| `tests/integration/test_concurrency.py` | real races between threads | real commits; every table emptied afterwards (`committed` fixture) |

The sweeps (`test_route_security.py`, `test_semester_isolation.py`, `test_delete_messages.py`) walk the app's routes, so **a new route is checked automatically** for login, CSRF, role and semester handling; add one line to a table there when the new route has a by-id path or a refusal message. Setup that a refused call must not undo has to be `db.commit()`ed first (a refused call rolls back the session). Concurrency tests use `_race(...)` and must assert an outcome that is valid for either winner.

## V1 rules coverage (rule -> where enforced -> main tests)
| Rule | Enforced in | Proven by |
|---|---|---|
| B1 only the professor manages TAs | `services/users.py` | `test_users_service`, route security |
| B2 only students submit | `services/submissions.py` | `test_submissions_service`, route security |
| B4 deactivated users are out at once | `services/auth.py` | `test_auth_service`, study workflow |
| B5 lowercase emails, one per semester | `services/users.py`, `auth.py` | `test_users_service`, `test_auth_service` |
| B6 only staff change modules and papers | `services/modules.py`, `papers.py` | module/paper service tests, route security |
| B7 ordering lock | superseded (column kept, not enforced) | `test_locked_flag_is_ignored`, `test_locked_flag_no_longer_blocks_anything` |
| B8 gap-free order numbers | `services/modules.py`, `papers.py` | service tests, `test_concurrency` |
| B9 unique bare DOI | `services/papers.py` | `test_papers_service`, `test_concurrency` |
| B10 no delete of a paper with graded summaries | `services/papers.py` | `test_papers_service`, delete messages, study workflow |
| B11 replies stay in their discussion | `services/discussions.py` | `test_discussions_service` |
| B12 author delete limits | `services/discussions.py` | service tests, delete messages, `test_concurrency` |
| B13 summary window and grading lock | `services/submissions.py` | service tests, `test_concurrency`, study workflow |
| B19 proposal status follows the term paper | `services/term_papers.py` | service tests, `test_concurrency`, creation workflow |
| B20 graded items are frozen | proposals, term papers, submissions, collaboration services | their service tests, delete messages |
| B21 to B23 collaboration | `services/collaboration.py` | service tests, `test_concurrency`, creation workflow |
| B26 limits, safe Markdown/URLs, friendly refusals | validators, `limits.py`, error handlers | `test_validators`, `test_error_translation`, delete messages |

Not in V1 (their tables are deferred): B3, B14 to B18, B24. Deferred by decision: B25 audit and the audit parts of B1 and B15. When a deferred phase is built, add its rows here.
