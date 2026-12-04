# BTP Final Database Design — Revised and Consolidated

**Status:** Consolidated logical design incorporating `changes.txt` and the earlier course website/database decisions. Remaining implementation decisions are explicitly identified.  
**Database:** PostgreSQL · SQLAlchemy 2.x · Alembic  
**Architecture:** Python/FastAPI, layered modular monolith; HTML/CSS/HTMX + Jinja2; existing Python paper-ordering backend retained.  
**Scope:** One course; one global role per user; 100–250 typical members, approximately 500 considered for capacity.  
**Entity count:** 18.

This document supersedes the previous 20-entity database design. It is a logical design, not executable DDL. Source precedence: `changes.txt` overrides earlier requirements and schema choices where they conflict. The original course website requirements remain in force otherwise. The relevant project discussion confirms threaded replies, shared current grading, paper/module simplification and centralized auditing.

> **Audit decision (2026-12-04, final):** backend audit logging is **not** implemented in the initial versions. The `AuditLog` table is created (empty) so the database supports future auditing. Every statement below that says an operation "is audited" or "must be audited" (sections 4.7–4.18, 10.1, 10.7–10.9, 11, 12, 13, 17.4, 19.3 rules B1, B15, B25) describes **future** behaviour and is deferred. Section 16 item 4 already said the same.

## 1. Requirements covered

### 1.1 Existing requirements retained

- Faculty/professor and TAs generate draft paper orders from a topic using the existing Python backend, add/reorder/delete papers subject to integrity policy, and lock ordering.
- Users view course research papers module-wise and open public paper links. Discussions support questions, answers, comments and nested replies.
- Students submit/edit summaries/opinions under paper-specific availability and deadlines. Instructors view submissions and grade/provide feedback.
- All roles may create proposals with public paper-reference links; a proposal may be taken into one term paper, with its available/taken state and link displayed.
- All roles may create term papers. Owners manage collaborators and requests. The application displays public repository/file links; GitHub handles versions and repository-level collaboration rather than BTP tracking versions or downloading/uploading files itself.
- Instructors grade term papers; professor administers TA roles.

### 1.2 Professor-suggested features as clarified

- Use Proposal terminology, not Idea. All roles can provide feedback on proposals and term papers.
- Authorized TAs grade student feedback; faculty may override. One shared current review for each graded component (summary, proposal, term paper, feedback). Numeric grades/scores default to inclusive 0–10, revisable by policy.
- Feedback colors depend solely on author role; no student tiers, score-derived colors or reputation aggregate.
- Public upvotes from all roles, excluding self-votes; votes can be removed and re-added.
- Students can raise objections only after grading and within a deadline. One pending objection per student per graded component; historical resolved objections may repeat. Students may delete their own pending objection only. Faculty inbox shows the relevant item, grade/score, original grading feedback, objection and override; faculty resolves and overrides.
- Central append-only audit history for significant operations.

### 1.3 Non-functional and architecture constraints

The course website PDF specifies simple-operation latency at most 2 seconds and minimum availability approximately 7am–7pm on two lecture days per week. The supplied previous MD instead says 2–3 seconds and 7am–1am; these conflicting figures are noted, not silently adopted as a new requirement. Use the PDF as the baseline unless the professor confirms a revision. Maintainability, usability, reliability, responsive Safari/Chrome portability and modest scalability remain goals. Reduce server uploads and external API calls. Keep file content outside PostgreSQL. The presentation layer must not access the DB directly; service layer handles business rules and authorization; repositories/SQLAlchemy handle persistence and transactions.

## 2. Final design decisions and rationale

| Topic | Final decision | Rationale |
|---|---|---|
| Course | One course; no Course/CourseMembership | No course-specific isolation or membership needed |
| Role | One global role at a time | Simple authorization; faculty-authorized role changes audited |
| Paper placement | Merge placement into ResearchPaper, mandatory module FK | One module per paper eliminates redundant 1:1 table |
| Submission/discussion | Reference stable paper_id | Moving a paper preserves all related records |
| References | Public URLs in Proposal.reference_links TEXT | Proposal-only references need not be registered course papers |
| Term-paper content | Public repository/file link only | External version control; no duplicated version metadata |
| Collaborators | Owner excluded | Ownership already represented separately |
| Grades | One shared review per target; latest reviewer/time | Any authorized TA can update; no competing grades |
| Faculty override | Separate value/actor/time/optional reason | Preserves base value and authoritative precedence |
| Graded status | Derived from effective grade/score | No redundant Feedback status |
| Colors | Current role only | No tier or reputation calculations |
| Objections | Explicit target FKs, pending-only uniqueness | Context integrity and repeat resolved history |
| Audit | Central immutable event history | Traceability without separate history table for each entity |
| Grade visibility | `published_at` on each of the four review tables | Students see grades only after TA/faculty publish; no separate publication entity |
| Authors | Author and ResearchPaperAuthor deferred | Preserve earlier decision |

## 3. Final entity inventory

The count is **20 − 3 + 1 = 18**. Removed: `ModulePaper` (merged), `ProposalPaperReference` (text links), `TermPaperVersion` (external versioning). Added: `AuditLog`. The intermediate count of 19 in changes.txt relates only to the paper-placement merge, not the full revision.

1. `User`
2. `CourseModule`
3. `ResearchPaper`
4. `Discussion`
5. `DiscussionComment`
6. `PaperSubmission`
7. `SubmissionReview`
8. `Proposal`
9. `TermPaper`
10. `TermPaperCollaborator`
11. `CollaborationRequest`
12. `TermPaperReview`
13. `ProposalReview`
14. `Feedback`
15. `FeedbackReview`
16. `FeedbackUpvote`
17. `GradedItemIssue`
18. `AuditLog`

## 4. Entity attributes, keys, and constraints

PK = primary key; FK = foreign key; UQ = unique; NN = NOT NULL. Exact types/precision and PK generation are deferred except where a logical type is specified. All timestamps should be timezone-aware.

### 4.1 `User`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `user_id` | PK | No | User identifier |
| `full_name` | — | No | Full name |
| `email` | case-insensitive UQ | No | Account email |
| `password_hash` | — | Yes | Local password hash; nullable for external authentication |
| `github_username` | — | Yes | Optional GitHub username |
| `role` | CHECK in `professor`, `TA`, `student` | No | One global role |
| `created_at` | — | No | Account creation timestamp |

Professor and faculty refer to the same role. Each user has exactly one global role at any instant; only faculty may add/remove TAs by changing it. Role changes are audited. No account lifecycle field. Local passwords must be hashed; external authentication details are deferred.

### 4.2 `CourseModule`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `module_id` | PK | No | Module identifier |
| `module_name` | — | No | Name |
| `module_description` | — | Yes | Description |
| `module_order` | UQ | No | Global module order |
| `ordering_locked` | DEFAULT `false` | No | Whether module ordering is locked |
| `created_at` | — | No | Creation timestamp |

No `course_id`. Module ordering is global. `ordering_locked` governs paper ordering within the module; instructors must respect the lock.

### 4.3 `ResearchPaper`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `paper_id` | PK | No | Research-paper identifier |
| `title` | — | No | Title |
| `abstract` | — | Yes | Abstract |
| `publication_year` | — | Yes | Publication year |
| `doi` | partial UQ when present, normalized | Yes | DOI |
| `paper_url` | — | No | Existing/main external URL |
| `pdf_url` | — | Yes | Optional direct PDF URL |
| `created_at` | — | No | Creation timestamp |
| `added_by_user_id` | FK → `User.user_id` | No | User who added the paper |
| `module_id` | FK → `CourseModule.module_id` | No | Exactly one assigned module |
| `position` | UQ with `module_id`; CHECK > 0 | No | Position within module |
| `placed_by_user_id` | FK → `User.user_id` | No | User responsible for current module placement |
| `placed_at` | timezone-aware timestamp | No | Timestamp of current module placement |
| `submission_enabled` | DEFAULT `true` | No | Whether summary submissions are enabled |
| `submission_deadline` | timezone-aware timestamp | Yes | Paper-specific submission deadline |

Every paper must belong to exactly one module. UQ (`module_id`, `position`); no separate placement entity. `paper_id` remains stable when moved. `created_at` and `added_by_user_id` retain registration facts; `placed_at` and `placed_by_user_id` retain current placement facts (names chosen to avoid collision). A move updates the latter pair and module/position in one transaction, without changing existing discussion or submission FKs. Paper URLs must be public. DOI is optional, normalized and unique when present; it is not a substitute for the required public `paper_url` in this revision. Authors remain deferred. Proposal-only papers do not need a course-paper row.

### 4.4 `Discussion`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `discussion_id` | PK | No | Discussion identifier |
| `paper_id` | FK → `ResearchPaper.paper_id` | No | Course research paper |
| `author_user_id` | FK → `User.user_id` | No | Author |
| `title` | — | No | Discussion title |
| `body` | — | No | Discussion body |
| `created_at` | — | No | Creation time |
| `updated_at` | — | Yes | Last update |

`updated_at` records the last edit of title/body; NULL means not edited. Author edits are subject to authorization. No finalized/open/closed discussion status is stored.

### 4.5 `DiscussionComment`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `comment_id` | PK | No | Comment identifier |
| `discussion_id` | FK → `Discussion.discussion_id` | No | Discussion |
| `author_user_id` | FK → `User.user_id` | No | Author |
| `parent_comment_id` | composite self-FK with `discussion_id` | Yes | Parent; NULL means top-level |
| `body` | — | No | Comment text |
| `created_at` | — | No | Creation time |
| `updated_at` | — | Yes | Last update |

A reply is another `DiscussionComment` row, not a separate entity. NULL parent means top-level comment. UQ (`comment_id`, `discussion_id`) supports composite self-FK (`parent_comment_id`, `discussion_id`) → (`comment_id`, `discussion_id`). Reject self-parenting and cycles (including concurrent reparenting) through backend/DB logic; ordinary FK alone cannot prevent cycles. `updated_at` records last content edit.

### 4.6 `PaperSubmission`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `submission_id` | PK | No | Submission identifier |
| `paper_id` | FK → `ResearchPaper.paper_id` | No | Course research paper |
| `student_user_id` | FK → `User.user_id` | No | Submitting student |
| `content` | — | No | Summary/opinion content |
| `submitted_at` | — | No | Submission time |
| `updated_at` | — | Yes | Last edit |

UQ (`paper_id`, `student_user_id`): one summary/opinion per student per course paper. Edit the existing submission only while enabled and before the paper deadline. No submission-version entity. Paper moves retain the same submission.

### 4.7 `SubmissionReview`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `review_id` | PK | No | Review identifier |
| `submission_id` | UQ; FK → `PaperSubmission.submission_id` | No | Graded submission |
| `reviewer_user_id` | FK → `User.user_id` | No | Latest authorized base reviewer |
| `grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Latest base grade or score; NULL means not yet assigned |
| `feedback` | — | Yes | Review feedback |
| `reviewed_at` | timezone-aware timestamp | No | Latest base review write timestamp |
| `faculty_override_grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Faculty override; takes precedence when present |
| `faculty_override_by_user_id` | FK → `User.user_id` | Yes | Professor who overrode |
| `faculty_override_at` | — | Yes | Override timestamp |
| `faculty_override_reason` | — | Yes | Reason for override |
| `objection_deadline` | timezone-aware timestamp | Yes | Deadline for raising objections against this graded component; set (and extendable) by TA or faculty; required before objections can be accepted |
| `published_at` | timezone-aware timestamp | Yes | NULL = unpublished (visible to staff only); non-NULL = published, i.e. grade/score and feedback are visible to students from this time |

UQ (`submission_id`), not target + reviewer. One shared current review record per graded item, zero before creation. Any authorized TA updates the same row and replaces `reviewer_user_id` and `reviewed_at`; prior values go to AuditLog. Faculty may also grade as permitted by existing requirements; only faculty sets override fields. Effective grade = `COALESCE(faculty_override_grade, grade)`; zero is a valid value. Faculty override remains effective after later TA edits. Override value, actor and time must be all present or all absent; reason optional and NULL when no override. Override requires an existing base grade/score. Audit every assignment, revision and override. `objection_deadline` is the per-review storage mechanism for the confirmed deadline requirement; it is set by a TA or faculty (typically when publishing) and may be extended later by a TA or faculty (every set/extension is audited); no default duration. **Publishing:** a review is invisible to students (grade, score, feedback, override) while `published_at` IS NULL; TA or faculty publish by setting `published_at`. Publishing requires a non-NULL base grade/score. A draft/null base value is not a grade.

### 4.8 `Proposal`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `proposal_id` | PK | No | Proposal identifier |
| `title` | — | No | Proposal title |
| `description` | — | No | Detailed proposal |
| `created_by_user_id` | FK → `User.user_id` | No | Creator |
| `created_at` | — | No | Creation time |
| `updated_at` | — | Yes | Last update |
| `proposal_status` | CHECK in `available`, `taken` | No | Whether a term paper has taken up the proposal |
| `reference_links` | TEXT | Yes | Public reference URLs in a single text field (one URL per line by convention) |

Any role can create proposals. Public links are stored as text in `reference_links`; course-paper URLs may also be included. No reference FK, per-link record, or reverse relational lookup is promised. `available` means no term paper exists, `taken` means one exists; keep status consistent transactionally with the unique proposal-to-term-paper relationship.

### 4.9 `TermPaper`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `term_paper_id` | PK | No | Term-paper project |
| `proposal_id` | FK → `Proposal.proposal_id`, UQ | No | Proposal taken up |
| `title` | — | No | Term-paper title |
| `description` | — | Yes | Description |
| `owner_user_id` | FK → `User.user_id` | No | Main/owning user |
| `github_repo_url` | — | No | Public GitHub repository link containing the term paper; public external file links are also permitted under the link-only policy |
| `created_at` | — | No | Creation time |

UQ (`proposal_id`): a proposal may have zero or one term paper; every term paper has exactly one proposal. Any role may own/create one. `owner_user_id` is the owner, not a collaborator row. Store only a public external link; GitHub manages versions, commits, files and repository collaboration externally. Retain the existing field name `github_repo_url`; if the UI accepts non-GitHub public links, its name is legacy, not a claim that all links support Git. No term-paper status or local version tracking.

### 4.10 `TermPaperCollaborator`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `term_paper_collaborator_id` | PK | No | Membership row |
| `term_paper_id` | FK → `TermPaper.term_paper_id` | No | Project |
| `user_id` | FK → `User.user_id` | No | Collaborator |
| `joined_at` | — | No | Join time |
| `collaborator_status` | CHECK in `active`, `removed`, `withdrawn` | No | Non-owner membership state |

UQ (`term_paper_id`, `user_id`). The owner must never appear here (including inactive membership); enforce cross-table rule in backend/trigger and in any eventual ownership transfer. Active membership grants collaboration privileges; removed means removed by owner, withdrawn means collaborator left. Rejoining updates the existing membership; historical transition retention can use AuditLog if included in scope.

### 4.11 `CollaborationRequest`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `collaboration_request_id` | PK | No | Request identifier |
| `term_paper_id` | FK → `TermPaper.term_paper_id` | No | Project |
| `requester_user_id` | FK → `User.user_id` | No | Requesting user |
| `request_message` | — | Yes | Optional message |
| `request_status` | CHECK in `pending`, `accepted`, `rejected` | No | Request state |
| `requested_at` | — | No | Request time |
| `reviewed_by_user_id` | FK → `User.user_id` | Yes | User who resolved it |
| `reviewed_at` | — | Yes | Resolution time |

Partial UQ (`term_paper_id`, `requester_user_id`) WHERE `request_status = 'pending'`. Pending: reviewer/time both NULL; accepted/rejected: reviewer/time both non-NULL. Owner resolves requests; cannot request collaboration with own project or while already active. Acceptance creates/reactivates membership in the same transaction. Historical resolved requests remain.

### 4.12 `TermPaperReview`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `term_paper_review_id` | PK | No | Review identifier |
| `term_paper_id` | UQ; FK → `TermPaper.term_paper_id` | No | Project |
| `reviewer_user_id` | FK → `User.user_id` | No | Latest authorized base reviewer |
| `grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Latest base grade or score; NULL means not yet assigned |
| `feedback` | — | Yes | Reviewer feedback |
| `reviewed_at` | timezone-aware timestamp | No | Latest base review write timestamp |
| `faculty_override_grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Faculty override; takes precedence when present |
| `faculty_override_by_user_id` | FK → `User.user_id` | Yes | Professor who overrode |
| `faculty_override_at` | — | Yes | Override time |
| `faculty_override_reason` | — | Yes | Reason |
| `objection_deadline` | timezone-aware timestamp | Yes | Deadline for raising objections against this graded component; set (and extendable) by TA or faculty; required before objections can be accepted |
| `published_at` | timezone-aware timestamp | Yes | NULL = unpublished (visible to staff only); non-NULL = published, i.e. grade/score and feedback are visible to students from this time |

UQ (`term_paper_id`), not target + reviewer. One shared current review record per graded item, zero before creation. Any authorized TA updates the same row and replaces `reviewer_user_id` and `reviewed_at`; prior values go to AuditLog. Faculty may also grade as permitted by existing requirements; only faculty sets override fields. Effective grade = `COALESCE(faculty_override_grade, grade)`; zero is a valid value. Faculty override remains effective after later TA edits. Override value, actor and time must be all present or all absent; reason optional and NULL when no override. Override requires an existing base grade/score. Audit every assignment, revision and override. `objection_deadline` is the per-review storage mechanism for the confirmed deadline requirement; it is set by a TA or faculty (typically when publishing) and may be extended later by a TA or faculty (every set/extension is audited); no default duration. **Publishing:** a review is invisible to students (grade, score, feedback, override) while `published_at` IS NULL; TA or faculty publish by setting `published_at`. Publishing requires a non-NULL base grade/score. A draft/null base value is not a grade.

### 4.13 `ProposalReview`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `proposal_review_id` | PK | No | Proposal review identifier |
| `proposal_id` | UQ; FK → `Proposal.proposal_id` | No | Proposal being graded |
| `reviewer_user_id` | FK → `User.user_id` | No | Latest authorized base reviewer |
| `grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Latest base grade or score; NULL means not yet assigned |
| `feedback` | — | Yes | Review feedback |
| `reviewed_at` | timezone-aware timestamp | No | Latest base review write timestamp |
| `faculty_override_grade` | NUMERIC; CHECK 0–10 inclusive | Yes | Faculty override; takes precedence when present |
| `faculty_override_by_user_id` | FK → `User.user_id` | Yes | Professor who overrode |
| `faculty_override_at` | — | Yes | Override time |
| `faculty_override_reason` | — | Yes | Reason |
| `objection_deadline` | timezone-aware timestamp | Yes | Deadline for raising objections against this graded component; set (and extendable) by TA or faculty; required before objections can be accepted |
| `published_at` | timezone-aware timestamp | Yes | NULL = unpublished (visible to staff only); non-NULL = published, i.e. grade/score and feedback are visible to students from this time |

UQ (`proposal_id`), not target + reviewer. One shared current review record per graded item, zero before creation. Any authorized TA updates the same row and replaces `reviewer_user_id` and `reviewed_at`; prior values go to AuditLog. Faculty may also grade as permitted by existing requirements; only faculty sets override fields. Effective grade = `COALESCE(faculty_override_grade, grade)`; zero is a valid value. Faculty override remains effective after later TA edits. Override value, actor and time must be all present or all absent; reason optional and NULL when no override. Override requires an existing base grade/score. Audit every assignment, revision and override. `objection_deadline` is the per-review storage mechanism for the confirmed deadline requirement; it is set by a TA or faculty (typically when publishing) and may be extended later by a TA or faculty (every set/extension is audited); no default duration. **Publishing:** a review is invisible to students (grade, score, feedback, override) while `published_at` IS NULL; TA or faculty publish by setting `published_at`. Publishing requires a non-NULL base grade/score. A draft/null base value is not a grade.

### 4.14 `Feedback`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `feedback_id` | PK | No | Feedback identifier |
| `author_user_id` | FK → `User.user_id` | No | User who wrote feedback |
| `proposal_id` | FK → `Proposal.proposal_id` | Yes | Proposal receiving feedback |
| `term_paper_id` | FK → `TermPaper.term_paper_id` | Yes | Term paper receiving feedback |
| `content` | — | No | Feedback text |
| `created_at` | — | No | Creation time |
| `updated_at` | — | Yes | Last update |

Exactly one target FK is non-NULL (`proposal_id` XOR `term_paper_id`). All roles may write feedback; authors may edit/delete their own feedback. Derive graded/ungraded by joining the unique FeedbackReview and checking whether its effective score is non-NULL (zero is graded). No status field. Feedback content is distinct from formal grading feedback. Deletion/retention of dependent assessments, votes and issues requires the per-FK policy review; see section 16.

### 4.15 `FeedbackReview`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `feedback_review_id` | PK | No | Feedback assessment identifier |
| `feedback_id` | UQ; FK → `Feedback.feedback_id` | No | Feedback being scored |
| `reviewer_user_id` | FK → `User.user_id` | No | Latest authorized base reviewer |
| `score` | NUMERIC; CHECK 0–10 inclusive | Yes | Latest base grade or score; NULL means not yet assigned |
| `review_note` | — | Yes | Optional scoring explanation |
| `reviewed_at` | timezone-aware timestamp | No | Latest base review write timestamp |
| `faculty_override_score` | NUMERIC; CHECK 0–10 inclusive | Yes | Faculty override; takes precedence when present |
| `faculty_override_by_user_id` | FK → `User.user_id` | Yes | Professor who overrode |
| `faculty_override_at` | — | Yes | Override time |
| `faculty_override_reason` | — | Yes | Reason |
| `objection_deadline` | timezone-aware timestamp | Yes | Deadline for raising objections against this graded component; set (and extendable) by TA or faculty; required before objections can be accepted |
| `published_at` | timezone-aware timestamp | Yes | NULL = unpublished (visible to staff only); non-NULL = published, i.e. grade/score and feedback are visible to students from this time |

UQ (`feedback_id`), not target + reviewer. One shared current review record per graded item, zero before creation. Any authorized TA updates the same row and replaces `reviewer_user_id` and `reviewed_at`; prior values go to AuditLog. Faculty may also grade as permitted by existing requirements; only faculty sets override fields. Effective score = `COALESCE(faculty_override_score, score)`; zero is a valid value. Faculty override remains effective after later TA edits. Override value, actor and time must be all present or all absent; reason optional and NULL when no override. Override requires an existing base grade/score. Audit every assignment, revision and override. `objection_deadline` is the per-review storage mechanism for the confirmed deadline requirement; it is set by a TA or faculty (typically when publishing) and may be extended later by a TA or faculty (every set/extension is audited); no default duration. **Publishing:** a review is invisible to students (grade, score, feedback, override) while `published_at` IS NULL; TA or faculty publish by setting `published_at`. Publishing requires a non-NULL base grade/score. A draft/null base value is not a grade.

### 4.16 `FeedbackUpvote`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `feedback_upvote_id` | PK | No | Upvote row identifier |
| `feedback_id` | FK → `Feedback.feedback_id` | No | Feedback receiving upvote |
| `user_id` | FK → `User.user_id` | No | User voting |
| `created_at` | — | No | Vote time |

UQ (`feedback_id`, `user_id`). All roles can vote except on their own feedback; cross-table ownership check required. Votes are public. Toggle off by deleting the row; toggle on by inserting it; no downvote type. Changing which feedback is upvoted means removing/adding votes, not changing another user’s vote. Counts derived from rows.

### 4.17 `GradedItemIssue`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `issue_id` | PK | No | Issue/objection identifier |
| `raised_by_user_id` | FK → `User.user_id` | No | Student raising the issue |
| `paper_submission_id` | FK → `PaperSubmission.submission_id` | Yes | Summary/opinion being challenged |
| `proposal_id` | FK → `Proposal.proposal_id` | Yes | Proposal being challenged |
| `term_paper_id` | FK → `TermPaper.term_paper_id` | Yes | Term paper being challenged |
| `feedback_id` | FK → `Feedback.feedback_id` | Yes | User feedback being challenged |
| `issue_type` | CHECK in the four target categories | No | `submission`, `proposal`, `term_paper`, or `feedback` |
| `issue_description` | — | No | Student's explanation/objection |
| `issue_status` | CHECK in `pending`, `resolved` | No | Current issue state |
| `raised_at` | — | No | Creation time |
| `resolved_by_user_id` | FK → `User.user_id` | Yes | Faculty member resolving |
| `resolved_at` | — | Yes | Resolution time |
| `resolution_note` | — | Yes | Faculty response/outcome |

Exactly one target FK must be present and agree with `issue_type`. Four partial unique indexes enforce at most one pending issue per student per target; resolved history may repeat. `pending` requires null resolver/time/note; `resolved` requires resolver and timestamp, note optional. Only a student may create an objection after the target's review is published (`published_at` non-NULL, so a numeric effective grade exists) and within its review objection deadline. Student may delete only their own pending issue; no withdrawn state. Faculty alone resolve. Audit issue creation, resolution and pending deletion, retaining target and grade context. Ownership eligibility for shared work is an implementation policy to confirm.

### 4.18 `AuditLog`

| Attribute | Key / constraint | Nullable? | Meaning |
|---|---|---:|---|
| `audit_log_id` | PK | No | Unique audit event identifier |
| `actor_user_id` | FK → `User.user_id` | No | Authenticated actor responsible for operation |
| `actor_role` | CHECK in `professor`, `TA`, `student` | No | Actor role at the time of operation, not current role |
| `action_type` | controlled application action vocabulary | No | Operation performed |
| `entity_type` | controlled application entity vocabulary | No | Type of affected entity |
| `entity_id` | identifier compatible with target PKs | No | Affected record identifier |
| `previous_values` | JSONB | Yes | Before-state snapshot of relevant changed values |
| `new_values` | JSONB | Yes | After-state snapshot of relevant changed values |
| `reason` | — | Yes | Optional reason or explanation |
| `created_at` | timezone-aware timestamp | No | Event timestamp |

Append-only historical events; current operational tables remain the source of current state. The actor FK is a real relationship. (`entity_type`, `entity_id`) is deliberately a historical logical reference, not a polymorphic FK, so deleted targets can remain identifiable. Capture the actor role at execution time, not via a later join. Creation: before NULL; deletion: after NULL; updates: before and after populated. Require at least one snapshot. Never log passwords, secrets or tokens. Restrict read access and deny UPDATE/DELETE/TRUNCATE to normal application credentials; use protected insertion path and a separate privileged migration/retention role. Audit record insertion and mutation are atomic in one PostgreSQL transaction. Retention and visibility remain for professor approval.

## 5. Relationships and cardinalities

Each row below gives a parent and child FK; parent-to-child maximum is N unless noted. Optional parent means the child may have no parent through that particular FK.

| Parent | Child | Child FK | Parents per child | Children per parent |
|---|---|---|---|---|
| `User` | `ResearchPaper` | `added_by_user_id` | 1 | 0..N |
| `CourseModule` | `ResearchPaper` | `module_id` | 1 | 0..N |
| `User` | `ResearchPaper` | `placed_by_user_id` | 1 | 0..N |
| `ResearchPaper` | `Discussion` | `paper_id` | 1 | 0..N |
| `User` | `Discussion` | `author_user_id` | 1 | 0..N |
| `Discussion` | `DiscussionComment` | `discussion_id` | 1 | 0..N |
| `User` | `DiscussionComment` | `author_user_id` | 1 | 0..N |
| `ResearchPaper` | `PaperSubmission` | `paper_id` | 1 | 0..N |
| `User` | `PaperSubmission` | `student_user_id` | 1 | 0..N |
| `PaperSubmission` | `SubmissionReview` | `submission_id` | 1 | 0..1 |
| `User` | `SubmissionReview` | `reviewer_user_id` | 1 | 0..N |
| `User` | `SubmissionReview` | `faculty_override_by_user_id` | 0..1 | 0..N |
| `User` | `Proposal` | `created_by_user_id` | 1 | 0..N |
| `Proposal` | `TermPaper` | `proposal_id` | 1 | 0..1 |
| `User` | `TermPaper` | `owner_user_id` | 1 | 0..N |
| `TermPaper` | `TermPaperCollaborator` | `term_paper_id` | 1 | 0..N |
| `User` | `TermPaperCollaborator` | `user_id` | 1 | 0..N |
| `TermPaper` | `CollaborationRequest` | `term_paper_id` | 1 | 0..N |
| `User` | `CollaborationRequest` | `requester_user_id` | 1 | 0..N |
| `User` | `CollaborationRequest` | `reviewed_by_user_id` | 0..1 | 0..N |
| `TermPaper` | `TermPaperReview` | `term_paper_id` | 1 | 0..1 |
| `User` | `TermPaperReview` | `reviewer_user_id` | 1 | 0..N |
| `User` | `TermPaperReview` | `faculty_override_by_user_id` | 0..1 | 0..N |
| `Proposal` | `ProposalReview` | `proposal_id` | 1 | 0..1 |
| `User` | `ProposalReview` | `reviewer_user_id` | 1 | 0..N |
| `User` | `ProposalReview` | `faculty_override_by_user_id` | 0..1 | 0..N |
| `User` | `Feedback` | `author_user_id` | 1 | 0..N |
| `Proposal` | `Feedback` | `proposal_id` | 0..1 | 0..N |
| `TermPaper` | `Feedback` | `term_paper_id` | 0..1 | 0..N |
| `Feedback` | `FeedbackReview` | `feedback_id` | 1 | 0..1 |
| `User` | `FeedbackReview` | `reviewer_user_id` | 1 | 0..N |
| `User` | `FeedbackReview` | `faculty_override_by_user_id` | 0..1 | 0..N |
| `Feedback` | `FeedbackUpvote` | `feedback_id` | 1 | 0..N |
| `User` | `FeedbackUpvote` | `user_id` | 1 | 0..N |
| `User` | `GradedItemIssue` | `raised_by_user_id` | 1 | 0..N |
| `PaperSubmission` | `GradedItemIssue` | `paper_submission_id` | 0..1 | 0..N |
| `Proposal` | `GradedItemIssue` | `proposal_id` | 0..1 | 0..N |
| `TermPaper` | `GradedItemIssue` | `term_paper_id` | 0..1 | 0..N |
| `Feedback` | `GradedItemIssue` | `feedback_id` | 0..1 | 0..N |
| `User` | `GradedItemIssue` | `resolved_by_user_id` | 0..1 | 0..N |
| `User` | `AuditLog` | `actor_user_id` | 1 | 0..N |
| `DiscussionComment` | `DiscussionComment` | `parent_comment_id + discussion_id` | 0..1 | 0..N |

Each Feedback has exactly one of its two targets; each GradedItemIssue has exactly one of its four targets. The owner/collaborator exclusion and pending-only uniqueness are additional constraints not expressible in the ER cardinalities. AuditLog target references are logical historical identifiers, not FKs.

### 5.1 Mermaid ER diagram

```mermaid
erDiagram
    USER ||--o{ RESEARCH_PAPER : "added_by_user_id"
    COURSE_MODULE ||--o{ RESEARCH_PAPER : "module_id"
    USER ||--o{ RESEARCH_PAPER : "placed_by_user_id"
    RESEARCH_PAPER ||--o{ DISCUSSION : "paper_id"
    USER ||--o{ DISCUSSION : "author_user_id"
    DISCUSSION ||--o{ DISCUSSION_COMMENT : "discussion_id"
    USER ||--o{ DISCUSSION_COMMENT : "author_user_id"
    RESEARCH_PAPER ||--o{ PAPER_SUBMISSION : "paper_id"
    USER ||--o{ PAPER_SUBMISSION : "student_user_id"
    PAPER_SUBMISSION ||--o| SUBMISSION_REVIEW : "submission_id"
    USER ||--o{ SUBMISSION_REVIEW : "reviewer_user_id"
    USER o|--o{ SUBMISSION_REVIEW : "faculty_override_by_user_id"
    USER ||--o{ PROPOSAL : "created_by_user_id"
    PROPOSAL ||--o| TERM_PAPER : "proposal_id"
    USER ||--o{ TERM_PAPER : "owner_user_id"
    TERM_PAPER ||--o{ TERM_PAPER_COLLABORATOR : "term_paper_id"
    USER ||--o{ TERM_PAPER_COLLABORATOR : "user_id"
    TERM_PAPER ||--o{ COLLABORATION_REQUEST : "term_paper_id"
    USER ||--o{ COLLABORATION_REQUEST : "requester_user_id"
    USER o|--o{ COLLABORATION_REQUEST : "reviewed_by_user_id"
    TERM_PAPER ||--o| TERM_PAPER_REVIEW : "term_paper_id"
    USER ||--o{ TERM_PAPER_REVIEW : "reviewer_user_id"
    USER o|--o{ TERM_PAPER_REVIEW : "faculty_override_by_user_id"
    PROPOSAL ||--o| PROPOSAL_REVIEW : "proposal_id"
    USER ||--o{ PROPOSAL_REVIEW : "reviewer_user_id"
    USER o|--o{ PROPOSAL_REVIEW : "faculty_override_by_user_id"
    USER ||--o{ FEEDBACK : "author_user_id"
    PROPOSAL o|--o{ FEEDBACK : "proposal_id"
    TERM_PAPER o|--o{ FEEDBACK : "term_paper_id"
    FEEDBACK ||--o| FEEDBACK_REVIEW : "feedback_id"
    USER ||--o{ FEEDBACK_REVIEW : "reviewer_user_id"
    USER o|--o{ FEEDBACK_REVIEW : "faculty_override_by_user_id"
    FEEDBACK ||--o{ FEEDBACK_UPVOTE : "feedback_id"
    USER ||--o{ FEEDBACK_UPVOTE : "user_id"
    USER ||--o{ GRADED_ITEM_ISSUE : "raised_by_user_id"
    PAPER_SUBMISSION o|--o{ GRADED_ITEM_ISSUE : "paper_submission_id"
    PROPOSAL o|--o{ GRADED_ITEM_ISSUE : "proposal_id"
    TERM_PAPER o|--o{ GRADED_ITEM_ISSUE : "term_paper_id"
    FEEDBACK o|--o{ GRADED_ITEM_ISSUE : "feedback_id"
    USER o|--o{ GRADED_ITEM_ISSUE : "resolved_by_user_id"
    USER ||--o{ AUDIT_LOG : "actor_user_id"
    DISCUSSION_COMMENT o|--o{ DISCUSSION_COMMENT : "parent_comment_id + discussion_id"
```

## 6. Candidate keys and functional dependencies

Each PK and each unconditional alternate candidate key determines every attribute of its relation. The following table explicitly lists the determinants and dependent non-key attributes; alternate keys also determine the PK and all remaining attributes.

| Entity | PK | Alternate candidate key(s) | PK determines (all non-PK attributes) |
|---|---|---|---|
| `User` | `user_id` | normalized email | `full_name`, `email`, `password_hash`, `github_username`, `role`, `created_at` |
| `CourseModule` | `module_id` | module_order | `module_name`, `module_description`, `module_order`, `ordering_locked`, `created_at` |
| `ResearchPaper` | `paper_id` | (module_id, position) | `title`, `abstract`, `publication_year`, `doi`, `paper_url`, `pdf_url`, `created_at`, `added_by_user_id`, `module_id`, `position`, `placed_by_user_id`, `placed_at`, `submission_enabled`, `submission_deadline` |
| `Discussion` | `discussion_id` | None | `paper_id`, `author_user_id`, `title`, `body`, `created_at`, `updated_at` |
| `DiscussionComment` | `comment_id` | None | `discussion_id`, `author_user_id`, `parent_comment_id`, `body`, `created_at`, `updated_at` |
| `PaperSubmission` | `submission_id` | (paper_id, student_user_id) | `paper_id`, `student_user_id`, `content`, `submitted_at`, `updated_at` |
| `SubmissionReview` | `review_id` | submission_id | `submission_id`, `reviewer_user_id`, `grade`, `feedback`, `reviewed_at`, `faculty_override_grade`, `faculty_override_by_user_id`, `faculty_override_at`, `faculty_override_reason`, `objection_deadline`, `published_at` |
| `Proposal` | `proposal_id` | None | `title`, `description`, `created_by_user_id`, `created_at`, `updated_at`, `proposal_status`, `reference_links` |
| `TermPaper` | `term_paper_id` | proposal_id | `proposal_id`, `title`, `description`, `owner_user_id`, `github_repo_url`, `created_at` |
| `TermPaperCollaborator` | `term_paper_collaborator_id` | (term_paper_id, user_id) | `term_paper_id`, `user_id`, `joined_at`, `collaborator_status` |
| `CollaborationRequest` | `collaboration_request_id` | None | `term_paper_id`, `requester_user_id`, `request_message`, `request_status`, `requested_at`, `reviewed_by_user_id`, `reviewed_at` |
| `TermPaperReview` | `term_paper_review_id` | term_paper_id | `term_paper_id`, `reviewer_user_id`, `grade`, `feedback`, `reviewed_at`, `faculty_override_grade`, `faculty_override_by_user_id`, `faculty_override_at`, `faculty_override_reason`, `objection_deadline`, `published_at` |
| `ProposalReview` | `proposal_review_id` | proposal_id | `proposal_id`, `reviewer_user_id`, `grade`, `feedback`, `reviewed_at`, `faculty_override_grade`, `faculty_override_by_user_id`, `faculty_override_at`, `faculty_override_reason`, `objection_deadline`, `published_at` |
| `Feedback` | `feedback_id` | None | `author_user_id`, `proposal_id`, `term_paper_id`, `content`, `created_at`, `updated_at` |
| `FeedbackReview` | `feedback_review_id` | feedback_id | `feedback_id`, `reviewer_user_id`, `score`, `review_note`, `reviewed_at`, `faculty_override_score`, `faculty_override_by_user_id`, `faculty_override_at`, `faculty_override_reason`, `objection_deadline`, `published_at` |
| `FeedbackUpvote` | `feedback_upvote_id` | (feedback_id, user_id) | `feedback_id`, `user_id`, `created_at` |
| `GradedItemIssue` | `issue_id` | None | `raised_by_user_id`, `paper_submission_id`, `proposal_id`, `term_paper_id`, `feedback_id`, `issue_type`, `issue_description`, `issue_status`, `raised_at`, `resolved_by_user_id`, `resolved_at`, `resolution_note` |
| `AuditLog` | `audit_log_id` | None | `actor_user_id`, `actor_role`, `action_type`, `entity_type`, `entity_id`, `previous_values`, `new_values`, `reason`, `created_at` |

### 6.1 Qualifications

- `ResearchPaper`: normalized non-null DOI determines the paper record only in the subset with DOI; nullable DOI is not a candidate key for the entire relation. No assumption that titles or URLs uniquely identify all papers; duplicate detection for DOI-less papers needs application validation/policy.
- `DiscussionComment`: (`comment_id`, `discussion_id`) is a redundant superkey for the same-discussion composite FK, not a minimal candidate key. A non-null `parent_comment_id` determines `discussion_id` because the parent belongs to the same discussion. This is a conditional non-key dependency, intentionally retained to support declarative integrity and direct discussion queries.
- Each review target FK alone determines reviewer, value, feedback/note, override metadata and objection deadline; reviewer alone does not determine any grade. A grade and an override are distinct facts. Effective value is derived and not stored again.
- Pending request uniqueness and pending issue uniqueness hold only in subsets, so are not full-relation candidate keys.
- `Feedback` and `GradedItemIssue` target FKs are individually nullable. XOR is a constraint, not uniqueness. Issue type is derivable from the populated FK pattern; retained for routing and checked for consistency.
- `AuditLog.actor_role` is a historical fact about an event, not determined by the actor's current role. A target may have many audit events. Snapshots are event payloads, not additional operational relations.

## 7. Normalization analysis

### 7.1 First Normal Form (1NF)

All operational records use one row per user, module, course paper, discussion, comment, submission, review, proposal, project, membership, request, feedback, vote or objection. No repeated grade/reviewer columns or voter arrays. Parent pointers represent replies. Two intentional structured-content exceptions must be made explicit: `Proposal.reference_links` is one TEXT document containing user-supplied links, not a normalized collection of individually queryable references; treating links as separate relational facts would require a child table, which was explicitly removed. `AuditLog` JSONB snapshots are atomic event payloads from the application's perspective, but contain structured values; their internals are not claimed to be normalized relations. Under the scalar/document domain interpretation these fields are valid PostgreSQL values. Under strict atomicity at individual-link/snapshot-field level, do not claim classical 1NF for those contents.

### 7.2 Second Normal Form (2NF)

For relations with only single-attribute candidate keys, partial dependency on a proper non-empty subset cannot occur. For the composite keys:

| Entity | Composite candidate key | Analysis |
|---|---|---|
| ResearchPaper | (module_id, position) | Both locate the specific paper; title, links, registration and placement data depend on the identified paper, not module or position alone. Module-wide facts stay in CourseModule. |
| PaperSubmission | (paper_id, student_user_id) | Content and timestamps describe that student's submission to that paper; neither alone determines them. |
| TermPaperCollaborator | (term_paper_id, user_id) | Join time and membership status describe the pair. |
| FeedbackUpvote | (feedback_id, user_id) | Vote timestamp describes that pair. |

Single-target review uniqueness eliminates the former reviewer-target composite key. The retained composite comment superkey is not a candidate key. Under the stated FDs no partial key dependencies are intended.

### 7.3 Third Normal Form (3NF)

For every nontrivial FD X → A, X must be a superkey or A a prime attribute. Under the key dependencies above, the merged ResearchPaper is normalized because paper_id identifies both metadata and the single current placement; (module_id, position) also identifies that paper. No module name/order/lock is copied into it. User names/roles are not copied into operational child rows. Paper metadata is not copied into discussions/submissions. Separate review entities hold grading facts; feedback authorship is separate from evaluation. Membership, requests, and votes represent different facts. Effective grades, graded/ungraded, counts and colors are derived. Term paper stores its external link but no copied version list.

Important qualifications: the same-discussion parent constraint induces a conditional dependency parent_comment_id → discussion_id for replies. The stored `issue_type` is redundant with the XOR target pattern. `Proposal.proposal_status` is redundant with existence of a linked term paper, so its consistency requires transaction-level enforcement (not necessarily an intra-relation 3NF violation). The approved text reference field and JSONB history are deliberate departures from fully decomposed relational data. Therefore the design is **3NF-oriented under the listed ordinary key FDs**, not an unconditional formal proof that every table and embedded value is strictly 3NF. Retain these approved modeling choices rather than silently redesigning them. Validate any further domain FDs before DDL.

## 8. Constraints and integrity rules

### 8.1 Keys and uniqueness

All PK/FK/nullability rules appear in section 4, and every FK relationship is enumerated in section 5. Required FKs must be non-null. All alternate candidate keys in section 6 are unconditional unique constraints (email uses case-insensitive normalization). Additional uniqueness mechanisms:

| Entity | Rule |
|---|---|
| ResearchPaper | Partial UQ normalized DOI where DOI is non-null |
| DiscussionComment | UQ (comment_id, discussion_id) for composite parent FK |
| CollaborationRequest | Partial UQ (term_paper_id, requester_user_id) WHERE request_status = 'pending' |
| GradedItemIssue | Partial UQ (raised_by_user_id, paper_submission_id) WHERE issue_status = 'pending' AND paper_submission_id IS NOT NULL |
| GradedItemIssue | Partial UQ (raised_by_user_id, proposal_id) WHERE issue_status = 'pending' AND proposal_id IS NOT NULL |
| GradedItemIssue | Partial UQ (raised_by_user_id, term_paper_id) WHERE issue_status = 'pending' AND term_paper_id IS NOT NULL |
| GradedItemIssue | Partial UQ (raised_by_user_id, feedback_id) WHERE issue_status = 'pending' AND feedback_id IS NOT NULL |

Four indexes are used instead of a unique constraint over four nullable columns, which would not prevent duplicates under ordinary PostgreSQL NULL semantics. Pending deletion releases the slot just as resolution does; resolved rows remain. Different students may have their own pending issues for the same item subject to eligibility.

### 8.2 CHECK constraints and defaults

| Entity | Rule |
|---|---|
| User | role in professor, TA, student |
| CourseModule | ordering_locked NN default false |
| ResearchPaper | position > 0; submission_enabled NN default true; module_id NN |
| DiscussionComment | parent_comment_id absent or different from comment_id; composite FK ensures same discussion |
| Proposal | proposal_status in available, taken |
| TermPaperCollaborator | collaborator_status in active, removed, withdrawn |
| CollaborationRequest | request_status in pending, accepted, rejected; pending has no reviewer/time; resolved has both |
| All four reviews | base and override numeric values NULL or within inclusive 0–10; override value/actor/time jointly present or absent; reason optional only with override; override requires base value; `published_at` non-NULL requires non-NULL base value |
| Feedback | exactly one of proposal_id and term_paper_id populated |
| GradedItemIssue | issue_type in submission, proposal, term_paper, feedback; exactly one target FK populated and matching issue_type |
| GradedItemIssue | issue_status in pending, resolved; pending has no resolution fields; resolved requires actor/time |
| AuditLog | actor_role in professor, TA, student; at least one of before/after snapshots populated; action/entity vocabularies controlled |

Use explicit null handling in CHECKs (SQL UNKNOWN does not fail a CHECK). Grade 0 is not missing. Grade precision and future range changes are migration/policy decisions; update validation and database constraints together, preserving historical values in AuditLog.

### 8.3 Cross-table integrity and authorization

Enforce current authenticated identity/role, self-vote exclusion, owner/collaborator exclusion, proposal status synchronization, eligibility and deadline checks, role-restricted grading and faculty resolution in the application service layer or appropriate database mechanisms. Ordinary CHECK constraints cannot query other tables or authenticate the actor. For race-sensitive workflows use transaction locks or equivalent concurrency control plus unique indexes. FK update/delete actions will be finalized individually; do not assume universal cascade.

## 9. Index plan

PKs and UQ constraints already create indexes. Avoid duplicate indexes on identical leading columns. PostgreSQL does not automatically index referencing FK columns. The following is the logical access plan, with additional FK indexes subject to actual queries.

| Entity | Index / access path | Purpose |
|---|---|---|
| User | normalized unique email; optional role | Login; TA list |
| CourseModule | unique module_order | Ordered modules |
| ResearchPaper | unique (module_id, position); partial normalized DOI; optional added_by_user_id, placed_by_user_id | Module paper order; duplicate DOI; actor queries |
| Discussion | paper_id; optional author_user_id | Paper discussions |
| DiscussionComment | (discussion_id, created_at); unique (comment_id, discussion_id); (parent_comment_id, discussion_id); optional author_user_id | Thread and reply lookup |
| PaperSubmission | unique (paper_id, student_user_id); student_user_id | Paper submission queue and student history |
| SubmissionReview | unique submission_id; reviewer_user_id; optional faculty_override_by_user_id | Shared grade lookup; reviewer queue |
| Proposal | created_by_user_id; optional proposal_status | Creator and available/taken filter |
| TermPaper | unique proposal_id; owner_user_id | Proposal link and owner projects |
| TermPaperCollaborator | unique (term_paper_id, user_id); user_id | Project members and user projects |
| CollaborationRequest | partial unique pending pair; (term_paper_id, request_status); requester_user_id; optional reviewed_by_user_id | Request queue and history |
| TermPaperReview | unique term_paper_id; reviewer_user_id; optional faculty_override_by_user_id | Shared term-paper grade |
| ProposalReview | unique proposal_id; reviewer_user_id; optional faculty_override_by_user_id | Shared proposal grade |
| Feedback | (proposal_id, created_at); (term_paper_id, created_at); author_user_id | Feedback list and author history |
| FeedbackReview | unique feedback_id; reviewer_user_id; optional faculty_override_by_user_id | Shared score and scoring queue |
| FeedbackUpvote | unique (feedback_id, user_id); user_id | Vote count, membership and public voters |
| GradedItemIssue | four pending partial unique indexes; (issue_status, raised_at); raised_by_user_id; each non-null target FK; optional resolved_by_user_id | Inbox, duplicate prevention, target/history joins |
| AuditLog | (entity_type, entity_id, created_at, audit_log_id); (actor_user_id, created_at); optional (action_type, created_at) | Target timeline, actor history and event filtering |

Use EXPLAIN (ANALYZE, BUFFERS) with representative data. No student reputation index/cache or version indexes are needed.

## 10. Business rules and workflow integrity

### 10.1 Users and roles

One global role at a time; professor alone administers TA role changes. Role snapshot is written into AuditLog before/with each operation; historical role cannot be inferred from current User.role. Define secure initial professor bootstrap later.

### 10.2 Modules and paper ordering

Each paper has exactly one module; modules have zero or more papers. No standalone proposal-only ResearchPaper. Instructors generate draft ordering via the existing ordering backend and persist accepted ordered paper records. Respect ordering locks on both source/destination when moving. Reorder atomically (e.g. deferred uniqueness or collision-safe renumbering); stable paper_id keeps all discussions and submissions. Submission availability/deadline travels with the paper unless deliberately edited. Registration and placement actor/time retained separately; audit moves if included in significant-operation scope. The unique DOI rule prevents duplicate registered DOI; same real-world paper with missing DOI requires duplicate checking (URL normalization/identity policy not yet agreed).

### 10.3 Discussions and submissions

Discussion and comment content may be edited by authorized authors; timestamps reflect last edit. Replies are comments with parent IDs; reject cross-discussion parents and cycles. Student submissions are unique per paper/student and editable in place only while enabled and before the configured timezone-aware deadline. NULL submission deadline means no configured deadline, not permission when disabled. Validate on every write with server time and appropriate locking. Instructors view paper submissions and current reviews.

### 10.4 Proposals and term papers

All roles may create either. Public references are stored as text and rendered as safe clickable links, not FK associations. A proposal starts available and becomes taken when a term paper is created; create and update status atomically. Unique proposal_id prevents two projects claiming one proposal. A term paper stores its public external link; use GitHub directly for versions and downloads where applicable. No BTP version rows, commit tracking, upload workflow or version API synchronization. External links may point to GitHub or publicly accessible file hosting; such non-GitHub links do not imply version-control capability.

### 10.5 Collaboration

Owner privileges derive from TermPaper.owner_user_id; only non-owners appear in collaborator rows. All roles can request collaboration subject to ownership/membership constraints. Requester may supply GitHub username through User.github_username. Owner can directly add non-owner collaborators or resolve pending requests; acceptance and membership changes are atomic. Owner removal sets removed; collaborator departure sets withdrawn. Only active membership grants collaborator privileges. GitHub access is managed externally by the owner; a local membership row is not proof of external repository permissions. Preserve resolved request history; prevent duplicate pending requests and active-member requests.

### 10.6 Feedback, votes and colors

All roles may provide feedback targeting exactly one proposal or term paper. Author may edit/delete their own feedback. Score student-authored feedback via the shared FeedbackReview. Derive graded state from effective score; no feedback_status. Colors map current role to CSS/UI class; exact palette is a UI choice. No student score tiers. Public votes list and counts derive from FeedbackUpvote, not cached counters. Self-vote rejected; vote toggle inserts/deletes own row; uniqueness protects concurrent duplicates. Feedback edit after grading does not automatically erase grade in this logical design; whether regrading is needed and dependent deletion handling must be finalized.

### 10.7 Shared grades and faculty overrides

One review record per submission/proposal/term paper/feedback. Use target FK uniqueness and a transactionally safe update/upsert; any authorized TA may revise the current base value and notes, with latest actor/time. Faculty retains existing grading permissions and exclusive override rights. A later TA edit must not clear or supersede an override. Store override actor/time and optional reason. Effective grade or score is COALESCE(override, base). Audit both values before/after and the authenticated actor; no separate competing review or duplicate current grade. Default numeric scale is 0–10 inclusive; policy may later be revised. **Publication:** grades are visible to students only after publishing (`published_at` non-NULL on the review row); TAs and faculty always see the draft state. A student-facing query must filter on `published_at IS NOT NULL` and never expose draft values, including via objection or feedback pages. An override made after publication is visible immediately (it shares the row's publication state); an override on an unpublished review stays hidden until publication. Whether publishing can be reversed (unpublish) once objections exist is open (see section 16).

### 10.8 Objections

Only a student can create an issue; validate eligible relationship to the item (own summary, own feedback, proposal/project participation under final policy), that a grade exists and the deadline has not passed. Implementation stores objection_deadline per unique review; a TA or faculty opens the objection window by choosing the deadline (typically at publication) and may later extend it. NULL means objections are not open (not an unlimited window), and objections are never accepted on an unpublished review. Regrading or override does not silently reset the deadline; only an explicit TA/faculty extension changes it (audited). Use server time, lock relevant review and enforce partial uniqueness atomically. Student may delete only own pending objection; no withdrawn state and no reopening resolved row. After resolution or permitted deletion a new issue may be created if the deadline still allows. Faculty alone views the faculty inbox and resolves issues; resolution and associated override must share a transaction if part of one operation. Audit the challenged grade/score and review ID with issue creation, so the original context remains available even if later revised. Audit deletion before removing pending issue. Do not duplicate current grade in operational issue row.

### 10.9 Audit workflow

Audit at minimum grade/score assignment and modification, faculty override, issue creation/resolution/pending deletion, and role changes. Suggested action names (implementation vocabulary): grade_assigned, grade_updated, score_assigned, score_updated, faculty_override_set, faculty_override_updated, grade_published, objection_deadline_set, objection_deadline_extended, issue_created, issue_resolved, issue_deleted, role_changed. Capture all relevant old/new values, including target identifiers, base/override values, reviewer/resolver IDs and timestamps and deadline where relevant; preserve issue context at creation. Actor role is the role at action time, not the target user's role. Optional reason is retained when supplied. If audit insert fails, roll back business write; if business write fails, no committed event. Lock/read prior row consistently before modification to prevent misleading before snapshots. Normal application users cannot update or delete events; restrict querying and avoid credential data. AuditLog is not a term-paper version-control system. Retention and visibility policy deferred to professor; target deletion must not cascade into history. Actor FK deletion handling remains to be decided with retention policy.

## 11. Authorization matrix

| Action | Student | TA | Professor/faculty |
|---|---|---|---|
| View ordered papers and public links | Yes | Yes | Yes |
| Generate/add/reorder/delete/lock papers | No | Yes, subject to lock and integrity | Yes, subject to lock and integrity |
| Create discussion/comment; edit own | Yes | Yes | Yes |
| Submit/edit own summary | Yes, subject to deadline | No | No |
| Create proposals/term papers | Yes | Yes | Yes |
| Give/edit/delete own feedback | Yes | Yes | Yes |
| Upvote/remove own vote (not self-feedback) | Yes | Yes | Yes |
| Assign/update base grade on summary/proposal/term paper | No | Authorized | Authorized |
| Score student feedback | No | Authorized | Authorized per existing instructor grading policy |
| Publish grades; set/extend objection deadline | No | Yes | Yes |
| View own grade/score and grading feedback | Only after published | Yes | Yes |
| Override base grade/score | No | No | Yes |
| Raise objection | Eligible, after grade and before deadline | No | No |
| Delete own pending objection | Yes | No | No |
| Faculty issue inbox/resolve | No | No | Yes |
| Manage collaborator requests/membership | If owner | If owner | If owner |
| Request collaboration/withdraw own membership | Eligible non-owner | Eligible non-owner | Eligible non-owner |
| Add/remove TAs | No | No | Yes |
| Read audit history | No | No | Restricted (Only read) |
| Modify/delete AuditLog through application | No | No | No |

Server-side authorization applies regardless of HTMX controls. Object-level eligibility, grading own work/conflicts of interest, and moderation permissions must be confirmed; role checks alone are insufficient.

## 12. Issue-to-context mapping

| issue_type | Target FK | Context | Unique review source |
|---|---|---|---|
| submission | paper_submission_id | Submission, student, paper and current module | SubmissionReview.submission_id |
| proposal | proposal_id | Proposal, creator, reference links | ProposalReview.proposal_id |
| term_paper | term_paper_id | Project, owner, public repository/file link | TermPaperReview.term_paper_id |
| feedback | feedback_id | Feedback, author and its proposal/project target | FeedbackReview.feedback_id |

Show issue, current base grade/score, latest reviewer/time, override and effective value. Audit history supplies the grade at issue creation if authorized. No grade-selection ambiguity from multiple reviewers. A deleted target must be handled by the approved retention policy, not by an invalid FK.

## 13. Query and concurrency patterns

- Paper pages: query ResearchPaper by module_id ordered by position; discussions/submissions join by paper_id. Moving a paper changes placement only.
- Grading queue: left join target to unique review; effective grade NULL identifies ungraded items; no multiple-review aggregation.
- Feedback pages: fetch by the appropriate target FK, join author for role color, aggregate upvotes, left join score. Avoid N+1 ORM queries using batch/eager loads.
- Objection inbox: index by issue_status/raised_at, resolve target via XOR, join unique review. Lock issue on resolve/delete to serialize competing actions.
- Audit timeline: filter by entity_type/entity_id and order by created_at/audit_log_id; authorize before reading snapshots.
- Use SQLAlchemy transaction boundaries at service layer; no direct UI writes. Concurrency tests must cover simultaneous grading, overrides, paper moves/reorders, proposal claims, vote toggles, duplicate objections, and collaboration acceptance.

## 14. Impact of revisions on normalization and implementation

Removal of the placement table removes a one-to-one join and duplicate placement key; required module FK plus position uniqueness replaces it. Removing proposal reference rows simplifies writes but loses per-reference relational integrity, notes, reverse search and deduplication. Removal of local term-paper versions avoids duplicating GitHub history; assessment refers to the project, not a pinned commit. Shared reviews simplify joins and objections, while AuditLog preserves earlier values. Role-based color and derived graded state avoid redundant columns. JSONB provides flexible event snapshots without making operational tables schemaless. See section 7 for normalization qualifications.

## 15. External file and API strategy

Research papers and proposal references use public URLs; term papers use public GitHub or other public hosting links only. No binary uploads, private credentials or duplicated Git version management. Validate URLs and escape rendered links; reject unsafe schemes and do not fetch arbitrary URLs server-side without protections. Public accessibility is an assumption about user-supplied links, not a guarantee of continued availability. Existing Python ordering backend remains integrated via appropriate interface. No external API required for grading, feedback, votes, issues or audit. GitHub manages its own repository history and collaboration. Keep secrets out of URLs, database snapshots and logs.

## 16. Remaining assumptions and implementation decisions

The following are deliberately not finalized in the source clarifications:

1. Objection deadline requirement is confirmed; per-review `objection_deadline` is a proposed storage choice. Duration, time boundary, who configures it, publication/start trigger, and effects of subsequent grade updates/overrides need agreement. No objection without a configured valid deadline.
**clarification** - configured by Ta or faculty.
**clarification (Dec 3)** - the window opens when TA/faculty choose to open it (option at publication); an extension option must be provided. Grades are visible to students only after publishing (`published_at`). Open: can a published review be unpublished, and what happens to existing objections if so? **clarification** - no a published review can't be unpublished.
2. Exact numeric precision(decimal) - range 0.0 – 10.0 is confirmed. 


3. Per-FK ON DELETE/ON UPDATE actions, especially feedback deletion with grades/upvotes/issues, paper deletion with discussions/submissions, owner/user deletion with audit records, and proposal/term-paper deletion with taken status. Feedback deletion is required; design retention/deletion workflow before enabling destructive operations so historical issues and audit evidence are not accidentally lost. Whether to use archival/tombstone mechanism is not decided; no unapproved status fields added.

4. **clarification** - (for now dont implement the logging/auditing in backend just create a table in the database and it will be empty. auditing/logging is future work)

5. Eligibility for objections against shared term papers (owner vs active collaborators) 
**clarifcation** - any one can object the term paper grading either the owner/ active collaborators. 
6. Feedback edits after grading (whether require re-review)
**clarification** - no feedback edits after grading.

8. Public-link representation: `reference_links` TEXT with one URL per line is a proposed convention; null allowed for no links. Retained `github_repo_url` name accommodates legacy schema, but if accepting arbitrary public links a neutral name could be agreed later.
**clarfication**: accepts any public link for the urls of the documents.

---

# Part II — Deletion handling and data types (final, reviewed)

Sections 17 and 18 are kept separate from sections 1–16 on purpose. They record the decisions reviewed on 2026-12-03. **Where they conflict with section 8.3 ("FK update/delete actions will be finalized individually") or open item 3 of section 16, sections 17 and 18 apply.** Section 16 items 1, 2, 3 and 4 remain as written for history. **Section 19 (decisions made during development) comes last and supersedes anything above it that it changes**, in particular the purge order in 17.6 and the `CourseModule` columns.

## 17. Deletion handling

### 17.1 Decisions

| # | Topic | Decision |
|---|---|---|
| D1 | Removing a TA or a student who leaves | Add `User.is_active BOOLEAN NOT NULL DEFAULT true`. Removal sets it to false, login is refused and history is kept. Users are never hard-deleted by the app. |
| D2 | Deleting a paper that has submissions | Allowed only if **all** its submissions are ungraded. Graded submissions block the delete. |
| D3 | Deleting or editing graded items | A graded item (summary, proposal, term paper, feedback) cannot be deleted through the app, and cannot be edited after grading (summaries also cannot be edited after the deadline). A professor-only admin purge is planned as future work. |
| D4 | `TermPaper.github_repo_url` | Name is kept as is. |
| D5 | Grade precision | `NUMERIC(4,2)`, to allow quarter-point grades such as 8.25 (range 0–10 unchanged). |
| D6 | Primary key type | `BIGINT GENERATED ALWAYS AS IDENTITY` on all tables. |
| D7 | Text formatting | Users write Markdown. The raw Markdown is stored as `TEXT` and rendered sanitized and escaped. |
| D8 | Semester | A text `semester` column on the `User` table (for example `Monsoon2026`) so data can be purged per semester (see 17.6 for how it works and the open points). |
| D9 | Adding a TA | The professor enters the TA's **full name** and email when adding them. This pre-creates the `User` row (role `TA`) before the person first logs in through central auth (see 17.5). |

### 17.2 Principles

| Rule | Meaning |
|---|---|
| **R1** | Every FK that points at a `User` is `ON DELETE RESTRICT`. Users are never hard-deleted by the app. |
| **R2** | `CASCADE` is used only where the child cannot exist without its parent and has no independent value (review rows, comments under a deleted discussion, votes on deleted feedback, collaboration rows of a deleted term paper). |
| **R3** | **Graded items are protected evidence.** The service layer refuses to delete any item that has a base grade/score. This also covers items with issues, because issues only exist on graded items. A *pending* issue can be deleted by its author while it is pending. |
| **R4** | Deleting a parent may remove its dependants' work only if that work is **ungraded**. If any dependant (submission, feedback) is graded, the parent cannot be deleted. |
| **R5** | `SET NULL` is not used anywhere. Every FK to a parent is NOT NULL or part of an XOR check, so nulling it would break an invariant. |
| **R6** | `ON UPDATE` is `NO ACTION` everywhere. Primary keys never change. |
| **R7** | Every refused delete returns a friendly message such as "Cannot delete: 3 submissions are graded". A raw FK error must never reach the user. |
| **R8** | Every delete runs in one transaction. The service layer checks permissions and preconditions first; the DB constraint is the safety net. |
| **R9** | No editing of a graded item. For the term paper this applies to the stored record and link; the content behind the external link can still change outside BTP. |

### 17.3 Foreign-key delete actions (every foreign key)

| # | Child column → Parent | ON DELETE | Why |
|---|---|---|---|
| 1 | `ResearchPaper.added_by_user_id` → User | RESTRICT | R1 |
| 2 | `ResearchPaper.module_id` → CourseModule | RESTRICT | A module can be deleted only when it has no papers (17.4.2). |
| 3 | `ResearchPaper.placed_by_user_id` → User | RESTRICT | R1 |
| 4 | `Discussion.paper_id` → ResearchPaper | CASCADE | Discussions have no grades. They belong to the paper (17.4.1). |
| 5 | `Discussion.author_user_id` → User | RESTRICT | R1 |
| 6 | `DiscussionComment.discussion_id` → Discussion | CASCADE | Comments have no meaning without the discussion. |
| 7 | `DiscussionComment.author_user_id` → User | RESTRICT | R1 |
| 8 | `DiscussionComment(parent_comment_id, discussion_id)` → DiscussionComment | CASCADE | Deleting a comment removes its reply subtree. The service limits who can do this (17.4.4). |
| 9 | `PaperSubmission.paper_id` → ResearchPaper | CASCADE | R4. Ungraded submissions go with a deleted paper; the service refuses the delete if any submission is graded (guard, see 17.3 note). |
| 10 | `PaperSubmission.student_user_id` → User | RESTRICT | R1 |
| 11 | `SubmissionReview.submission_id` → PaperSubmission | CASCADE | A review is a 1:1 dependent of its submission. The graded-item guard is R3. |
| 12 | `SubmissionReview.reviewer_user_id` → User | RESTRICT | R1 |
| 13 | `SubmissionReview.faculty_override_by_user_id` → User | RESTRICT | R1 |
| 14 | `Proposal.created_by_user_id` → User | RESTRICT | R1 |
| 15 | `TermPaper.proposal_id` → Proposal | RESTRICT | A taken proposal cannot be deleted. Delete the term paper first, which releases the proposal. |
| 16 | `TermPaper.owner_user_id` → User | RESTRICT | R1 |
| 17 | `TermPaperCollaborator.term_paper_id` → TermPaper | CASCADE | Membership has no meaning without the project. |
| 18 | `TermPaperCollaborator.user_id` → User | RESTRICT | R1 |
| 19 | `CollaborationRequest.term_paper_id` → TermPaper | CASCADE | Requests have no meaning without the project. |
| 20 | `CollaborationRequest.requester_user_id` → User | RESTRICT | R1 |
| 21 | `CollaborationRequest.reviewed_by_user_id` → User | RESTRICT | R1 |
| 22 | `TermPaperReview.term_paper_id` → TermPaper | CASCADE | 1:1 dependent. R3 guard applies. |
| 23 | `TermPaperReview.reviewer_user_id` → User | RESTRICT | R1 |
| 24 | `TermPaperReview.faculty_override_by_user_id` → User | RESTRICT | R1 |
| 25 | `ProposalReview.proposal_id` → Proposal | CASCADE | 1:1 dependent. R3 guard applies. |
| 26 | `ProposalReview.reviewer_user_id` → User | RESTRICT | R1 |
| 27 | `ProposalReview.faculty_override_by_user_id` → User | RESTRICT | R1 |
| 28 | `Feedback.author_user_id` → User | RESTRICT | R1 |
| 29 | `Feedback.proposal_id` → Proposal | CASCADE | R4. Ungraded feedback goes with a deleted proposal; the service refuses the delete if any feedback is graded. Graded feedback that has an issue is additionally blocked by row 40. |
| 30 | `Feedback.term_paper_id` → TermPaper | CASCADE | R4. Same as row 29. |
| 31 | `FeedbackReview.feedback_id` → Feedback | CASCADE | 1:1 dependent. R3 guard applies. |
| 32 | `FeedbackReview.reviewer_user_id` → User | RESTRICT | R1 |
| 33 | `FeedbackReview.faculty_override_by_user_id` → User | RESTRICT | R1 |
| 34 | `FeedbackUpvote.feedback_id` → Feedback | CASCADE | Votes disappear with the feedback. |
| 35 | `FeedbackUpvote.user_id` → User | RESTRICT | R1 |
| 36 | `GradedItemIssue.raised_by_user_id` → User | RESTRICT | R1 |
| 37 | `GradedItemIssue.paper_submission_id` → PaperSubmission | RESTRICT | Objections are evidence. A target with any issue is permanent (R3). |
| 38 | `GradedItemIssue.proposal_id` → Proposal | RESTRICT | Same as row 37. |
| 39 | `GradedItemIssue.term_paper_id` → TermPaper | RESTRICT | Same as row 37. |
| 40 | `GradedItemIssue.feedback_id` → Feedback | RESTRICT | Same as row 37. `SET NULL` is impossible because of the XOR check. |
| 41 | `GradedItemIssue.resolved_by_user_id` → User | RESTRICT | R1 |
| 42 | `AuditLog.actor_user_id` → User | RESTRICT | History must stay attributable. |

**CASCADE plus service guard.** Rows 9, 11, 22, 25, 29, 30 and 31 are `CASCADE` at the database level, but the *"only if ungraded"* part of R3 and R4 is enforced by the service layer (the database cannot express "no child has a grade"). Alternative rejected: `RESTRICT` on these rows would also block deleting items that are merely ungraded. Tests must cover the guards. Rows 37–40 (issues) stay `RESTRICT`, so even a missed service guard cannot delete a graded item that has an objection.

**Reconciliation note.** The reviewed draft listed rows 9, 29 and 30 as `RESTRICT` while also saying that ungraded submissions or feedback do not block a delete. A `RESTRICT` FK would block the delete in that case, so these three rows are `CASCADE` with the guard. Please confirm.

### 17.4 Scenario handling

#### 17.4.1 Research paper deleted by an instructor

- **Who:** TA or professor, and only if the module is not `ordering_locked`.
- **Blocked if:** any submission for the paper is graded. Ungraded submissions do not block the delete.
- **Cascade:** the paper's discussions and comments, and its ungraded submissions, are deleted with it. The UI first shows "This will also delete N discussions, M comments and K ungraded submissions" and asks for confirmation.
- **After deletion:** the remaining `position` values in the module are **renumbered** in the same transaction. This relies on the deferrable unique constraint on (`module_id`, `position`) (18.1).

#### 17.4.2 Module deleted

- Allowed only when the module has **no papers** (row 2, `RESTRICT`). Move or delete the papers first.
- Blocked while `ordering_locked = true`.
- Gaps in `module_order` are not allowed: the remaining modules are renumbered in the same transaction (deferrable unique constraint).

#### 17.4.3 Discussion deleted

- **Author:** may delete their own discussion only if nobody else has commented (service check).
- **Instructors:** may delete any discussion as moderation; the whole thread goes (`CASCADE`).

#### 17.4.4 Discussion comment deleted

- **Author:** may delete their own comment only if it has no replies.
- **Instructors:** may delete any comment as moderation; the reply subtree goes with it (row 8). The UI warns with the reply count.
- No `[deleted]` placeholder, so no status field is needed.

#### 17.4.5 Student summary/opinion

- No delete feature. Students edit in place until the deadline, and not after grading (R9).
- The row can disappear only through its paper being deleted (17.4.1; ungraded only), or through an admin purge. A deleted submission takes its empty review with it (row 11). A submission with an issue cannot be deleted (row 37).

#### 17.4.6 Reviews (`SubmissionReview`, `ProposalReview`, `TermPaperReview`, `FeedbackReview`)

- No direct delete feature. Grades change by update, and every change is audited once auditing exists.
- A published review cannot lose its base value (CHECK: `published_at` requires a non-NULL base value).
- Reviews are removed only by the `CASCADE` from their target. Because a graded target cannot be deleted (R3), in practice only reviews with a NULL base value ever cascade away.

#### 17.4.7 Proposal

- **Who:** the creator or the professor.
- **Blocked if:** a term paper exists (row 15), any feedback on it is graded (R4), any issue exists (row 38), or the proposal itself has a graded review (R3).
- **On success:** the empty `ProposalReview`, all ungraded feedback and those feedback items' votes and empty reviews cascade.
- A proposal that has a term paper ("taken") cannot be deleted; the owner must delete the term paper first.

#### 17.4.8 Term paper

- **Who:** the owner or the professor.
- **Blocked if:** any feedback on it is graded, any issue exists (row 39), or it has a graded review (R3).
- **On success:** collaborators, requests, the empty review and all ungraded feedback (with their votes) cascade (rows 17, 19, 22, 30).
- **Same transaction:** the service sets `Proposal.proposal_status` back to `available`, so the proposal can be taken again.

#### 17.4.9 Collaborators and requests

- **Owner removes a collaborator:** `collaborator_status = 'removed'`, never a `DELETE`.
- **Collaborator withdraws:** `'withdrawn'`.
- **Rejoining:** updates the existing row (unique on `term_paper_id`, `user_id`).
- **Resolved requests:** never deleted; they stay as history.
- **Pending requests:** the requester may delete their own *pending* request ("cancel request"), the same pattern as pending objections. This is a small addition to the earlier requirements and is confirmed.

#### 17.4.10 Feedback

- **Author:** may delete their own feedback only while it is **ungraded** (no base score). This matches "no edits after grading" and stops a student deleting a bad score.
- **Instructors:** may delete any ungraded feedback as moderation.
- **Graded feedback:** cannot be deleted by anyone through the app (R3). If it also has an issue, the FK blocks it (row 40). Abusive graded feedback is handled by the professor-only admin purge, which is planned as future work.
- **On success:** the empty `FeedbackReview` and all `FeedbackUpvote` rows cascade (rows 31, 34).

#### 17.4.11 Upvotes

- A user removing their own vote is a plain `DELETE` of that row. Deleting the feedback cascades its votes (row 34).

#### 17.4.12 Objections (`GradedItemIssue`)

- **Pending:** the student who raised it may delete it; the slot is released (audited later).
- **Resolved:** never deleted; permanent history.
- **Target deletion:** blocked by rows 37–40, so an objection is never orphaned.

#### 17.4.13 Audit log

- Never deleted by the application. Normal DB credentials have no `DELETE`, `UPDATE` or `TRUNCATE` privilege; any purge uses a separate privileged role. Retention is a professor decision.
- No FK to targets, so deleting a target never touches history. `actor_user_id` is `RESTRICT`, so a user with audit events cannot be hard-deleted.

### 17.5 Account removal and TA administration

Hard-deleting a user is effectively impossible once they have done anything (rows 1, 3, 5, 7, 10, 12–14, 16, 18, 20–21, 23–24, 26–28, 32–33, 35–36, 41–42), and that is intentional.

- **Remove TA / student who drops:** set `is_active = false` (D1).
- **Add TA:** the professor enters the TA's **full name** and email. This pre-creates a `User` row with role `TA` (and the current `semester`) before the person first logs in through IIIT central auth; the first login matches the row by email. No placeholder name is needed, because `full_name` is supplied up front. Whether the student-side flow also pre-creates rows is decided with the auth work.

### 17.6 Semester and purge

- Add `semester VARCHAR(20) NOT NULL` (for example `Monsoon2026`) to the **`User`** table. Every user row belongs to one semester. Each semester therefore has its own set of user rows, including the professor and TAs (for example the professor is re-created, manually, at the start of each semester).
- All other data belongs to a semester through the user who created it, so no other table needs the column: papers and modules through `added_by_user_id`, discussions and comments through the author, submissions through the student, proposals through `created_by_user_id`, term papers through the owner, and feedback, reviews, votes, issues, collaborators and requests through their own FKs. Because every FK to `User` is `RESTRICT` (R1) and users of different semesters never reference each other, one semester can be removed without touching another.
- **Purge is an admin script, not an app feature.** For a chosen semester it deletes that semester's rows in this dependency order and does not rely on `ON DELETE CASCADE` shortcuts: `FeedbackUpvote` → `GradedItemIssue` → reviews → `Feedback` → collaborators and requests → `TermPaper` → `Proposal` → comments → `Discussion` → `PaperSubmission` → `ResearchPaper` → `CourseModule` → `User`. This allows keeping only the last semester's data and deleting earlier ones. **Superseded by 19.1:** the final purge order also removes `AuditLog` rows and deletes modules through the new `CourseModule.created_by_user_id`.
- **Email uniqueness changes.** The unique key on email becomes (`lower(email)`, `semester`) instead of `lower(email)` alone, so a returning student or the professor can have a row in each semester. Central-auth login resolves the email to the row of the **current** semester.
- **Decided: uniqueness of module order and DOI across semesters.** Option (b): the service layer guarantees `CourseModule.module_order` is unique and `ResearchPaper.doi` is not duplicated within the current semester (the owning users' semester). The global DB unique constraints on these two columns are dropped so semesters can coexist; the deferrable unique on `ResearchPaper(module_id, position)` stays, since `module_id` is already semester-scoped.
- **Decided: current semester.** The current semester is one application setting, `CURRENT_SEMESTER` (for example `Monsoon2026`), in the environment configuration. There is no table for it. It is changed by hand at the start of each term. Central-auth login matches the email against the `User` row whose `semester` equals this setting, and new rows (for example a TA added by the professor) get this value.

### 17.7 Confirmed in review

R3 and R4 (modified as above); cascade-plus-guard on the review FKs; instructor moderation limits (17.4.3, 17.4.4, 17.4.10); `is_active`; cancel of a pending collaboration request; admin purge of graded items as future work.


## 18. Data types

### 18.1 Global conventions

| Topic | Choice | Reason |
|---|---|---|
| Primary keys | `BIGINT GENERATED ALWAYS AS IDENTITY` | One uniform type, so FKs always match. The overhead at this scale is negligible, and `AuditLog` could grow. Readable integer IDs suit URLs such as `/papers/12`. Authorization is enforced server-side, so enumeration is not a concern. UUID is the alternative, but it is unnecessary here. |
| Foreign keys | `BIGINT` | Must match the PK type. |
| Timestamps | `TIMESTAMPTZ` | Required by the design. Stored in UTC and displayed in IST. Deadlines compare correctly across time zones. |
| `created_at` default | `DEFAULT now()` | Server-side default, which is safe if rows are inserted outside the app. |
| `updated_at` | `TIMESTAMPTZ` NULL, set by the service on edit | NULL means never edited, as in the design. |
| Booleans | `BOOLEAN NOT NULL DEFAULT …` | |
| Short text | `VARCHAR(n)` | The DB enforces a safety-net limit. The app validates the same limit and shows friendly errors. |
| Long text | `TEXT` | No performance difference in PostgreSQL. App-level length limits are noted per column. |
| Enumerations | `VARCHAR(n)` plus a `CHECK` constraint | The design already uses CHECKs. Native PG `ENUM` is painful to change with Alembic. In SQLAlchemy use `Enum(..., native_enum=False, create_constraint=True)`. |
| Grades and scores | `NUMERIC(4,2)` | Exact decimal, never `FLOAT`. Allows quarter-point grades such as 8.25 (D5). Range stays 0–10 via CHECK. |
| URLs | `VARCHAR(2048)` plus `CHECK (url ~* '^https?://')` | Rejects unsafe schemes such as `javascript:` at the DB level. Rendering still escapes the link. |
| JSON | `JSONB` | Audit snapshots only. |
| Extensions | None required | Email uniqueness uses a `lower(email)` unique index, so `citext` is not needed. |

Notes: the unique constraint on `ResearchPaper(module_id, position)` is `DEFERRABLE INITIALLY DEFERRED` (`CourseModule(module_order)` has no DB unique, see 17.6), so reordering, deleting and renumbering within one transaction do not hit transient collisions. The Markdown decision (D7) affects rendering only; the stored type is `TEXT`.

### 18.2 Entity-by-entity types

Format: attribute, PostgreSQL type, constraints and notes. PK, FK and unique details are in section 4; only type-related points appear here. Application limits ("App limit") are validated in the service layer; the DB column stays `TEXT`.

#### `User`

| Attribute | Type | Notes |
|---|---|---|
| `user_id` | BIGINT identity | PK |
| `full_name` | VARCHAR(150) | |
| `email` | VARCHAR(254) | 254 is the RFC maximum. Store lowercase. Unique index on (`lower(email)`, `semester`) (17.6). This is the identity key for IIIT central auth later. |
| `password_hash` | VARCHAR(255) NULL | Argon2 or bcrypt output. It will likely be unused after central auth. |
| `github_username` | VARCHAR(39) NULL | GitHub's maximum is 39 characters. Add `CHECK (github_username ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$')`. |
| `role` | VARCHAR(10) + CHECK | `professor`, `TA`, `student` |
| `is_active` | BOOLEAN NOT NULL DEFAULT true | **Addition (D1, 17.1).** Removal of a TA or student sets it to false. |
| `semester` | VARCHAR(20) NOT NULL | **Addition (D8, 17.6).** For example `Monsoon2026`. |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |

#### `CourseModule`

| Attribute | Type | Notes |
|---|---|---|
| `module_id` | BIGINT identity | PK |
| `module_name` | VARCHAR(200) | |
| `module_description` | TEXT NULL | App limit about 2,000 characters. |
| `module_order` | INTEGER + CHECK > 0 | No DB unique constraint. The service swaps, deletes and renumbers modules in one transaction, and uniqueness is enforced per semester by the service, not by a DB constraint (17.6). |
| `ordering_locked` | BOOLEAN NOT NULL DEFAULT false | |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |

#### `ResearchPaper`

| Attribute | Type | Notes |
|---|---|---|
| `paper_id` | BIGINT identity | PK |
| `title` | VARCHAR(500) | Paper titles can be long. |
| `abstract` | TEXT NULL | |
| `publication_year` | SMALLINT NULL + CHECK BETWEEN 1900 AND 2100 | |
| `doi` | VARCHAR(255) NULL | Store the bare DOI, lowercase, without the `https://doi.org/` prefix. `CHECK (doi ~ '^10\.\d{4,9}/\S+$')`. No DB unique constraint; the service ensures no duplicate DOI within a semester (17.6). |
| `paper_url` | VARCHAR(2048) | The public link. The PDF opens in a new tab. https check as in B.1. |
| `pdf_url` | VARCHAR(2048) NULL | Optional direct PDF link. https check. |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `added_by_user_id` | BIGINT | FK |
| `module_id` | BIGINT | FK |
| `position` | INTEGER + CHECK > 0 | UQ (`module_id`, `position`), `DEFERRABLE INITIALLY DEFERRED` so a reorder can renumber without transient collisions. |
| `placed_by_user_id` | BIGINT | FK |
| `placed_at` | TIMESTAMPTZ NOT NULL | |
| `submission_enabled` | BOOLEAN NOT NULL DEFAULT true | |
| `submission_deadline` | TIMESTAMPTZ NULL | |

#### `Discussion`

| Attribute | Type | Notes |
|---|---|---|
| `discussion_id` | BIGINT identity | PK |
| `paper_id`, `author_user_id` | BIGINT | FKs |
| `title` | VARCHAR(200) | |
| `body` | TEXT | App limit about 10,000 characters. |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `updated_at` | TIMESTAMPTZ NULL | |

#### `DiscussionComment`

| Attribute | Type | Notes |
|---|---|---|
| `comment_id` | BIGINT identity | PK |
| `discussion_id`, `author_user_id` | BIGINT | FKs |
| `parent_comment_id` | BIGINT NULL | Composite self-FK with `discussion_id`. |
| `body` | TEXT | App limit about 5,000 characters. |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `updated_at` | TIMESTAMPTZ NULL | |

#### `PaperSubmission`

| Attribute | Type | Notes |
|---|---|---|
| `submission_id` | BIGINT identity | PK |
| `paper_id`, `student_user_id` | BIGINT | FKs |
| `content` | TEXT | Summary or opinion. Markdown text (D7). App limit about 20,000 characters. |
| `submitted_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `updated_at` | TIMESTAMPTZ NULL | |

#### The four review tables

This applies to `SubmissionReview`, `ProposalReview`, `TermPaperReview` and `FeedbackReview`. Their column sets are identical apart from the names noted below.

| Attribute | Type | Notes |
|---|---|---|
| PK (`review_id`, `proposal_review_id`, `term_paper_review_id`, `feedback_review_id`) | BIGINT identity | |
| Target FK (`submission_id`, `proposal_id`, `term_paper_id`, `feedback_id`) | BIGINT, UNIQUE | |
| `reviewer_user_id` | BIGINT | FK |
| `grade` (`score` in `FeedbackReview`) | NUMERIC(4,2) NULL + CHECK BETWEEN 0 AND 10 | Exact decimal (D5). Zero is valid. Two decimals are allowed; quarter-point steps are a UI convention, not enforced by the DB. |
| `feedback` (`review_note` in `FeedbackReview`) | TEXT NULL | App limit about 5,000 characters. |
| `reviewed_at` | TIMESTAMPTZ NOT NULL | |
| `faculty_override_grade` (`faculty_override_score` in `FeedbackReview`) | NUMERIC(4,2) NULL + CHECK BETWEEN 0 AND 10 | |
| `faculty_override_by_user_id` | BIGINT NULL | FK |
| `faculty_override_at` | TIMESTAMPTZ NULL | |
| `faculty_override_reason` | TEXT NULL | App limit about 1,000 characters. |
| `objection_deadline` | TIMESTAMPTZ NULL | |
| `published_at` | TIMESTAMPTZ NULL | NULL means unpublished. |

#### `Proposal`

| Attribute | Type | Notes |
|---|---|---|
| `proposal_id` | BIGINT identity | PK |
| `title` | VARCHAR(300) | |
| `description` | TEXT | App limit about 20,000 characters. |
| `created_by_user_id` | BIGINT | FK |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `updated_at` | TIMESTAMPTZ NULL | |
| `proposal_status` | VARCHAR(10) + CHECK | `available`, `taken`. Default `available`. |
| `reference_links` | TEXT NULL | One URL per line. App validation of each line (https only, maximum 20 links). The DB cannot check per line. |

#### `TermPaper`

| Attribute | Type | Notes |
|---|---|---|
| `term_paper_id` | BIGINT identity | PK |
| `proposal_id` | BIGINT, UNIQUE | FK |
| `title` | VARCHAR(300) | |
| `description` | TEXT NULL | App limit about 5,000 characters. |
| `owner_user_id` | BIGINT | FK |
| `github_repo_url` | VARCHAR(2048) | Any public link (not only GitHub), https check. The name is kept (D4). |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |

#### `TermPaperCollaborator`

| Attribute | Type | Notes |
|---|---|---|
| `term_paper_collaborator_id` | BIGINT identity | PK |
| `term_paper_id`, `user_id` | BIGINT | FKs |
| `joined_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `collaborator_status` | VARCHAR(10) + CHECK | `active`, `removed`, `withdrawn` |

#### `CollaborationRequest`

| Attribute | Type | Notes |
|---|---|---|
| `collaboration_request_id` | BIGINT identity | PK |
| `term_paper_id`, `requester_user_id` | BIGINT | FKs |
| `request_message` | VARCHAR(1000) NULL | |
| `request_status` | VARCHAR(10) + CHECK | `pending`, `accepted`, `rejected` |
| `requested_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `reviewed_by_user_id` | BIGINT NULL | FK |
| `reviewed_at` | TIMESTAMPTZ NULL | |

#### `Feedback`

| Attribute | Type | Notes |
|---|---|---|
| `feedback_id` | BIGINT identity | PK |
| `author_user_id` | BIGINT | FK |
| `proposal_id`, `term_paper_id` | BIGINT NULL | XOR check. |
| `content` | TEXT | App limit about 5,000 characters. |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `updated_at` | TIMESTAMPTZ NULL | |

#### `FeedbackUpvote`

| Attribute | Type | Notes |
|---|---|---|
| `feedback_upvote_id` | BIGINT identity | PK |
| `feedback_id`, `user_id` | BIGINT | FKs. UQ (`feedback_id`, `user_id`). |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |

#### `GradedItemIssue`

| Attribute | Type | Notes |
|---|---|---|
| `issue_id` | BIGINT identity | PK |
| `raised_by_user_id` | BIGINT | FK |
| `paper_submission_id`, `proposal_id`, `term_paper_id`, `feedback_id` | BIGINT NULL | XOR check. |
| `issue_type` | VARCHAR(15) + CHECK | `submission`, `proposal`, `term_paper`, `feedback` |
| `issue_description` | TEXT | App limit about 5,000 characters. |
| `issue_status` | VARCHAR(10) + CHECK | `pending`, `resolved`. Default `pending`. |
| `raised_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |
| `resolved_by_user_id` | BIGINT NULL | FK |
| `resolved_at` | TIMESTAMPTZ NULL | |
| `resolution_note` | TEXT NULL | App limit about 5,000 characters. |

#### `AuditLog`

| Attribute | Type | Notes |
|---|---|---|
| `audit_log_id` | BIGINT identity | PK. This table is the one most likely to grow. |
| `actor_user_id` | BIGINT | FK |
| `actor_role` | VARCHAR(10) + CHECK | Role at the time of the action. |
| `action_type` | VARCHAR(50) | Controlled vocabulary, enforced in the app. |
| `entity_type` | VARCHAR(50) | Controlled vocabulary, enforced in the app. |
| `entity_id` | BIGINT | Matches the target PKs. Not an FK. |
| `previous_values`, `new_values` | JSONB NULL | At least one must be non-NULL. |
| `reason` | TEXT NULL | |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT now() | |

The table is created but stays empty for now (auditing is future work).

### 18.3 Schema additions introduced by sections 17 and 18

Sections 4–9 above are unchanged; this list is the complete set of schema changes made here.

| Change | Where | Source |
|---|---|---|
| `is_active BOOLEAN NOT NULL DEFAULT true` | `User` | D1 |
| `semester VARCHAR(20) NOT NULL` | `User` only | D8 |
| Email unique becomes (`lower(email)`, `semester`) | `User` | D8 |
| Grade/score columns are `NUMERIC(4,2)` | the four review tables | D5 |
| `published_at`, `objection_deadline` | the four review tables | already in sections 4.7–4.15 |
| FK delete actions per 17.3 | all foreign keys | D1–D3 |

### 18.4 Open points in sections 17 and 18

1. Rows 9, 29 and 30 changed from `RESTRICT` to `CASCADE` with a service guard (17.3 reconciliation note). Confirmed.
2. Cross-semester uniqueness of `CourseModule.module_order` and `ResearchPaper.doi` (17.6). Decided: unique per semester, enforced by the service layer.
3. Where the "current semester" value is stored (17.6). Decided: the `CURRENT_SEMESTER` environment setting, no table.
4. Rule R9 (no edits after grading) also blocks changing a term paper's stored link after grading. Confirm that this is intended. Confirmed: a term paper is not changed after grading.

---

# Part III — Decisions made during development

## 19. Decisions made during development

Recorded 2026-12-03, after the first real run of `db/init_db.sql` and the test suite in `db/tests/`. These are final. Where they differ from sections 1–18, this section applies.

### 19.1 Semester purge (final)

The testing in `db/tests/purge_admin.sql` showed two gaps in the order given in 17.6. Both are closed here.

- **`AuditLog` rows must be deleted too.** `AuditLog.actor_user_id` is `RESTRICT`, so a user with audit events cannot be deleted. The purge deletes the semester's audit rows (by actor) just before the users.
- **Modules need an owner.** `CourseModule` had no link to a user, so a purge could not tell which modules belong to which semester. It now has `created_by_user_id` (19.2), and the purge deletes a semester's modules through it.

**Final purge order for one semester** (run as the `admin` role, never as the application role, in one transaction; every step selects rows by the semester's user ids):

| Step | Table | Selected by |
|---|---|---|
| 1 | `FeedbackUpvote` | `user_id` |
| 2 | `GradedItemIssue` | `raised_by_user_id` |
| 3 | `SubmissionReview`, `ProposalReview`, `TermPaperReview`, `FeedbackReview` | `reviewer_user_id` |
| 4 | `Feedback` | `author_user_id` |
| 5 | `TermPaperCollaborator`, `CollaborationRequest` | `user_id`, `requester_user_id` |
| 6 | `TermPaper` | `owner_user_id` |
| 7 | `Proposal` | `created_by_user_id` |
| 8 | `DiscussionComment`, then `Discussion` | `author_user_id` |
| 9 | `PaperSubmission` | `student_user_id` |
| 10 | `ResearchPaper` | `added_by_user_id` |
| 11 | `CourseModule` | `created_by_user_id` |
| 12 | `AuditLog` | `actor_user_id` |
| 13 | `User` | the semester |

The purge is an admin script (`scripts/`, to be written), not an application feature. It does not rely on `ON DELETE CASCADE` shortcuts. Tested: after purging a full `Winter2027` data set, every table returned to its `Monsoon2026`-only counts.

### 19.2 Schema change: `CourseModule.created_by_user_id`

| Item | Decision |
|---|---|
| Column | `created_by_user_id BIGINT NOT NULL`, foreign key to `User`, `ON DELETE RESTRICT` (R1). |
| Why | Gives a module a semester through its creator, like every other table (17.6), so the purge can delete it. |
| Index | None for now (small tables). Add one if the purge becomes slow. |
| Counts after the change | 43 foreign keys: 24 point at `User` (all `RESTRICT`), 13 `CASCADE`, 30 `RESTRICT` in total. The table in 17.3 has one more row, `CourseModule.created_by_user_id` → `User`, `RESTRICT`, R1. |

### 19.3 Rules the backend must enforce

The database cannot express these (they cross tables, depend on who is logged in, or depend on the current time). Each was probed in `db/tests/features.sql`: the database accepts the bad data, so the service layer is the only protection. Every one needs a service check and a test.

| # | Area | Rule the service must enforce |
|---|---|---|
| B1 | Roles | Only a professor adds or removes TAs. (Role-change audit deferred, see B25.) |
| B2 | Roles | Only a student may submit a summary, raise an objection or be a student reviewer target. A TA cannot be a student in the course. |
| B3 | Roles | `reviewer_user_id` must be a TA or the professor. Only the professor may set the `faculty_override_*` columns. |
| B4 | Users | A deactivated user (`is_active = false`) cannot log in and cannot create new content. Their history stays. |
| B5 | Users | Login picks the row whose `semester` equals `CURRENT_SEMESTER`. Email is stored in lowercase. |
| B6 | Modules and papers | Only a TA or the professor adds, moves, deletes or orders papers and modules. |
| B7 | Modules and papers | Respect `ordering_locked` on both the source and the destination module. |
| B8 | Modules and papers | `module_order` is unique per semester and has no gaps. The service swaps and renumbers in one transaction (17.4.2). |
| B9 | Modules and papers | `ResearchPaper.doi` is not duplicated within a semester. DOI is stored bare and in lowercase. |
| B10 | Modules and papers | Deleting a paper is refused if any of its submissions is graded (R4); the UI shows the cascade counts first (17.4.1). |
| B11 | Discussions | Reject comment cycles. The database stops self-parenting and cross-discussion parents, but not a reparenting that creates a loop, so the service never changes `parent_comment_id`. |
| B12 | Discussions | An author deletes their own discussion only if nobody else commented, and their own comment only if it has no replies. Instructors may delete any (17.4.3, 17.4.4). |
| B13 | Submissions | A summary can be edited only while `submission_enabled` is true, before `submission_deadline` (NULL means no deadline), and never after grading (R9). |
| B14 | Reviews | A published review can never be unpublished. |
| B15 | Reviews | Publishing requires a base grade (the database also checks this). Publishing and the objection deadline are set by a TA or the professor, (audit of each set or extension is deferred, see B25). A review published with no `objection_deadline` simply never opens objections. |
| B16 | Reviews | A grade write is an upsert on the target (`INSERT ... ON CONFLICT (target) DO UPDATE`) that replaces `reviewer_user_id` and `reviewed_at`. A TA edit never clears an override. |
| B17 | Objections | Only a student, only on a published review, before `objection_deadline`, and only if eligible for the item: own summary, own feedback, own proposal, or for a term paper the owner or an active collaborator. |
| B18 | Objections | Only the author deletes their own pending objection. Only the professor resolves. Resolved objections are never deleted. |
| B19 | Proposals and term papers | `proposal_status` follows the term paper: `taken` when one is created, back to `available` when it is deleted, in the same transaction. |
| B20 | Proposals and term papers | A graded item (summary, proposal, term paper, feedback) cannot be deleted through the app (R3) and cannot be edited after grading (R9, including the term-paper link). |
| B21 | Collaboration | The term-paper owner never appears as a collaborator. The owner cannot request collaboration on their own paper, nor can an active collaborator. |
| B22 | Collaboration | Only the owner resolves requests. Accepting creates or reactivates the membership in the same transaction. Removing sets `removed`, withdrawing sets `withdrawn`, and rejoining updates the existing row. |
| B23 | Collaboration | A requester may delete only their own pending request. |
| B24 | Feedback and votes | Nobody upvotes their own feedback. Feedback is edited or deleted only while ungraded. |
| B25 | Audit | **DEFERRED (future work): the backend does not write audit events in the initial versions; the table exists for future use.** When implemented: the application writes audit events in the same transaction as the change. No update or delete of `AuditLog` (the database also denies this to `general_user`). Never log secrets. |
| B26 | General | Every refused delete returns a friendly message (R7). Every URL and Markdown field is validated, escaped and rendered safely. Length limits listed in 18.2 ("App limit") are checked in the service. |

### 19.4 Other development decisions

| Topic | Decision |
|---|---|
| Database and roles | Database `course`. Role `admin` owns the schema and runs migrations and purges. Role `general_user` is the application role: `SELECT`, `INSERT`, `UPDATE`, `DELETE` on all tables, and on `audit_logs` only `INSERT` and `SELECT`. Setup steps are in `db/db_commands.txt`. |
| Names | Tables are snake_case plurals (`users`, `research_papers`, ...), `feedback` and `audit_logs` included. Constraints and indexes are named explicitly (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`) for Alembic. |
| URL check | `^https?://` on all stored URLs (any public link). The app may require https only. |
| Defaults the design left open | `placed_at` and `reviewed_at` default to `now()`; `request_status` defaults to `pending`; `collaborator_status` defaults to `active`. `action_type` and `entity_type` in `audit_logs` have no database check. The app owns that vocabulary. |
| Indexes | Foreign-key indexes on user columns that section 9 marks "optional" are not created. |
| Tests | `db/tests/` holds the test suite (`run_all.sql`, `purge_admin.sql`, `perf.sql`, `concurrency.sh`). Run `run_all.sql` as `general_user`. Every run is rolled back, so the real tables stay empty. |
| Test result (2026-12-03) | 251 of 251 feature tests passed. Key queries ran in 2 ms or less at 500 users, 20k submissions and 50k audit rows. Races on duplicate objections, votes, proposal claims, collaboration requests and paper positions were all resolved by the unique constraints. |

