# Frontend Implementation Plan: Version 1

This is the frontend counterpart of `docs/backend_implementation_plan_v1.md`. Work happens phase by phase: for each phase we plan first, then build, then test, exactly as we did for the backend.

**Source material:** the Google Stitch export in `docs/stitch_academic_research_platform_frontend/` (17 screens as `code.html` + `screen.png`, and two design-system files, `scholarpulse/DESIGN.md` and `academic_editorial_workspace/DESIGN.md`). The designs are **reference only**: we take the palette, typography and general layout ideas, not the Tailwind markup, and we drop everything V1 does not support.

**Decisions recorded (owner):**
1. **Page structure follows the designs.** A screen that is its own page in a design stays its own page; we restyle and simplify it but do **not** merge it into another page or split it further. Where a design has no separate page (for example "add module", "add paper", "start discussion", "add TA"), a short inline form on the existing page is fine.
2. **Submit summary/opinion is a separate page** (as in the design), not a panel inside the paper page. The proposal upload form is likewise its own page (see sections 3, 7 and 8).
3. We may change styles, layout inside a page and colors freely; we remove features V1 does not support, and add UI for important V1 features the designs miss.

# 1. Goal and approach

- **Server-rendered pages**: Jinja2 templates + HTMX partial swaps + Bootstrap 5, served by the existing FastAPI app. No React/Vue, no JSON API, no build step.
- The backend is finished and tested (268 tests). The frontend **uses the existing routes as they are**. Every V1 route already returns either a full page or the HTMX partial the page swaps in, and the templates in `app/templates/` (about 480 lines) already call all of them. So this work is mostly **restyling and restructuring existing templates into a polished, consistent UI**, not new plumbing.
- A handful of tiny backend additions (context variables for breadcrumbs, names, an error page, and two plain GET form pages) are listed in section 7. Each is tested and nothing else in the backend changes.

# 2. Principles

Both project principles apply to every phase (see `docs/CONVENTIONS.md`):

1. **Easy to maintain, extend and understand.**
2. **Write the minimal code that satisfies the requirement.**

Frontend rules that follow from them:

- **One reusable macro per UI element** (page header, status badge, role badge, empty state, confirm button, form field, breadcrumb, card) in `app/templates/components/`. A page never hand-writes markup that a macro already provides.
- **Bootstrap utilities and components first**; a small custom layer (`app/static/css/app.css`) only for the theme. No inline styles, no inline `<script>`, almost no custom JavaScript.
- **No new routes**, except where a phase says so explicitly. The only planned exceptions are the two form pages that the designs make separate (T7, T8 in section 7). The HTMX pattern stays: a write route returns the partial, the page swaps it into one target id; a separate form page, on success, sends the user onward with `HX-Redirect`.
- **Role differences are in the template** (`current_user.role`), but the service already enforces them. A hidden button is never the protection.
- **Simple and friendly over impressive**: plain labels, clear empty states, one primary action per screen, errors in plain sentences (the backend already produces them).
- **Keep tests green.** Existing route tests assert some UI text (for example "Add module", "Submit"). A phase may change those strings in the tests deliberately; it may not leave a test failing.

# 3. What the designs contain, and what V1 does with each screen

| Design folder | V1 page / route | Keep | Drop (not in V1 or not in the docs) | Phase |
|---|---|---|---|---|
| `student_research_study_module_list` | `GET /modules` | Modules in order with their papers, paper position numbers, "Add paper to module", up/down, delete, lock badge, staff-only controls | "AI semantic reordering engine" (ordering API is deferred), citation counts, tags, venue chips, drag handles, edit-mode/view toggle, syllabus index, auto-save banner | FE-2 |
| `research_paper_detail_paxos_made_simple` | `GET /papers/{id}` | Title, year, DOI, paper link, PDF link, abstract, discussions list with "Create discussion", a compact **submission status card** (student: status, deadline, button "Submit / Edit summary" that opens the separate page), instructor card (deadline + open/closed, link to submissions) | Cohort completion ring, keywords, "synopsis" blocks, BibTeX/download, Turnitin note, grading-protocol text, role switcher | FE-2, FE-3, FE-4 |
| `discussion_detail_paxos_made_simple` | `GET /discussions/{id}` | Title, author with role badge, time, Markdown body, nested replies, reply box, edit/delete (own), moderation delete (staff) | Telemetry, endorsements, related threads, views/saves, "verified answer", invariant map, notify/pin options, save draft, sorting tabs | FE-3 |
| `submit_summary_opinion_paxos_made_simple` | **Separate page** `GET /papers/{id}/submission` (new, T7); saves with the existing `POST /papers/{id}/submission` | Breadcrumb, paper card (title, year, link), deadline, closed reason, textarea with Markdown hint, "Submit" / "Save changes", "Cancel and return to paper" | Word targets, guiding prompts, autosave/draft (no drafts in the backend), single-blind label | FE-4 |
| `research_paper_submissions_paxos_made_simple` | `GET /papers/{id}/submissions` (staff) | Student name, submitted/edited time, preview, link to the summary | Status tabs, graded/pending counts, assigned reader, word count, pagination, filters | FE-4 |
| `submission_review_paxos_made_simple` | `GET /submissions/{id}` | Student, time, rendered summary, back link | Whole grading panel (scores, rubric, feedback, staff notes): **placeholder card** "Grading arrives in a later version" | FE-4 |
| `ideas_for_new_research` | `GET /proposals` | Title, status badge (available/taken), date, search box, status filter, "mine" filter, "New proposal" button (links to the separate page) | Stats counters, REF codes, prerequisites, scope, claimant lines, topic chips, pagination | FE-5 |
| `upload_research_idea_scholarpulse` | **Separate page** `GET /proposals/new` (new, T8); saves with the existing `POST /proposals` | Title, description (Markdown), reference links, "Cancel and return to proposals", "Submit proposal" | Math toolbar, write/preview tabs, DOI search/attach, draft saving | FE-5 |
| `research_idea_detail_disaggregated_log_replication` | `GET /proposals/{id}` | Title, status, author, date, Markdown description, reference links, term paper block when taken, "Start term paper", edit, delete | Hardware/taxonomy/milestone cards, contact buttons; the grading and feedback sections become **placeholder cards** | FE-5 |
| `term_papers_scholarpulse` | `GET /term-papers` | Title, owner, source proposal, link, date | DOI, pages, domains, milestone, advisor | FE-6 |
| `term_paper_detail_zero_copy_raft_quorum_offloads` | `GET /term-papers/{id}` | Title, owner, source proposal, description, repository link, edit, delete, **collaboration panel** (collaborators, request, accept/reject, cancel, leave/remove) | Manuscript upload and version history (links only), role simulator, grading/override, rubric, feedback (placeholders) | FE-6 |
| `ta_management_scholarpulse` | `GET /users` (professor) | Add TA form, one-time temporary password notice, list of the professor and TAs with role and status, deactivate/reactivate TA only | GTID, specialty, schedule, stats, "remove TA" (V1 deactivates instead) | FE-1 |
| `faculty_objections_scholarpulse`, `term_paper_objection_review_…`, `research_proposal_objection_review_…`, `summary_opinion_objection_review_…`, `student_feedback_objection_review_…` | **None.** Objections, grading, overrides and feedback are deferred | Nothing | All five screens. No navigation entry, no page | n/a |
| `scholarpulse`, `academic_editorial_workspace` (DESIGN.md) | Visual direction | Palette, fonts, shapes, spacing (section 4) | Tailwind tokens, Material Symbols | FE-0 |

# 4. Visual direction

Taken from the ScholarPulse design system and mapped onto Bootstrap 5.3 through CSS variables in `app.css` (no Tailwind):

- **Colors:** midnight navy `#091426` (headers, primary buttons), cobalt `#1d4ed8` (links, active states, secondary actions), cool surface `#faf8ff` page background with white cards, emerald (darkened to `#057a55` in FE-7 so white text passes contrast) for "available/open/ok", amber for "locked/pending", crimson `#ba1a1a` for destructive actions.
- **Type:** headings in **Newsreader** (serif), body in **Inter**, monospace (JetBrains Mono) only for small metadata such as ids and timestamps. Loaded from Google Fonts like the designs.
- **Shape:** rounded cards (0.75rem), small radius controls, pill status badges, soft shadows instead of heavy borders.
- **Layout:** one centered container; list pages single column; detail pages main column plus a side column for actions/panels on large screens, stacked on phones. Sticky top navigation.
- **Icons:** Bootstrap Icons (CDN), used sparingly.
- We may change any of this if it makes the UI simpler; the aim is a calm, readable academic look.

# 5. What V1 needs that the designs do not show

The designs have no screens for these, so we design them in the same style:

- **Login** page and **Home** page (a short role-aware start page with links to the main sections).
- **Profile** page (GitHub username).
- **Error pages** (403, 404, 409, 500) and the inline **flash/alert** area used by HTMX errors.
- **Empty states** ("No modules yet", "No discussions yet", "No requests") and inline success/closed notices (for example "Submissions are closed").
- **Mobile navigation** (collapsed menu).

# 6. Navigation and placeholders

- **Top bar:** Modules, Proposals, Term papers, Team (professor only), Profile, current user + role badge, Log out. The active section is highlighted. There is no "Objections", "Grades" or "Feedback" entry in V1.
- **Placeholders (kept minimal):** only where a deferred feature sits *inside* a V1 page: the grading card on a submission, and the grading and feedback cards on proposal and term paper pages. Each is one small, visually quiet card ("Grades and feedback arrive in a later version") built from one shared macro, so it is removed in one place later. Nothing else is stubbed.

# 7. Small backend additions (read-only context, each tested)

| # | Change | Why | Phase |
|---|---|---|---|
| T1 | `core/error_handlers.py`: full-page requests get a styled error page (`errors/error.html`) instead of a bare `<h1>`. HTMX and JSON responses stay as they are | Friendly 403/404/409/500 pages | FE-0 |
| T2 | `core/templating.py`: expose the current path (for the active nav link) and the `limits` constants (so inputs get `maxlength` from the same source as the service checks) | Active nav; limits stay in one place | FE-0 |
| T3 | `routers/papers.py`: pass the paper's module (name, id) to the paper page | Breadcrumb "Modules / Module / Paper" | FE-2 |
| T4 | `routers/discussions.py` / `services/discussions.py`: the thread page also gets the paper (title, id) | Breadcrumb and back link | FE-3 |
| T5 | `routers/submissions.py`: the list and detail pages get the paper and module from the public `papers_service` / `modules_service` (same pattern as T4); `get_submission` is unchanged | Breadcrumb and back link | FE-4 |
| T6 | `services/proposals.py`: list also returns creator names (same `names_by_id` helper) | "by <name>" on proposal cards | FE-5 |
| T7 | New page route `GET /papers/{id}/submission` (student): renders the submit/edit page with the current text and the closed reason. The save route keeps its URL; its success response is decided in the phase plan (swap a status notice, or `HX-Redirect` back to the paper) | Submit summary is a separate page in the design | FE-4 |
| T8 | New page route `GET /proposals/new`; `POST /proposals` answers a form-page submit with `HX-Redirect` to the new proposal (tests updated) | Upload proposal is a separate page in the design | FE-5 |

T7 and T8 are the only new routes: plain GET pages that render a form and call existing services, so no rule, schema or permission changes. If a design idea needs more than this, it is dropped or listed under "Later".

# 8. Phases

## **Phase FE-0: Foundation: theme, layout and shared components**

**Scope:**
- Theme layer in `app.css` (colors, fonts, cards, badges, buttons mapped onto Bootstrap variables); fonts and icons loaded in `base.html`.
- New `base.html`: sticky navbar with role-aware links and the active link highlighted, mobile collapse, flash area (`#flash`), footer, page title block, optional breadcrumb block.
- `components/_macros.html`: `page_header`, `breadcrumb`, `status_badge`, `role_badge`, `empty_state`, `card`, `field` (label + input + help + `maxlength`), `confirm_button`, `placeholder_card`, `formatted_time`.
- Styled error page and the T1/T2 backend additions.
- Markdown content style (`.prose`: spacing, lists, code, quotes) used wherever `| markdown | safe` renders.

**Not included:** any page redesign beyond what the base layout changes.

**Tests:** existing suite stays green; new test that error pages render for 403/404/409 on a full-page request and stay minimal for HTMX/JSON; template smoke test that `base.html` renders for each role.

**Why first?** Every later phase uses the layout and the macros. Doing it once avoids rework.

**Done.** Decided surface: theme in `app.css` (Bootstrap variables, `.prose`, `.mono`, `.page-header`, `.empty-state`, `.placeholder-card`); `base.html` with sticky navy navbar (role-aware, active link, mobile collapse), `breadcrumb` and `content` blocks, `#flash`, footer; `components/_macros.html` with `page_header`, `breadcrumb`, `status_badge`, `role_badge`, `empty_state`, `field`, `placeholder_card`. Trimmed from the list above as unnecessary: `card` (plain Bootstrap), `formatted_time` (the `local_time` filter), `confirm_button` (`hx-confirm` on the button). T1 also covers unknown URLs (404/405) and unexpected errors (fixed 500 message, logged server-side). T2 adds `current_path` and `limits` to every template. Existing Markdown output is wrapped in `.prose`. Tests: `tests/api/test_error_pages.py`, `tests/api/test_layout.py`.

## **Phase FE-1: Auth pages and team management**

**Scope:**
- Login page (centered card, clear error), Home page (role-aware welcome and quick links), Profile page (GitHub username, saved notice).
- Team page for the professor (design: TA management): add-TA form, one-time temporary password notice with a copy button, table of the professor and TAs (role badge, Active/Deactivated), deactivate/reactivate for TAs only.

**Routes used:** `GET/POST /login`, `POST /logout`, `GET /`, `GET/POST /profile`, `GET /users`, `POST /users/tas`, `POST /users/{id}/active`.

**Not included:** password reset/change, remove-TA (V1 deactivates), TA specialties/schedules, any student management (owner decision: students are not listed or deactivated from the UI, and the backend no longer allows it).

**Tests:** existing auth/users route tests; page text updated where copy changes.

**Done.** Decided surface: login (card, typed email kept after a failed attempt), home (role-aware link cards; Team card for the professor), profile (details card, GitHub form, inline error on an invalid username), team page (staff table left, "Add a TA" card right, one-time password with Copy button, confirm before deactivating). Backend change by owner decision: `list_users` returns the professor and TAs only and `set_active` accepts TA targets only (anything else is 404); the "cannot deactivate yourself" check became unreachable and was removed. B4 is unchanged: a deactivated account is still locked out at once.

## **Phase FE-2: Modules and papers**

**Scope:**
- Modules page (design: module list): each module as a card with number, name, Markdown description, lock badge, and its ordered papers (position, title, year, link). Staff see: add module, edit (name, description, lock), up/down, delete, and per paper: up/down, move to another module, "Add paper". Students see a clean read-only list.
- Paper detail page: breadcrumb (T3), metadata (year, DOI, paper link, PDF link), abstract, staff edit form and delete (with the cascade counts in the confirm text), slots for the discussions list (FE-3) and the submission status card (FE-4).

**Routes used:** `GET/POST /modules`, `POST /modules/{id}`, `POST /modules/{id}/move`, `DELETE /modules/{id}`, `POST /modules/{id}/papers`, `GET /papers/{id}`, `POST /papers/{id}`, `POST /papers/{id}/move`, `DELETE /papers/{id}`.

**Not included:** drag-and-drop ordering, AI ordering, citation counts, tags.

**Tests:** existing module/paper route tests (strings updated), paper page renders breadcrumb.

**Done.** Decided surface: modules page with one card per module (number badge, Locked badge, paper count, Markdown description, papers labelled `module.position` such as `1.2`); staff see Add module / Edit / Delete / arrows / Add paper / Move to as Bootstrap collapses and buttons, students see a read-only list. Paper page: breadcrumb (T3: `modules_service.get_module`, now public), paper card with metadata and abstract, staff "Edit details" and Delete (cascade counts in the confirm text) and a "Saved." notice, submission panel in the side column and discussions below (both restyled in FE-4 / FE-3). Paper delete stays on the paper page only. The `field` macro gained `uid` so repeated forms get unique ids. No new routes. Tests added in `test_modules_routes.py` and `test_papers_routes.py`; note the existing tests rely on per-module/per-paper link counts (`/papers/{id}"` once per paper in the list, `/papers/{id}/move` three times), so keep those when restyling.

## **Phase FE-3: Discussions**

**Scope:**
- Discussions list on the paper page (title, author, role badge, comment count, time) with a "Start discussion" form.
- Thread page: breadcrumb (T4), discussion card with author role badge, nested comments with indentation, reply boxes, edit-in-place for own posts, delete with the reply-count confirmation, moderation delete for staff, "edited" marker, empty state.

**Routes used:** `POST /papers/{id}/discussions`, `GET /discussions/{id}`, `POST /discussions/{id}`, `DELETE /discussions/{id}`, `POST /discussions/{id}/comments`, `POST /comments/{id}`, `DELETE /comments/{id}`.

**Not included:** endorsements, sorting, drafts, notifications, "verified answer".

**Tests:** existing discussion route tests; thread renders nested replies and role badges.

**Done.** Decided surface: the discussions block on the paper page (heading with count, "Start discussion" collapse, cards with author + role badge, time, comment count and a 160-character excerpt) and the thread page (breadcrumb Modules / module / paper / Discussion, discussion card, nested comment cards with role badges and an "Author" marker, Reply and Edit as collapses, Delete with the existing confirm texts, "Add a comment" card). Reply indentation stops after four levels. Inline `onclick` JS was replaced by Bootstrap collapse. Backend: `users_repo.users_by_id` (name and role for badges; `Thread.people`, `Row.author` are now users) and T4 (`paper` and `module` passed to the thread page). No new routes. Dropped from the design: telemetry, endorsements, related threads, share/cite, sorting, drafts.

## **Phase FE-4: Summary submissions**

**Scope:**
- **Submit summary page** (separate, T7): breadcrumb, paper card, deadline, the backend's closed reason (form hidden when closed or graded), textarea pre-filled when editing, "Submitted/edited" line, "Submit" / "Save changes", "Cancel and return to paper".
- On the **paper page**: a compact submission status card. Students see open/closed, the deadline, whether they have submitted, and the button that opens the submit page. Staff see the open/closed switch with the deadline picker and a link to all submissions.
- Staff submissions list (name, time, edited marker, preview) and submission page (breadcrumb T5, rendered Markdown) with the grading **placeholder card**.

**Routes used:** `GET` (new, T7) and `POST /papers/{id}/submission`, `POST /papers/{id}/submission-settings`, `GET /papers/{id}/submissions`, `GET /submissions/{id}`.

**Not included:** drafts, word counters, rubric/grades, status tabs, pagination.

**Tests:** existing submission route tests (the panel assertions move to the new page); the new page renders pre-filled text, closed and graded states show the reason and hide the form, a non-student gets 403.

**Done.** Decided surface: the separate submit page `GET /papers/{id}/submission` (T7: `get_submit_page` = student check + the existing panel data; paper card, deadline badge, reason alert with no form when closed, the current text read-only if closed, form with `maxlength`, "Submit" / "Save changes", "Cancel and return to paper"); `POST /papers/{id}/submission` now answers `HX-Redirect` to the paper page; the paper page card (`_panel.html`) is "My summary" for students (status badge, deadline, "Submitted … View", "Submit summary" / "Edit summary" button or the closed reason) and the settings form (switch, deadline, "Saved." notice, "View submissions") for staff; staff list as cards with a preview; submission page with breadcrumb, rendered summary and the grading placeholder. Sweeps (route security, semester isolation) include the new route. Dropped: drafts, word targets/counters, prompts, tabs, counts, pagination.

## **Phase FE-5: Proposals**

**Scope:**
- Proposals page (design: ideas for new research): search box, status filter (any/available/taken), "mine" switch (filters use the existing `hx-get` + `hx-select` trick), proposal cards (title, status badge, author T6, date), and a "New proposal" button.
- **New proposal page** (separate, T8): title, Markdown description, reference links (one https URL per line), "Cancel and return to proposals", "Submit proposal"; on success the user lands on the new proposal.
- Proposal detail: Markdown description, reference links list, status, the term paper block when taken, "Start term paper" form when available, edit form (author, hidden when graded), delete (author/professor); **placeholder cards** for grading and feedback.

**Routes used:** `GET/POST /proposals`, `GET /proposals/new` (new, T8), `GET /proposals/{id}`, `POST /proposals/{id}`, `DELETE /proposals/{id}`, `POST /proposals/{id}/term-paper`.

**Not included:** reference attach by DOI search, math toolbar, preview tab, REF codes, pagination, statistics.

**Tests:** existing proposal route tests; filter form returns the filtered table.

**Done.** Decided surface: list page (filter card with labels, "New proposal" button, cards with status badge, creator, date and excerpt; T6: `list_proposals` returns `Row(proposal, creator)`); separate new-proposal page `GET /proposals/new` (T8, declared before `/proposals/{id}`), and `POST /proposals` now answers `HX-Redirect` to the new proposal (the tests read the id from that header via `tests/helpers.created_id`); detail page with main card (description, references) and a side column (term paper card with the inline "Start term paper" collapse when available, Manage card with Edit/Delete or the graded-lock notice, one placeholder card for grading and feedback), "Saved." notice after an update. Status text stays lowercase in the badge. Dropped: stats, REF codes, chips, pagination, math toolbar, preview tab, DOI attach, drafts.

## **Phase FE-6: Term papers and collaboration**

**Scope:**
- Term papers list (title, owner, source proposal, repository link, date).
- Term paper detail: owner, source proposal link, Markdown description, repository link with open button, owner edit form (hidden when graded), delete (owner/professor), **collaboration panel**: active collaborators, request form with message, owner's request list with Accept/Reject, requester's Cancel, member Leave / owner Remove, the "frozen after grading" notice; placeholder cards for grading and feedback.

**Routes used:** `GET /term-papers`, `GET/POST/DELETE /term-papers/{id}`, `POST /term-papers/{id}/requests`, `POST/DELETE /collaboration-requests/{id}`, `DELETE /term-papers/{id}/collaborators/{user_id}`.

**Not included:** manuscript upload and versions, GitHub handles of collaborators, role simulator.

**Tests:** existing term paper and collaboration route tests; panel shows the right buttons per role.

**Done.** Decided surface: list cards (owner, date, source proposal link, repository link, empty state with a link to proposals); detail page with breadcrumb, main card (owner, "Based on proposal" block, Markdown description, repository block with an "Open repository" button), a Manage card (Edit details collapse or graded-lock notice for the owner, Delete for owner/professor) with a "Saved." notice, and a side column with the collaboration panel (members with Remove/Leave, "Request to collaborate" collapse, request cards with status badge, Accept/Reject for the owner, Cancel for the requester, closed notice) and one placeholder card. No new routes or service changes; only the "Saved." flag in the router. Dropped: manuscript uploads and versions, DOI, domains, advisor, role simulator, grading and feedback panels.

## **Phase FE-7: Integration, polish and testing**

**Scope:**
- **Page render sweep**: for each role (student, TA, professor) open every GET page with sample data and assert 200 and no template errors; every internal link on the pages resolves (no 404).
- Responsive pass (phone, tablet, desktop), keyboard and label accessibility pass (focus rings, labels, contrast, headings order).
- Consistency pass: wording, badge colors, button hierarchy, confirm texts, empty states; remove unused CSS and macros.
- Update `docs/CONVENTIONS.md` with the frontend conventions (macros, theme, partial pattern, placeholder macro) and `docs/SETUP.md` with how to run the app locally and view it.

**Why last?** It checks the pages together and removes leftovers once every phase is done.

**Done.** What the final audit found and fixed: (1) htmx 2 does not swap 4xx/5xx responses by default, so the `#flash` error alerts would not have appeared in a browser; `base.html` now carries an `htmx-config` meta that swaps them (**to be confirmed once in a real browser**); (2) contrast: white text on amber warning badges and a darker emerald token (white on the old emerald was 4.4:1); (3) a skip-to-content link and `main id`; (4) buttons are dimmed while a request runs; (5) the new render sweep (`tests/api/test_page_sweep.py`: every GET page for four roles, internal links, one `<h1>`, unique ids, labels, `rel="noopener"`) found one real bug, duplicate `id="title"` on the staff paper page, now fixed with `uid`. All macros and CSS helpers were in use, so nothing was removed. Docs updated: `CONVENTIONS.md` (frontend conventions) and `SETUP.md` (section 4b, view the frontend, supported browsers). **Manual browser checks still to do:** a refused action shows the red alert; phone/tablet/desktop widths on `/modules`, a paper page, a thread, `/proposals/new`, `/term-papers/{id}`; Tab through one form; Chrome, Firefox, Edge (and Safari/iPhone if available).

# 9. Every V1 route has a screen

| Route group | Page / partial | Phase |
|---|---|---|
| `/login`, `/logout`, `/` | Login, Home | FE-1 |
| `/profile` | Profile | FE-1 |
| `/users`, `/users/tas`, `/users/{id}/active` | Team | FE-1 |
| `/modules…` | Modules page + table partial | FE-2 |
| `/papers/{id}`, move, delete, `/modules/{id}/papers` | Paper page | FE-2 |
| `/papers/{id}/discussions`, `/discussions…`, `/comments…` | Discussions list, thread | FE-3 |
| `/papers/{id}/submission` (GET new, POST), `/papers/{id}/submission-settings`, `/papers/{id}/submissions`, `/submissions/{id}` | Submit page, paper-page status card, staff list, detail | FE-4 |
| `/proposals…` (incl. new `GET /proposals/new`), `/proposals/{id}/term-paper` | Proposals list, new-proposal page, detail | FE-5 |
| `/term-papers…`, requests, collaborators | Term papers list, detail, collaboration panel | FE-6 |

# 10. Assumptions and later work

- Bootstrap, htmx, fonts and icons stay on CDNs for now (hosting is undecided). Vendoring them into `app/static` is a later, mechanical step.
- Markdown fields stay plain textareas with a "Markdown supported" hint; no live preview (it would need a new route).
- Confirm dialogs use the styled modal in `base.html` (text still comes from `hx-confirm`).
- No dark mode, no language switch, no notifications (avatars are initials only; the backend stores no pictures).
- **Later (after V1):** grading and feedback screens, objections and the faculty inbox, CAS login, paper-ordering assistant. Their designs are already in the Stitch folder for reference.
- The Stitch export (about 11 MB) can stay in `docs/` as reference or move to a separate branch/storage; the app never reads it.

# 11. Fixes after manual testing

Source: `docs/fixes.txt`. Done: toasts for every success and failure (replace the `#flash` alerts), styled confirm dialog, top loading bar, new items scroll into view and highlight (add module/paper), error pages redesigned (icon, code, Home/Browse buttons), light navbar, hero and tiles on home, module cards and paper rows closer to the Stitch list design, avatars, smaller type on phones. Modules page has Edit mode with one Save for ordering (B7 locking removed from behaviour, column kept). Removed the DOI field from forms and pages (kept in the database). Leave/removed notice for term-paper owners, change password on the profile page, "Activate" wording, proposals open on "Available" with a single "Show" dropdown (My proposals included), and in-app paper links on proposals (stored as `/papers/<id>` lines in `reference_links`; no schema change).
Needs a real browser check: toasts and highlight, confirm dialog, loading bar, Edit/Save ordering, phone layout.

Further fixes: search icon inside the search box (75/25 with the dropdown); the member who left or was removed sees their own notice; reference links must be one https link per line; the modules Edit button opens a menu of four modes (Add, Reorder, Delete, Edit details) so Save/Cancel appear only for Reorder; focus box has a gap to its content; larger spacing between cards, rows and sections.

Further fixes v2: search box on the term papers page; edit and delete are icons on the main block of proposals, term papers and discussions (the separate Manage cards are gone) and editing happens in place with Save/Cancel; more space above the Discussions heading; borderless Log out button.

Professor role colour is purple (`--sp-purple`, `.text-bg-purple`); edit and delete are boxless icon buttons (`.icon-btn`) on every detail page, including the research paper page (inline edit) and the modules Delete mode.
