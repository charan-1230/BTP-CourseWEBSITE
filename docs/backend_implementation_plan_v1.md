I have gone through the project sources, particularly:

- Updated BTP Course Website requirements documentation.
- Final Database Design — including the latest decisions in Section 19.
- `PROJECT_CONTEXT_FOR_BACKEND.md`, which records the current implementation status.
- Previous discussions regarding ASRs, architecture, technology stack and database design.

Since the initial database implementation and verification are complete, we can now move to the backend implementation using the finalized **Layered Modular Monolith architecture with FastAPI, SQLAlchemy and PostgreSQL.**

I would decide the implementation order based on **functional dependencies, reusability of backend components, implementation complexity and the ability to test each module independently.**

# **1. Scope of Version 1**

| Module                                     | Version 1 |
| ------------------------------------------ | --------- |
| Local Authentication and Authorization     | Included  |
| User and Role Management                   | Included  |
| Course Module Management                   | Included  |
| Manual Research Paper Management           | Included  |
| Discussion Forum                           | Included  |
| Summary/Opinion Submissions                | Included  |
| Research Proposal Management               | Included  |
| Term Paper Management                      | Included  |
| Collaboration Management                   | Included  |
| Topic-based Paper Ordering API Integration | Deferred  |
| Evaluation, Grading and Feedback           | Deferred  |
| Feedback Upvotes                           | Deferred  |
| Issue/Objection Management                 | Deferred  |
| IIIT CAS Login                             | Deferred  |

**Important:** Manual addition, deletion, movement, reordering and locking of research papers will still be implemented in V1. Only the automatic topic-based paper ordering integration is deferred.

I am also interpreting your exclusion of Evaluation and Feedback as excluding all four types of grading, peer feedback, feedback upvotes, grade publication and faculty overrides.

# **2. Module dependency diagram**

Common foundation

Research study

Research creation

After implementing authentication and user management, the project naturally divides into two largely independent functional branches:

- **Research Study:** Modules, papers, discussions and summaries.
- **Research Creation:** Proposals, term papers and collaboration.

This also gives your team an opportunity to work in parallel.

# **3. Recommended backend implementation order**

00

**Backend Foundation**

Common infrastructure

01

**Authentication & Authorization**

Temporary local authentication

02

**User & Role Management**

Account and instructor administration

03

**Course Module Management**

Course content structure

04

**Research Paper Management**

Manual paper management and ordering

05

**Discussion Forum**

Discussions, comments and replies

06

**Summary/Opinion Submissions**

Student submissions and deadlines

07

**Research Proposal Management**

Creating and exploring research ideas

08

**Term Paper Management**

Adopting proposals and linking research work

09

**Collaboration Management**

Requests and collaborator lifecycle

10

**Version 1 Integration & Testing**

Complete workflow verification

# **4. Detailed implementation plan for each module**

## **Phase 0 — Backend Foundation**

Before implementing any functional module, establish the common backend infrastructure.

**Implementation scope:**

- FastAPI application initialization.
- Environment variables and configuration.
- PostgreSQL connection and SQLAlchemy session management.
- SQLAlchemy ORM models matching the existing database.
- Alembic baseline setup.
- Request validation schemas.
- Common exception and error handling.
- Transaction management.
- pytest setup with a separate test database.
- Common URL and Markdown validation utilities.

**Important considerations:**

The existing PostgreSQL schema is already created and tested. SQLAlchemy models should match that schema, and Alembic should establish a baseline rather than recreate the tables.

There is no need to redesign the database or change the architecture.

## **Phase 1 — Authentication and Authorization**

Even though IIIT CAS Login is deferred, authentication and authorization cannot be deferred because almost every other module depends on them.

**Implementation scope:**

- Temporary email/password-based login.
- Logout.
- Secure password hashing.
- Session-based authentication.
- Retrieving the currently authenticated user.
- Professor, TA and student role checks.
- Active account verification.
- Current semester verification.
- CSRF protection for state-changing requests.

**Database table:** `users`

**Why first?**

Every subsequent module requires the identity and role of the user performing an operation.

Design authentication so that the temporary login mechanism can later be replaced by IIIT CAS without changing the authorization logic in other modules.

## **Phase 2 — User and Role Management**

**Implementation scope:**

- Initial professor bootstrap script.
- Professor adds TAs.
- Professor removes/deactivates TAs.
- Student account provisioning.
- View user profiles.
- Update permitted profile information.
- Manage GitHub usernames.
- Account deactivation.
- Semester-based user isolation.

**Database table:** `users`

**Backend rules:** B1, B4, B5.

**Why now?**

Once this module is completed, you will have actual professor, TA and student accounts that can be used to develop and test every subsequent module.

**Decided surface (minimal):** 5 routes (`GET /users`, `POST /users/tas`, `POST /users/{id}/active`, `GET /profile`, `POST /profile`) and 2 scripts (`scripts/bootstrap_professor.py`, `scripts/provision_users.py`). Only the professor manages the team (add TA, deactivate/reactivate TA). The team list shows the professor and TAs only; deactivating students or the professor is not offered (owner decision during FE-1). A deactivated account of any role is still locked out at once (B4); every user edits only their own GitHub username. No role-change endpoint, no password change/reset yet.

For V1, I suggest provisioning student accounts through a development or administrative script rather than implementing a separate public registration system that might become unnecessary after CAS integration.

## **Phase 3 — Course Module Management**

**Implementation scope:**

- Create a course module.
- View all course modules.
- Update module name and description.
- Delete empty, unlocked modules.
- Reorder course modules.
- Maintain sequential module ordering.
- Lock/unlock paper ordering within a module.

**Database table:** `course_modules`

**Backend rules:** B6, B8. **B7 is superseded** after manual testing: the lock flag is no longer read or written (column kept); order is saved in one go by `save_order` (`POST /modules/order`) from an Edit/Save page, and the per-item move routes were removed.

**Decided surface (minimal):** 5 routes (`GET /modules`, `POST /modules`, `POST /modules/{id}` for name/description/lock, `POST /modules/{id}/move` with up/down, `DELETE /modules/{id}`). Any logged-in user can view; only TA/professor write (B6). **B7 in this phase:** `ordering_locked` is enforced by the backend (the database has no lock support): a locked module cannot be moved, cannot be swapped past by a neighbour, and cannot be deleted. Phase 4 applies the same flag to papers (add, move, reorder, delete on source and destination module). B8: new module at max+1, swap on move, renumber on delete, serialised per semester with an advisory lock.

**Why before research papers?**

According to the finalized database design, every research paper must belong to exactly one course module.

This is also a relatively simple module that helps establish the implementation pattern for routers, services and repositories before moving to more complicated workflows.

## **Phase 4 — Research Paper Management**

**Implementation scope:**

- Manually add a research paper to a module.
- View research paper details.
- Update paper metadata.
- Store paper URL, PDF URL and DOI.
- View papers in their defined order.
- Move papers between modules.
- Reorder papers within a module.
- Delete research papers with the required integrity checks.
- Respect ordering locks.
- Prevent duplicate DOIs within a semester.

**Database tables:** `research_papers`, `course_modules`

**Backend rules:** B6–B10.

**Decided surface (minimal):** 5 routes (`GET /papers/{id}`, `POST /modules/{id}/papers`, `POST /papers/{id}`, `POST /papers/{id}/move` with `direction` (reorder) or `module_id` (move), `DELETE /papers/{id}`). Papers are listed inside `GET /modules`, so no list route. Anyone logged in views; only TA/professor write (B6). B7: a locked module refuses add, reorder, delete and move (source and destination); metadata edits stay allowed. B8: append at count+1, swap (both swapped papers get `placed_by_user_id`/`placed_at` updated, as does a cross-module move), renumber on delete/move, under the shared per-semester advisory lock. B9: bare lowercase DOI, unique per semester. B10: delete refused when any submission is graded; the confirm text shows cascade counts. `submission_enabled`/`submission_deadline` are edited in Phase 6.

**Not included:** Topic-based research paper discovery and automatic ordering API integration.

**Why now?**

Research papers form the central entity for the research study part of the website. Discussions and summary submissions cannot exist without them.

This is also the first module involving relatively complex transaction management, especially for paper movement and reordering.

## **Phase 5 — Discussion Forum**

**Implementation scope:**

- Create a discussion for a research paper.
- View discussions associated with a paper.
- Edit and delete discussions subject to permissions.
- Add comments.
- Reply to comments.
- Retrieve nested comment threads.
- Edit and delete comments.
- Instructor moderation.
- Prevent cross-discussion replies and comment cycles.

**Database tables:** `discussions`, `discussion_comments`

**Backend rules:** B11, B12.

**Decided surface (minimal):** 7 routes (`POST /papers/{id}/discussions`, `GET /discussions/{id}`, `POST /discussions/{id}`, `DELETE /discussions/{id}`, `POST /discussions/{id}/comments` (a reply when `parent_comment_id` is sent), `POST /comments/{id}`, `DELETE /comments/{id}`). Discussions are listed on the paper page, so no list route. Any logged-in user reads, posts and replies; only the author edits; TA/professor moderate by deleting. B11: the parent must be in the same discussion and is never changed after creation. B12: an author deletes a discussion only if nobody else commented, and a comment only if it has no replies; staff delete any (cascade counts in the confirm text). Write paths lock the discussion row (`FOR UPDATE`) so count-then-delete rules cannot race.

**Why before submissions?**

Discussions and submissions are independent of each other, so either can technically be implemented first.

I recommend discussions first because they introduce reusable patterns for user-generated content, Markdown validation, ownership checks and moderation.

## **Phase 6 — Summary/Opinion Submissions**

**Implementation scope:**

- Students submit summaries/opinions for a research paper.
- View their own submissions.
- Edit existing submissions.
- Enforce one submission per student per paper.
- Enable/disable submissions by instructors.
- Configure paper-specific submission deadlines.
- Instructors view the list of submissions.
- Instructors view individual submissions.

**Database tables:** `paper_submissions`, `research_papers`

**Backend rules:** B2, B13, B20.

**Decided surface (minimal):** 4 routes (`POST /papers/{id}/submission` create-or-edit by a student, `POST /papers/{id}/submission-settings` for TA/professor (enabled flag and deadline), `GET /papers/{id}/submissions` staff list, `GET /submissions/{id}` author or staff). The student's own summary and the settings form live in a panel on the paper page (`submissions/_panel.html`), so there is no route for "my submission". B2: only students submit. B13/B20: create and edit only while the paper is enabled, before its deadline and until graded; one `_closed_reason` gives both the rule and the UI message; there is no delete. The deadline is entered in the display timezone and stored in UTC. Students never see other students' summaries.

**Not included:** Grading, review feedback, grade publication and objections.

After this phase, the entire basic research study workflow will be functional.

Instructor creates course modules

Instructor adds and orders papers

Students study the papers

Participate in discussions

Submit summaries/opinions

## **Phase 7 — Research Proposal Management**

**Implementation scope:**

- Create research proposals.
- View all proposals.
- View individual proposals.
- Edit proposals.
- Delete proposals subject to permissions.
- Add public research paper reference links.
- Search and filter proposals.
- Display available/taken status.
- Display associated term paper when taken.

**Database table:** `proposals`

**Backend rules:** B19, B20, B26.

**Decided surface (minimal):** 5 routes (`GET /proposals` with `q`, `status`, `mine` filters (the filter form re-uses it via `hx-select`), `POST /proposals`, `GET /proposals/{id}`, `POST /proposals/{id}`, `DELETE /proposals/{id}`). Any role creates and reads; only the author edits; the author or the professor deletes (design 17.4.7). B19: `proposal_status` is never set from a request; Phase 8 flips it with the term paper in one transaction (locking the proposal row first), and Phase 7 refuses to delete a taken proposal and shows the term paper. B20: a graded proposal cannot be edited or deleted; delete is also refused for graded feedback or an existing objection. B26: title/description limits, Markdown through the filter, reference links https-only (max 20), `ILIKE` search with wildcards escaped.

**Why before term papers?**

Every term paper must originate from an existing proposal, according to the finalized database design.

Also, proposals do not directly depend on the `research_papers` table because their references are stored as public URLs rather than foreign keys.

Therefore, this module can be developed independently of Phases 3–6.

## **Phase 8 — Term Paper Management**

**Implementation scope:**

- Create a term paper from an available proposal.
- View all term papers.
- View individual term paper details.
- Update permitted term paper information.
- Store public GitHub repository or document links.
- Delete term papers subject to permissions.
- Maintain proposal available/taken status.
- Enforce one term paper per proposal.
- Enforce ownership permissions.

**Database tables:** `term_papers`, `proposals`

**Backend rules:** B19, B20.

**Decided surface (minimal):** 5 routes (`POST /proposals/{id}/term-paper` create from an available proposal, `GET /term-papers`, `GET /term-papers/{id}`, `POST /term-papers/{id}`, `DELETE /term-papers/{id}`). The create form sits on the proposal detail page, so there is no "available proposals" route. Any role may start one and becomes the owner; only the owner edits; the owner or the professor deletes. B19: create and delete each run in one transaction that loads the proposal `FOR UPDATE` first (lock order: proposal, then term paper) and sets `proposal_status` (`taken` / `available`); this service is the only writer of that status. B20: a graded term paper cannot be edited (link included) or deleted; delete is also refused for graded feedback or an existing objection. The link must be https.

**Important transaction:**

Begin transaction

Verify proposal is available

Create term paper

Set proposal status to taken

Commit transaction

Both operations succeed together or both are rolled back.

There is no need to implement GitHub API integration, file uploads or version management in this module.

## **Phase 9 — Collaboration Management**

**Implementation scope:**

- Request collaboration on a term paper.
- View collaboration requests.
- Accept/reject requests.
- Cancel pending requests.
- Owner directly adds collaborators.
- Owner removes collaborators.
- Collaborators withdraw.
- Reactivate previous collaborators.
- View active collaborators.
- Prevent duplicate pending requests.
- Enforce owner and collaborator permissions.

**Database tables:** `term_paper_collaborators`, `collaboration_requests`, `term_papers`

**Backend rules:** B21, B22, B23.

**Decided surface (minimal, overrides the scope bullets above where they differ):** 4 routes (`POST /term-papers/{id}/requests`, `POST /collaboration-requests/{id}` with `decision=accept|reject`, `DELETE /collaboration-requests/{id}`, `DELETE /term-papers/{id}/collaborators/{user_id}`); viewing is a panel on the term paper page. **Every membership starts with the user's own request**: there is no owner "add directly" and no owner re-adding; a removed or withdrawn user rejoins only by a new request the owner accepts, which reactivates the existing row. B21: the owner never becomes a member (single writer `_activate`), cannot request, and an active member cannot request. B22: only the owner resolves; accept + membership in one transaction; removal sets `removed`, leaving sets `withdrawn`, rows are kept. B23: only the requester cancels, only while pending, the row is deleted. B20: once the term paper is graded, requesting, resolving, removing and withdrawing are refused (cancelling a pending request is not a membership change and stays allowed). Every write locks the term paper row first. Active collaborators get no extra edit rights on the term paper.

**Why last among functional modules?**

This module depends on users, term papers, ownership and proposal adoption.

It also has a more complicated lifecycle than most other modules.

Removed or withdrawn collaborators can later rejoin by reactivating their existing membership. Owners can also directly add collaborators. Cancelled requests are deleted, not stored with a cancelled status.

The local collaboration management remains separate from actual GitHub repository permissions.

## **Phase 10 — Version 1 Integration and Testing**

Testing should happen throughout development, but this final phase focuses on interactions between modules.

Verify complete workflows, including authentication, role permissions, semester isolation, transactional consistency, concurrent requests, deletion policies, deadline enforcement and database integrity.

The final integration tests should cover both complete research study and research creation workflows.

**Done (Phase 10):** no new routes or rules. Added route sweeps over every route (login, CSRF, roles B1/B2/B6, semester isolation, friendly delete refusals), two end-to-end workflows (research study, research creation), six real-concurrency tests (B8, B9, B12, B13, B19, B22/B23) and a column-level schema check. The concurrency tests found one real defect, fixed: two simultaneous first summaries hit the unique constraint (the paper row is now locked in `save_submission`). `docs/CONVENTIONS.md` has the testing layers and the rule-to-test coverage table. Rules B3, B14-B18, B24 belong to deferred tables; B25 (audit) is deferred by decision.

# **5. How to divide work between team members**

If multiple team members are implementing the backend, there is no need to strictly follow a sequential order for every module.

Complete the common foundation together, then split the implementation.

**Common work**

Backend setup → Authentication → User management

Track A

**Research Study**

Course Modules

Research Papers

Discussion Forum

Summary Submissions

Track B

**Research Creation**

Proposals

Term Papers

Collaboration

**Integration and System Testing**

The two tracks have very few functional dependencies on each other in V1, making this a natural division of work.

# **6. Implementation approach within each module**

Two principles apply to every module: the code must be easy to maintain, extend and understand, and it must be the minimal code that satisfies the requirement (see `docs/CONVENTIONS.md`).

Since we have already finalized the layered architecture, I recommend implementing each functional module completely across the layers before moving to the next module.

**SQLAlchemy Models & Validation Schemas**

Data representation and input validation

**Repository Layer**

Database queries and persistence

**Service Layer**

Business logic, authorization and transactions

**Router Layer**

FastAPI endpoints

**Module Testing**

Unit tests and database integration tests

Avoid implementing all repositories first, then all services, then all routers. That approach delays functional testing and makes integration problems harder to identify.

The Jinja2 and HTMX presentation layer can subsequently use the same services.

# **7. Database tables used in Version 1**

Existing database tables

# **18**

Actively used in V1

# **10**

10 active tables8 deferred tables

| Actively used in V1        | Deferred functionality |
| -------------------------- | ---------------------- |
| `users`                    | `submission_reviews`   |
| `course_modules`           | `proposal_reviews`     |
| `research_papers`          | `term_paper_reviews`   |
| `discussions`              | `feedback_reviews`     |
| `discussion_comments`      | `feedback`             |
| `paper_submissions`        | `feedback_upvotes`     |
| `proposals`                | `graded_item_issues`   |
| `term_papers`              | `audit_logs`           |
| `term_paper_collaborators` |                        |
| `collaboration_requests`   |                        |

**Do not remove the deferred tables from PostgreSQL.** Keep the existing 18-table database intact. The deferred tables may still be represented in the ORM and queried for integrity checks, even though their functional write workflows are not exposed in V1.

# **8. Important decisions and clarifications**

There are a few additional points I noticed while reviewing the project sources.

| Area                   | Recommendation                                                                                                    |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Audit logging          | Deferred (confirmed). Table only; no backend audit writes in the initial versions. |
| Authentication         | Temporary local authentication with secure sessions.                                                              |
| Student registration   | Provision accounts through a script for now.                                                                      |
| Semester purge         | Keep as a separate administrative script, not a functional backend module.                                        |
| Graded-item protection | Implement existing edit/delete integrity checks even though grading is deferred.                                  |
| Testing                | Test every module immediately after implementation.                                                               |
| Database               | No schema changes required for the planned V1 scope.                                                              |

**Decision (confirmed 2026-12-04):** audit logging is not part of the initial versions. The `audit_logs` table exists (empty) only so the database supports future auditing; the backend does not write to it. Rule B25 and the audit parts of B1 and B15 in Section 19.3 of the design are deferred accordingly.

# **9. Final recommended sequence**

For actual development, I would follow this sequence:

| Order | Module                           | Relative complexity |
| ----- | -------------------------------- | ------------------- |
| 0     | Backend Foundation               | Medium              |
| 1     | Authentication and Authorization | Medium              |
| 2     | User and Role Management         | Low–Medium          |
| 3     | Course Module Management         | Low                 |
| 4     | Research Paper Management        | Medium–High         |
| 5     | Discussion Forum                 | Medium              |
| 6     | Summary/Opinion Submissions      | Medium              |
| 7     | Research Proposal Management     | Low–Medium          |
| 8     | Term Paper Management            | Medium              |
| 9     | Collaboration Management         | Medium–High         |
| 10    | Integration and System Testing   | —                   |

This order gradually increases the complexity of the backend, respects entity dependencies, allows independent testing and avoids implementing any unnecessary external integration in the first version.

**The immediate next step should be Phase 0 — Backend Foundation.** Before writing its code, we should finalize the backend folder structure, common conventions, SQLAlchemy model strategy, transaction boundaries and testing strategy. These decisions will be reused across all subsequent modules.