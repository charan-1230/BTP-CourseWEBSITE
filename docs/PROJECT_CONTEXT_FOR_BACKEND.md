# BTP Course Website: project context for backend work

Paste or attach this file at the start of a new chat. It records every decision made so far (requirements, database, testing). The database phase is finished. **Backend V1 (phases 0-10) and the frontend (FE-0 to FE-7) are implemented and committed** (see section 9). Commit only when the user asks.

Last updated: 2026-12-05.

---

## 1. Project in one paragraph

A course website for a BTP (Part 2) project. Courses are organised around research papers. Students write paper summaries and discussion comments, propose and write term papers, give feedback to each other, and see grades once published. TAs and the professor review and grade. The professor is the admin.

**Stack:** FastAPI, Jinja2, HTMX, Bootstrap 5, PostgreSQL 14, SQLAlchemy 2.x, Alembic, pytest. **Architecture:** layered modular monolith (routers → services → repositories → models).

## 2. Source-of-truth documents

| File | What it is |
|---|---|
| `docs/BTP_Final_Database_Design_Revised.md` | The design. Sections 1–18 are the original design. **Section 19 (final, comes last) overrides anything above it that it changes.** Key sections: 9 (indexes), 10 (business rules), 11 (authorization matrix), 12 (issue-to-context mapping), 13 (query and concurrency patterns), 17 (deletion handling, R1–R9), 18 (data types, "App limit" lengths), 19.3 (backend-enforced rules B1–B26). |
| `docs/BTP_courseWebsite_documentaion_updated.pdf` | The requirements document. |
| `db/init_db.sql` | The DDL, 18 tables, 43 foreign keys. Matches the live DB exactly. |
| `db/db_commands.txt` | Role and grant setup, credentials, env values. |
| `db/tests/` | The database test suite (see section 8). |

Read the design doc's section 19.3 before writing any service code.

## 3. Product decisions (final)

- **Audit logging is not part of the initial versions.** The `audit_logs` table is created (and stays empty) only so the DB can support auditing later. The backend must not write audit events for now. Wherever a rule below mentions auditing, it is deferred.

- **Roles:** Professor (admin), TA, Student. One global role per user. One course only.
- A student cannot grade. A TA cannot also be a student in the course.
- Only the professor adds or removes TAs.
- **Semesters:** every user row belongs to one semester. Email is unique per semester (case-insensitive, `lower(email), semester`). The current semester comes from the `CURRENT_SEMESTER` env setting, and login selects the row for that semester.
- **Papers:** only public paper links are stored (no file uploads). The paper-ordering backend is a separate service, a placeholder for now. Hosting is deferred.
- **Auth:** IIIT central auth comes last. The first professor is bootstrapped manually (a script or SQL insert).
- **Grades:** visible to students only after a review is published. Publishing can never be undone. Effective grade is `COALESCE(faculty_override_grade, base grade)` and is not stored.
- **Objections:** a TA or the professor opens the objection window (sets `objection_deadline`) and can extend it. Only the professor resolves objections.
- **Deletion:** nothing is hard-deleted by the app for users (all FKs to `users` are RESTRICT). Users are deactivated (`is_active = false`) and their history stays. Graded items cannot be deleted through the app.
- UI: Bootstrap 5, server-rendered Jinja2 with HTMX for partial updates.

## 4. Database facts

**Server:** PostgreSQL 14.24 (Ubuntu), database `course`, on localhost:5432.

| Role | Purpose | Rights |
|---|---|---|
| `postgres` | superuser, setup only | everything |
| `admin` | owns the DB and the `public` schema; runs migrations and the semester purge | everything in `course` |
| `general_user` | the application role | `SELECT, INSERT, UPDATE, DELETE` on all tables; `USAGE, SELECT` on sequences; on `audit_logs` only `INSERT, SELECT`; cannot create or alter objects |

Environment values (from `db/db_commands.txt`, local dev only; keep real secrets in `.env`, which is git-ignored):

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=course
DATABASE_URL=postgresql://general_user:user@localhost:5432/course              # app runtime
MIGRATION_DATABASE_URL=postgresql://admin:admin@localhost:5432/course          # Alembic
CURRENT_SEMESTER=<e.g. Monsoon2026>
```

**Current state of the live DB:** 18 tables, 43 foreign keys, 0 rows everywhere, identity counters at their start (first row in each table gets ID 1), grants correct. No Alembic version table yet.

**Alembic note:** the schema was created by `init_db.sql`, not by Alembic. When setting up Alembic, create the models to match the existing schema, then stamp the DB to a baseline (or generate a baseline migration and `alembic stamp`). Do not let Alembic recreate tables. Constraint and index names are explicit (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`), so set the SQLAlchemy `MetaData(naming_convention=...)` or name each constraint so autogenerate sees no diff.

### Tables (18)

`users`, `course_modules`, `research_papers`, `discussions`, `discussion_comments`, `paper_submissions`, `submission_reviews`, `proposals`, `term_papers`, `term_paper_collaborators`, `collaboration_requests`, `term_paper_reviews`, `proposal_reviews`, `feedback`, `feedback_reviews`, `feedback_upvotes`, `graded_item_issues`, `audit_logs`.

### Schema conventions

- Primary keys: `BIGINT GENERATED ALWAYS AS IDENTITY`. Never insert an explicit id.
- Times: `TIMESTAMPTZ`. Grades: `NUMERIC(4,2)` with CHECK 0–10. Audit snapshots: `JSONB`.
- Enums: `VARCHAR(n)` plus a CHECK (not PG enum types).
- URLs: CHECK `^https?://`. DOI: CHECK `^10\.\d{4,9}/\S+$` (stored bare, lowercase). GitHub username has a CHECK.
- `course_modules.created_by_user_id BIGINT NOT NULL` (added in development, FK to `users`, RESTRICT).

### Constraints worth knowing when writing code

- **Delete policy:** 24 FKs point at `users`, all RESTRICT. 13 FKs are CASCADE: discussions and comments, comment replies, paper_submissions, the four review tables, feedback (from proposal and term paper), upvotes, collaborators and requests. Issue (objection) target FKs are RESTRICT. No SET NULL. ON UPDATE is NO ACTION. A failed delete raises `IntegrityError` (SQLSTATE 23503); the service must turn it into a friendly message (B26).
- **Paper positions:** `uq_research_papers_module_position` is `DEFERRABLE INITIALLY DEFERRED`, so swapping or renumbering positions inside one transaction works, and a violation shows up at commit.
- **No DB unique** on `module_order` or `doi`. The service enforces uniqueness per semester (B8, B9).
- **Review tables (four of them: submission, proposal, term paper, feedback):** override grade, override actor and override time are all present or all absent. An override needs a base grade. Publishing needs a base grade. One review per target (UNIQUE).
- **Objections (`graded_item_issues`):** exactly one target (CHECK), `issue_type` must match the target. Partial unique indexes allow only one *pending* objection per student per target (four indexes, one per target kind). Resolved ones may repeat.
- **Collaboration:** one pending request per user and paper (partial unique index). Pending needs no reviewer; resolved needs both reviewer and time.
- **Feedback:** exactly one of proposal or term paper is the target. One upvote per user per feedback.
- **Comments:** composite self-FK so a reply must be in the same discussion. A comment cannot be its own parent. Loops through reparenting are not caught (B11).
- **`audit_logs`:** both snapshots NULL is rejected. `general_user` cannot update or delete rows. `action_type` and `entity_type` have no DB check; the app owns that vocabulary. No FK on the target, so logs survive deletion of their target.
- Defaults: `placed_at` and `reviewed_at` default to `now()`, `request_status` defaults to `pending`, `collaborator_status` defaults to `active`.

## 5. Backend rules the service layer MUST enforce (B1–B26)

The DB accepts bad data for these (each was probed with a "GAP" test), so each needs a service check and a pytest test. Full text is in design doc section 19.3.

| # | Area | Rule |
|---|---|---|
| B1 | Roles | Only the professor adds or removes TAs. (Audit of role changes is deferred, see B25.) |
| B2 | Roles | Only a student may submit a summary or raise an objection. A TA cannot be a student in the course. |
| B3 | Roles | `reviewer_user_id` must be a TA or the professor. Only the professor sets `faculty_override_*`. |
| B4 | Users | Deactivated users cannot log in or create content. History stays. |
| B5 | Users | Login uses the row where `semester = CURRENT_SEMESTER`. Store email in lowercase. |
| B6 | Papers | Only a TA or the professor adds, moves, deletes or orders papers and modules. |
| B7 | Papers | Respect `ordering_locked` on both source and destination modules. |
| B8 | Papers | `module_order` is unique per semester, no gaps. Swap and renumber in one transaction. |
| B9 | Papers | `doi` is not duplicated within a semester. Stored bare and lowercase. |
| B10 | Papers | Refuse paper delete if any of its submissions is graded (R4). UI shows cascade counts first. |
| B11 | Discussions | Reject comment cycles. Never change `parent_comment_id` after creation. |
| B12 | Discussions | Authors delete their own discussion only if nobody else commented, and their own comment only if it has no replies. Instructors may delete any. |
| B13 | Submissions | Editable only while `submission_enabled`, before `submission_deadline` (NULL = no deadline), and never after grading (R9). |
| B14 | Reviews | A published review can never be unpublished. |
| B15 | Reviews | Publishing needs a base grade. Publish and objection deadline are set by a TA or professor. (Audit of each set or extension is deferred, see B25.) No deadline means objections never open. |
| B16 | Reviews | A grade write is an upsert (`INSERT ... ON CONFLICT (target) DO UPDATE`) replacing `reviewer_user_id` and `reviewed_at`. A TA edit never clears an override. |
| B17 | Objections | Student only, published review only, before `objection_deadline`, and eligible for the item: own summary, own feedback, own proposal, or for a term paper the owner or an active collaborator. |
| B18 | Objections | Only the author deletes their own *pending* objection. Only the professor resolves. Resolved objections are never deleted. |
| B19 | Proposals | `proposal_status` follows the term paper: `taken` on create, back to `available` on delete, same transaction. |
| B20 | Graded items | A graded item (summary, proposal, term paper, feedback) cannot be deleted via the app (R3) or edited after grading (R9). |
| B21 | Collaboration | The owner is never a collaborator, cannot request their own paper, nor can an active collaborator. |
| B22 | Collaboration | Only the owner resolves requests. Accepting creates or reactivates membership in the same transaction. Removing sets `removed`, withdrawing sets `withdrawn`, rejoining updates the existing row. |
| B23 | Collaboration | A requester deletes only their own pending request. |
| B24 | Feedback | No self-upvote. Edit or delete feedback only while ungraded. |
| B25 | Audit | **DEFERRED (future work).** The backend does not write audit events in the initial versions. The `audit_logs` table exists, empty, so the database supports auditing later. When it is added: write events in the same transaction as the change, never update or delete audit rows, never log secrets. |
| B26 | General | Friendly message for every refused delete (R7). Validate and escape every URL and Markdown field. Check the "App limit" lengths from design 18.2. |

## 6. Semester purge (final decision)

At the end of a semester the professor's data is removed by an **admin script** (to be written in `scripts/purge_semester.py` or `.sql`). It is not an app feature and runs as role `admin`, in one transaction. Delete in this order, always selecting by the semester's user ids:

1. `feedback_upvotes` (user_id)
2. `graded_item_issues` (raised_by_user_id)
3. the four review tables (reviewer_user_id)
4. `feedback` (author_user_id)
5. `term_paper_collaborators`, `collaboration_requests` (user_id, requester_user_id)
6. `term_papers` (owner_user_id)
7. `proposals` (created_by_user_id)
8. `discussion_comments`, then `discussions` (author_user_id)
9. `paper_submissions` (student_user_id)
10. `research_papers` (added_by_user_id)
11. `course_modules` (created_by_user_id)
12. `audit_logs` (actor_user_id)
13. `users` (the semester)

This order was tested end to end with `db/tests/purge_admin.sql`.

## 7. Decisions made during development (summary of design section 19)

1. Purge recorded as final (above).
2. `course_modules.created_by_user_id` added (NOT NULL, RESTRICT, no index).
3. Role names are `admin` and `general_user` everywhere (docs and DDL).
4. The backend-enforced rules are listed as B1–B26 in the design doc.
5. Tests leave the real DB empty (everything rolls back).
6. Schema, roles and grants are not changed without the user asking. If a problem appears, report it with a proposed fix and wait.
7. Defaults accepted: snake_case plural table names, explicit constraint names, URL check `^https?://`, no index on optional user FK columns, no DB check for `audit_logs.action_type`/`entity_type`.

## 8. Test suite status (as of 2026-12-04)

Folder `db/tests/`:

| File | Use |
|---|---|
| `run_all.sql` | 255 feature tests in one transaction, rolled back. **Run as `general_user` only.** `PGPASSWORD=user psql -h localhost -U general_user -d course -X -q -f db/tests/run_all.sql` |
| `purge_admin.sql` | Seeds a full second semester, purges it, checks counts return to baseline. Run as `admin`. |
| `perf.sql` | EXPLAIN ANALYZE on 11 key queries at about 2x expected volume. Run as `admin`. |
| `concurrency.sh` | Two-session races in a scratch schema `t_scratch` (dropped at the end). |
| `seed.sql`, `helpers.sql`, `features.sql`, `report.sql` | Parts used by the runners. |
| `scratch_schema.sql` | Generated from `init_db.sql` by sed. Regenerate after any `init_db.sql` change. |

Results: 255 of 255 feature tests pass (the design doc 19.4 still says 251; the real number is 255). Key queries take 2 ms or less at 500 users, 20k submissions, 50k audit rows. All six concurrency races are resolved by unique constraints. 18 of the tests are "GAP" probes documenting the B-rules above.

**After any test run that touches the real DB**, identity counters advance even though rows roll back. Reset them (as `admin`) with the guarded `ALTER TABLE ... ALTER COLUMN ... RESTART` block, which refuses to run if any table has rows. Not needed once real data exists.

## 9. Repository state

Branch `main`. Backend phases 0 (foundation), 1 (auth), 2 (users), 3 (course modules), 4 (research papers), 5 (discussions), 6 (summary submissions), 7 (proposals), 8 (term papers), 9 (collaboration) and 10 (integration tests) are implemented, plus the frontend FE-0 to FE-7; see `docs/CONVENTIONS.md` for the current layout. `scripts/` has `bootstrap_professor.py` and `provision_users.py`; `purge_semester` is still to be written. The tree below is the original plan.

```
app/
  core/          config, db session, security, dependencies (empty)
  models/        SQLAlchemy models (empty)
  repositories/  data access (empty)
  services/      business rules, B1–B26 live here (empty)
  routers/       FastAPI routes (empty)
  templates/     Jinja2 + HTMX partials (empty)
  static/        Bootstrap overrides, JS (empty)
db/
  init_db.sql  db_commands.txt  migrations/ (empty)  tests/
docs/            design md, requirements pdf
scripts/         bootstrap professor, semester purge (to be written)
tests/           pytest (empty)
.gitignore       ignores .env, __pycache__/, *.pyc
```

## 10. Suggested backend order (not yet agreed; confirm with the user)

1. Project scaffolding: `pyproject.toml`/`requirements.txt`, `.env.example`, `app/core/config.py` (reads `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `CURRENT_SEMESTER`), DB session.
2. SQLAlchemy 2.x models matching `init_db.sql` exactly, then Alembic baseline stamp.
3. Auth and users: temporary login (IIIT auth comes last), role dependencies, deactivated-user checks, bootstrap-professor script (B1–B5).
4. Modules and papers with ordering (B6–B10), then discussions (B11–B12), submissions (B13), reviews and publishing (B14–B16), objections (B17–B18), proposals and term papers (B19–B20), collaboration (B21–B23), feedback and votes (B24). Audit logging (B25) is not implemented in the initial versions.
5. Templates with HTMX, then the purge script, then IIIT auth.

pytest should run against a separate test database or a scratch schema, not the real `course` DB, and should include one test per B-rule.

## 11. Working agreements with the user

- Plan first, then execute, for any larger task.
- Do not execute against the DB, commit, or change schema, roles or grants unless asked.
- Report faithfully, including failures. Keep changes minimal.
- Engineering principles for all phases: (1) easy to maintain, extend and understand; (2) write the minimal code that satisfies the requirement (details in `docs/CONVENTIONS.md`). Check both again when reviewing each phase plan, and prefer the smallest set of routes.
- Explain choices where a default was picked, and wait for confirmation on anything that changes a decision above.

## 12. Still open or deferred

- Audit logging in the backend: deferred to a future version (decided 2026-12-04). Table only.

- Backend and frontend V1: done and committed. Deferred phases (reviews, grading, feedback, objections) wait for an explicit go-ahead.
- Hosting of the paper-ordering service: deferred (placeholder now).
- IIIT central auth: last step.
- `scripts/` purge script: not written (the professor bootstrap and student provisioning scripts exist).
- Git: V1 is committed on `main`; commit new work only when asked.
