-- =============================================================================
-- BTP Course Website - initial PostgreSQL schema (18 tables)
-- Source of truth: docs/BTP_Final_Database_Design_Revised.md (sections 1-18).
--
-- Run once, as a role that may CREATE DATABASE:
--     psql -U <admin_role> -f db/init_db.sql
--
-- * Creates database course, then connects to it and creates everything.
-- * If course already exists, CREATE DATABASE fails and the script stops
--   (ON_ERROR_STOP) before touching anything. Nothing is dropped or replaced.
-- * The schema is created in ONE transaction: any error rolls it all back.
-- * No sample data, no extensions, no roles.
--
-- Naming: snake_case plural table names (the design's "User" becomes `users`,
-- because USER is a reserved word in PostgreSQL). Constraints and indexes are
-- named explicitly so later Alembic migrations can refer to them.
--
-- Defaults chosen where the design is silent (all marked "DEFAULT CHOICE"):
--   * email unique index is on (lower(email), semester), as in section 17.6.
--   * URL CHECK is '^https?://' as in section 18.1 (any public link accepted;
--     the app may still insist on https only).
--   * placed_at and reviewed_at default to now(); the service overwrites them.
--   * request_status defaults to 'pending'; collaborator_status to 'active'.
--   * action_type / entity_type in audit_logs have NO CHECK list, because the
--     vocabulary is not final. The app owns it.
--   * Foreign-key indexes on user columns that section 9 marks "optional"
--     are not created (tiny data volume; add later if EXPLAIN shows a need).
--
-- Delete actions follow section 17.3: every FK to users is RESTRICT; CASCADE
-- only for dependent rows; no SET NULL; ON UPDATE is left at NO ACTION.
-- =============================================================================

\set ON_ERROR_STOP on

CREATE DATABASE course;
\connect course

BEGIN;

-- -----------------------------------------------------------------------------
-- 1. users
-- Rules kept in the app: users are never hard-deleted (deactivate with
-- is_active); only the professor adds/removes TAs; role changes are audited;
-- store email in lowercase; login picks the row whose semester equals the
-- CURRENT_SEMESTER environment setting (17.6).
-- -----------------------------------------------------------------------------
CREATE TABLE users (
    user_id         BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name       VARCHAR(150)  NOT NULL,
    email           VARCHAR(254)  NOT NULL,
    password_hash   VARCHAR(255),                        -- NULL with central auth
    github_username VARCHAR(39),
    role            VARCHAR(10)   NOT NULL,
    is_active       BOOLEAN       NOT NULL DEFAULT true,
    semester        VARCHAR(20)   NOT NULL,              -- e.g. 'Monsoon2026'
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT pk_users PRIMARY KEY (user_id),
    CONSTRAINT ck_users_role CHECK (role IN ('professor', 'TA', 'student')),
    CONSTRAINT ck_users_github_username
        CHECK (github_username IS NULL
               OR github_username ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$')
);

-- Case-insensitive email, one row per semester (returning users get a new row).
CREATE UNIQUE INDEX uq_users_email_semester ON users (lower(email), semester);

-- -----------------------------------------------------------------------------
-- 2. course_modules
-- created_by_user_id (added during development, design section 19.2) ties each
-- module to the user who created it, and so to a semester, so the semester purge
-- can find the module rows it must delete.
-- No DB unique on module_order (17.6): the service keeps it unique per
-- semester and renumbers on delete. A module with papers cannot be deleted
-- (RESTRICT from research_papers). Locked modules: service refuses changes.
-- -----------------------------------------------------------------------------
CREATE TABLE course_modules (
    module_id          BIGINT GENERATED ALWAYS AS IDENTITY,
    module_name        VARCHAR(200) NOT NULL,
    module_description TEXT,
    module_order       INTEGER      NOT NULL,
    ordering_locked    BOOLEAN      NOT NULL DEFAULT false,
    created_by_user_id BIGINT       NOT NULL,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT pk_course_modules PRIMARY KEY (module_id),
    CONSTRAINT fk_course_modules_created_by
        FOREIGN KEY (created_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_course_modules_order CHECK (module_order > 0)
);

-- -----------------------------------------------------------------------------
-- 3. research_papers
-- Placement (module_id, position) is merged into the paper row. A move updates
-- module_id/position/placed_by_user_id/placed_at in one transaction.
-- The (module_id, position) unique is DEFERRABLE INITIALLY DEFERRED so reorder
-- and renumber inside one transaction do not collide.
-- No DB unique on doi (17.6): the service prevents duplicates within a
-- semester. Store the bare DOI in lowercase (service).
-- App rules: only TA/professor add/move/delete; refuse when the module is
-- locked; refuse delete if any submission of the paper is graded (17.4.1).
-- -----------------------------------------------------------------------------
CREATE TABLE research_papers (
    paper_id            BIGINT GENERATED ALWAYS AS IDENTITY,
    title               VARCHAR(500)  NOT NULL,
    abstract            TEXT,
    publication_year    SMALLINT,
    doi                 VARCHAR(255),
    paper_url           VARCHAR(2048) NOT NULL,
    pdf_url             VARCHAR(2048),
    created_at          TIMESTAMPTZ   NOT NULL DEFAULT now(),
    added_by_user_id    BIGINT        NOT NULL,
    module_id           BIGINT        NOT NULL,
    position            INTEGER       NOT NULL,
    placed_by_user_id   BIGINT        NOT NULL,
    placed_at           TIMESTAMPTZ   NOT NULL DEFAULT now(),   -- DEFAULT CHOICE
    submission_enabled  BOOLEAN       NOT NULL DEFAULT true,
    submission_deadline TIMESTAMPTZ,                            -- NULL = no deadline
    CONSTRAINT pk_research_papers PRIMARY KEY (paper_id),
    CONSTRAINT fk_research_papers_added_by
        FOREIGN KEY (added_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_research_papers_module
        FOREIGN KEY (module_id) REFERENCES course_modules (module_id) ON DELETE RESTRICT,
    CONSTRAINT fk_research_papers_placed_by
        FOREIGN KEY (placed_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT uq_research_papers_module_position
        UNIQUE (module_id, position) DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT ck_research_papers_position CHECK (position > 0),
    CONSTRAINT ck_research_papers_year
        CHECK (publication_year IS NULL OR publication_year BETWEEN 1900 AND 2100),
    CONSTRAINT ck_research_papers_doi
        CHECK (doi IS NULL OR doi ~ '^10\.\d{4,9}/\S+$'),
    CONSTRAINT ck_research_papers_paper_url CHECK (paper_url ~* '^https?://'),
    CONSTRAINT ck_research_papers_pdf_url
        CHECK (pdf_url IS NULL OR pdf_url ~* '^https?://')
);

CREATE INDEX ix_research_papers_doi ON research_papers (doi) WHERE doi IS NOT NULL;

-- -----------------------------------------------------------------------------
-- 4. discussions
-- Deleted with the paper (CASCADE). App: an author may delete only if nobody
-- else commented; instructors may delete any (17.4.3). updated_at NULL = never
-- edited; the service sets it.
-- -----------------------------------------------------------------------------
CREATE TABLE discussions (
    discussion_id  BIGINT GENERATED ALWAYS AS IDENTITY,
    paper_id       BIGINT       NOT NULL,
    author_user_id BIGINT       NOT NULL,
    title          VARCHAR(200) NOT NULL,
    body           TEXT         NOT NULL,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ,
    CONSTRAINT pk_discussions PRIMARY KEY (discussion_id),
    CONSTRAINT fk_discussions_paper
        FOREIGN KEY (paper_id) REFERENCES research_papers (paper_id) ON DELETE CASCADE,
    CONSTRAINT fk_discussions_author
        FOREIGN KEY (author_user_id) REFERENCES users (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_discussions_paper ON discussions (paper_id);

-- -----------------------------------------------------------------------------
-- 5. discussion_comments
-- A reply is a comment with parent_comment_id. The composite self-FK forces the
-- parent to be in the same discussion. NULL parent = top-level (MATCH SIMPLE
-- skips the check). Deleting a comment deletes its replies (CASCADE).
-- App/trigger (not done here): reject reparenting that creates a cycle. Since
-- a parent must already exist and the app never changes parent_comment_id,
-- cycles cannot arise from normal inserts.
-- -----------------------------------------------------------------------------
CREATE TABLE discussion_comments (
    comment_id        BIGINT GENERATED ALWAYS AS IDENTITY,
    discussion_id     BIGINT      NOT NULL,
    author_user_id    BIGINT      NOT NULL,
    parent_comment_id BIGINT,
    body              TEXT        NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ,
    CONSTRAINT pk_discussion_comments PRIMARY KEY (comment_id),
    CONSTRAINT uq_discussion_comments_id_discussion UNIQUE (comment_id, discussion_id),
    CONSTRAINT fk_discussion_comments_discussion
        FOREIGN KEY (discussion_id) REFERENCES discussions (discussion_id) ON DELETE CASCADE,
    CONSTRAINT fk_discussion_comments_author
        FOREIGN KEY (author_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_discussion_comments_parent
        FOREIGN KEY (parent_comment_id, discussion_id)
        REFERENCES discussion_comments (comment_id, discussion_id) ON DELETE CASCADE,
    CONSTRAINT ck_discussion_comments_not_self_parent
        CHECK (parent_comment_id IS NULL OR parent_comment_id <> comment_id)
);

CREATE INDEX ix_discussion_comments_thread ON discussion_comments (discussion_id, created_at);
CREATE INDEX ix_discussion_comments_parent ON discussion_comments (parent_comment_id, discussion_id);

-- -----------------------------------------------------------------------------
-- 6. paper_submissions
-- One summary/opinion per student per paper. App rules: only students submit;
-- edit only while submission_enabled and before the deadline, and never after
-- grading (R9); no delete feature. Cascades from the paper (ungraded only,
-- guarded by the service).
-- -----------------------------------------------------------------------------
CREATE TABLE paper_submissions (
    submission_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    paper_id        BIGINT      NOT NULL,
    student_user_id BIGINT      NOT NULL,
    content         TEXT        NOT NULL,
    submitted_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ,
    CONSTRAINT pk_paper_submissions PRIMARY KEY (submission_id),
    CONSTRAINT fk_paper_submissions_paper
        FOREIGN KEY (paper_id) REFERENCES research_papers (paper_id) ON DELETE CASCADE,
    CONSTRAINT fk_paper_submissions_student
        FOREIGN KEY (student_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT uq_paper_submissions_paper_student UNIQUE (paper_id, student_user_id)
);

CREATE INDEX ix_paper_submissions_student ON paper_submissions (student_user_id);

-- -----------------------------------------------------------------------------
-- 7. submission_reviews  (shared pattern for all four review tables)
-- One current review row per graded item. Effective grade is
-- COALESCE(faculty_override_grade, grade) and is NOT stored.
-- App rules: TA/professor write the base grade; ONLY the professor sets the
-- override fields; a student sees nothing while published_at IS NULL; an
-- objection needs published_at set and objection_deadline in the future;
-- a published review cannot be unpublished; every change is audited (future).
-- The review row is removed only by CASCADE from its target, and the service
-- refuses to delete a graded target (R3).
-- -----------------------------------------------------------------------------
CREATE TABLE submission_reviews (
    review_id                   BIGINT GENERATED ALWAYS AS IDENTITY,
    submission_id               BIGINT       NOT NULL,
    reviewer_user_id            BIGINT       NOT NULL,
    grade                       NUMERIC(4,2),
    feedback                    TEXT,
    reviewed_at                 TIMESTAMPTZ  NOT NULL DEFAULT now(),   -- DEFAULT CHOICE
    faculty_override_grade      NUMERIC(4,2),
    faculty_override_by_user_id BIGINT,
    faculty_override_at         TIMESTAMPTZ,
    faculty_override_reason     TEXT,
    objection_deadline          TIMESTAMPTZ,                           -- NULL = objections not open
    published_at                TIMESTAMPTZ,                           -- NULL = unpublished
    CONSTRAINT pk_submission_reviews PRIMARY KEY (review_id),
    CONSTRAINT uq_submission_reviews_submission UNIQUE (submission_id),
    CONSTRAINT fk_submission_reviews_submission
        FOREIGN KEY (submission_id) REFERENCES paper_submissions (submission_id) ON DELETE CASCADE,
    CONSTRAINT fk_submission_reviews_reviewer
        FOREIGN KEY (reviewer_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_submission_reviews_override_by
        FOREIGN KEY (faculty_override_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_submission_reviews_grade
        CHECK (grade IS NULL OR grade BETWEEN 0 AND 10),
    CONSTRAINT ck_submission_reviews_override_grade
        CHECK (faculty_override_grade IS NULL OR faculty_override_grade BETWEEN 0 AND 10),
    -- override value, actor and time are all present or all absent
    CONSTRAINT ck_submission_reviews_override_together
        CHECK ((faculty_override_grade IS NULL) = (faculty_override_by_user_id IS NULL)
           AND (faculty_override_grade IS NULL) = (faculty_override_at IS NULL)),
    CONSTRAINT ck_submission_reviews_reason_needs_override
        CHECK (faculty_override_reason IS NULL OR faculty_override_grade IS NOT NULL),
    CONSTRAINT ck_submission_reviews_override_needs_base
        CHECK (faculty_override_grade IS NULL OR grade IS NOT NULL),
    CONSTRAINT ck_submission_reviews_published_needs_base
        CHECK (published_at IS NULL OR grade IS NOT NULL)
);

CREATE INDEX ix_submission_reviews_reviewer ON submission_reviews (reviewer_user_id);

-- -----------------------------------------------------------------------------
-- 8. proposals
-- Any role may create. proposal_status must match the existence of a term
-- paper; the service updates both in one transaction. reference_links: one
-- URL per line, validated by the service (https only, max 20); no DB check.
-- -----------------------------------------------------------------------------
CREATE TABLE proposals (
    proposal_id        BIGINT GENERATED ALWAYS AS IDENTITY,
    title              VARCHAR(300) NOT NULL,
    description        TEXT         NOT NULL,
    created_by_user_id BIGINT       NOT NULL,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ,
    proposal_status    VARCHAR(10)  NOT NULL DEFAULT 'available',
    reference_links    TEXT,
    CONSTRAINT pk_proposals PRIMARY KEY (proposal_id),
    CONSTRAINT fk_proposals_created_by
        FOREIGN KEY (created_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_proposals_status CHECK (proposal_status IN ('available', 'taken'))
);

CREATE INDEX ix_proposals_created_by ON proposals (created_by_user_id);

-- -----------------------------------------------------------------------------
-- 9. term_papers
-- One term paper per proposal (UNIQUE). A taken proposal cannot be deleted
-- (RESTRICT): delete the term paper first, then set the proposal back to
-- 'available' (service). github_repo_url holds any public link (name kept,
-- D4). R9: the service refuses edits after grading.
-- -----------------------------------------------------------------------------
CREATE TABLE term_papers (
    term_paper_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    proposal_id     BIGINT        NOT NULL,
    title           VARCHAR(300)  NOT NULL,
    description     TEXT,
    owner_user_id   BIGINT        NOT NULL,
    github_repo_url VARCHAR(2048) NOT NULL,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT pk_term_papers PRIMARY KEY (term_paper_id),
    CONSTRAINT uq_term_papers_proposal UNIQUE (proposal_id),
    CONSTRAINT fk_term_papers_proposal
        FOREIGN KEY (proposal_id) REFERENCES proposals (proposal_id) ON DELETE RESTRICT,
    CONSTRAINT fk_term_papers_owner
        FOREIGN KEY (owner_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_term_papers_url CHECK (github_repo_url ~* '^https?://')
);

CREATE INDEX ix_term_papers_owner ON term_papers (owner_user_id);

-- -----------------------------------------------------------------------------
-- 10. term_paper_collaborators
-- The owner must never appear here: cross-table rule, enforced by the service
-- (including any ownership transfer). Rows are never deleted by the app:
-- 'removed' = removed by owner, 'withdrawn' = collaborator left; rejoining
-- updates the same row.
-- -----------------------------------------------------------------------------
CREATE TABLE term_paper_collaborators (
    term_paper_collaborator_id BIGINT GENERATED ALWAYS AS IDENTITY,
    term_paper_id              BIGINT      NOT NULL,
    user_id                    BIGINT      NOT NULL,
    joined_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    collaborator_status        VARCHAR(10) NOT NULL DEFAULT 'active',   -- DEFAULT CHOICE
    CONSTRAINT pk_term_paper_collaborators PRIMARY KEY (term_paper_collaborator_id),
    CONSTRAINT uq_term_paper_collaborators_paper_user UNIQUE (term_paper_id, user_id),
    CONSTRAINT fk_term_paper_collaborators_term_paper
        FOREIGN KEY (term_paper_id) REFERENCES term_papers (term_paper_id) ON DELETE CASCADE,
    CONSTRAINT fk_term_paper_collaborators_user
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_term_paper_collaborators_status
        CHECK (collaborator_status IN ('active', 'removed', 'withdrawn'))
);

CREATE INDEX ix_term_paper_collaborators_user ON term_paper_collaborators (user_id);

-- -----------------------------------------------------------------------------
-- 11. collaboration_requests
-- App rules: the owner resolves requests; no request on own project or while
-- already an active collaborator; accepting creates/reactivates the membership
-- in the same transaction. Resolved requests stay as history; the requester may
-- delete only their own pending request.
-- -----------------------------------------------------------------------------
CREATE TABLE collaboration_requests (
    collaboration_request_id BIGINT GENERATED ALWAYS AS IDENTITY,
    term_paper_id            BIGINT        NOT NULL,
    requester_user_id        BIGINT        NOT NULL,
    request_message          VARCHAR(1000),
    request_status           VARCHAR(10)   NOT NULL DEFAULT 'pending',   -- DEFAULT CHOICE
    requested_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),
    reviewed_by_user_id      BIGINT,
    reviewed_at              TIMESTAMPTZ,
    CONSTRAINT pk_collaboration_requests PRIMARY KEY (collaboration_request_id),
    CONSTRAINT fk_collaboration_requests_term_paper
        FOREIGN KEY (term_paper_id) REFERENCES term_papers (term_paper_id) ON DELETE CASCADE,
    CONSTRAINT fk_collaboration_requests_requester
        FOREIGN KEY (requester_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_collaboration_requests_reviewer
        FOREIGN KEY (reviewed_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_collaboration_requests_status
        CHECK (request_status IN ('pending', 'accepted', 'rejected')),
    -- pending: no reviewer/time; accepted or rejected: both present
    CONSTRAINT ck_collaboration_requests_resolution
        CHECK ((request_status = 'pending'
                AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL)
            OR (request_status <> 'pending'
                AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL))
);

-- At most one pending request per user per term paper; resolved ones may repeat.
CREATE UNIQUE INDEX uq_collaboration_requests_pending
    ON collaboration_requests (term_paper_id, requester_user_id)
    WHERE request_status = 'pending';
CREATE INDEX ix_collaboration_requests_paper_status
    ON collaboration_requests (term_paper_id, request_status);
CREATE INDEX ix_collaboration_requests_requester
    ON collaboration_requests (requester_user_id);

-- -----------------------------------------------------------------------------
-- 12. term_paper_reviews  (same pattern and app rules as submission_reviews)
-- -----------------------------------------------------------------------------
CREATE TABLE term_paper_reviews (
    term_paper_review_id        BIGINT GENERATED ALWAYS AS IDENTITY,
    term_paper_id               BIGINT       NOT NULL,
    reviewer_user_id            BIGINT       NOT NULL,
    grade                       NUMERIC(4,2),
    feedback                    TEXT,
    reviewed_at                 TIMESTAMPTZ  NOT NULL DEFAULT now(),   -- DEFAULT CHOICE
    faculty_override_grade      NUMERIC(4,2),
    faculty_override_by_user_id BIGINT,
    faculty_override_at         TIMESTAMPTZ,
    faculty_override_reason     TEXT,
    objection_deadline          TIMESTAMPTZ,
    published_at                TIMESTAMPTZ,
    CONSTRAINT pk_term_paper_reviews PRIMARY KEY (term_paper_review_id),
    CONSTRAINT uq_term_paper_reviews_term_paper UNIQUE (term_paper_id),
    CONSTRAINT fk_term_paper_reviews_term_paper
        FOREIGN KEY (term_paper_id) REFERENCES term_papers (term_paper_id) ON DELETE CASCADE,
    CONSTRAINT fk_term_paper_reviews_reviewer
        FOREIGN KEY (reviewer_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_term_paper_reviews_override_by
        FOREIGN KEY (faculty_override_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_term_paper_reviews_grade
        CHECK (grade IS NULL OR grade BETWEEN 0 AND 10),
    CONSTRAINT ck_term_paper_reviews_override_grade
        CHECK (faculty_override_grade IS NULL OR faculty_override_grade BETWEEN 0 AND 10),
    CONSTRAINT ck_term_paper_reviews_override_together
        CHECK ((faculty_override_grade IS NULL) = (faculty_override_by_user_id IS NULL)
           AND (faculty_override_grade IS NULL) = (faculty_override_at IS NULL)),
    CONSTRAINT ck_term_paper_reviews_reason_needs_override
        CHECK (faculty_override_reason IS NULL OR faculty_override_grade IS NOT NULL),
    CONSTRAINT ck_term_paper_reviews_override_needs_base
        CHECK (faculty_override_grade IS NULL OR grade IS NOT NULL),
    CONSTRAINT ck_term_paper_reviews_published_needs_base
        CHECK (published_at IS NULL OR grade IS NOT NULL)
);

CREATE INDEX ix_term_paper_reviews_reviewer ON term_paper_reviews (reviewer_user_id);

-- -----------------------------------------------------------------------------
-- 13. proposal_reviews  (same pattern and app rules as submission_reviews)
-- -----------------------------------------------------------------------------
CREATE TABLE proposal_reviews (
    proposal_review_id          BIGINT GENERATED ALWAYS AS IDENTITY,
    proposal_id                 BIGINT       NOT NULL,
    reviewer_user_id            BIGINT       NOT NULL,
    grade                       NUMERIC(4,2),
    feedback                    TEXT,
    reviewed_at                 TIMESTAMPTZ  NOT NULL DEFAULT now(),   -- DEFAULT CHOICE
    faculty_override_grade      NUMERIC(4,2),
    faculty_override_by_user_id BIGINT,
    faculty_override_at         TIMESTAMPTZ,
    faculty_override_reason     TEXT,
    objection_deadline          TIMESTAMPTZ,
    published_at                TIMESTAMPTZ,
    CONSTRAINT pk_proposal_reviews PRIMARY KEY (proposal_review_id),
    CONSTRAINT uq_proposal_reviews_proposal UNIQUE (proposal_id),
    CONSTRAINT fk_proposal_reviews_proposal
        FOREIGN KEY (proposal_id) REFERENCES proposals (proposal_id) ON DELETE CASCADE,
    CONSTRAINT fk_proposal_reviews_reviewer
        FOREIGN KEY (reviewer_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_proposal_reviews_override_by
        FOREIGN KEY (faculty_override_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_proposal_reviews_grade
        CHECK (grade IS NULL OR grade BETWEEN 0 AND 10),
    CONSTRAINT ck_proposal_reviews_override_grade
        CHECK (faculty_override_grade IS NULL OR faculty_override_grade BETWEEN 0 AND 10),
    CONSTRAINT ck_proposal_reviews_override_together
        CHECK ((faculty_override_grade IS NULL) = (faculty_override_by_user_id IS NULL)
           AND (faculty_override_grade IS NULL) = (faculty_override_at IS NULL)),
    CONSTRAINT ck_proposal_reviews_reason_needs_override
        CHECK (faculty_override_reason IS NULL OR faculty_override_grade IS NOT NULL),
    CONSTRAINT ck_proposal_reviews_override_needs_base
        CHECK (faculty_override_grade IS NULL OR grade IS NOT NULL),
    CONSTRAINT ck_proposal_reviews_published_needs_base
        CHECK (published_at IS NULL OR grade IS NOT NULL)
);

CREATE INDEX ix_proposal_reviews_reviewer ON proposal_reviews (reviewer_user_id);

-- -----------------------------------------------------------------------------
-- 14. feedback
-- Exactly one target: a proposal XOR a term paper. App rules: any role may
-- write; the author edits or deletes only while ungraded (no base score);
-- instructors may delete ungraded feedback as moderation. Cascades from the
-- target (ungraded only, guarded by the service).
-- Table name is `feedback` (uncountable noun).
-- -----------------------------------------------------------------------------
CREATE TABLE feedback (
    feedback_id    BIGINT GENERATED ALWAYS AS IDENTITY,
    author_user_id BIGINT      NOT NULL,
    proposal_id    BIGINT,
    term_paper_id  BIGINT,
    content        TEXT        NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ,
    CONSTRAINT pk_feedback PRIMARY KEY (feedback_id),
    CONSTRAINT fk_feedback_author
        FOREIGN KEY (author_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_feedback_proposal
        FOREIGN KEY (proposal_id) REFERENCES proposals (proposal_id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_term_paper
        FOREIGN KEY (term_paper_id) REFERENCES term_papers (term_paper_id) ON DELETE CASCADE,
    CONSTRAINT ck_feedback_one_target
        CHECK ((proposal_id IS NOT NULL) <> (term_paper_id IS NOT NULL))
);

CREATE INDEX ix_feedback_proposal ON feedback (proposal_id, created_at);
CREATE INDEX ix_feedback_term_paper ON feedback (term_paper_id, created_at);
CREATE INDEX ix_feedback_author ON feedback (author_user_id);

-- -----------------------------------------------------------------------------
-- 15. feedback_reviews  (same pattern; columns are score / review_note /
--     faculty_override_score instead of grade / feedback / ..._grade)
-- -----------------------------------------------------------------------------
CREATE TABLE feedback_reviews (
    feedback_review_id          BIGINT GENERATED ALWAYS AS IDENTITY,
    feedback_id                 BIGINT       NOT NULL,
    reviewer_user_id            BIGINT       NOT NULL,
    score                       NUMERIC(4,2),
    review_note                 TEXT,
    reviewed_at                 TIMESTAMPTZ  NOT NULL DEFAULT now(),   -- DEFAULT CHOICE
    faculty_override_score      NUMERIC(4,2),
    faculty_override_by_user_id BIGINT,
    faculty_override_at         TIMESTAMPTZ,
    faculty_override_reason     TEXT,
    objection_deadline          TIMESTAMPTZ,
    published_at                TIMESTAMPTZ,
    CONSTRAINT pk_feedback_reviews PRIMARY KEY (feedback_review_id),
    CONSTRAINT uq_feedback_reviews_feedback UNIQUE (feedback_id),
    CONSTRAINT fk_feedback_reviews_feedback
        FOREIGN KEY (feedback_id) REFERENCES feedback (feedback_id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_reviews_reviewer
        FOREIGN KEY (reviewer_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_feedback_reviews_override_by
        FOREIGN KEY (faculty_override_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_feedback_reviews_score
        CHECK (score IS NULL OR score BETWEEN 0 AND 10),
    CONSTRAINT ck_feedback_reviews_override_score
        CHECK (faculty_override_score IS NULL OR faculty_override_score BETWEEN 0 AND 10),
    CONSTRAINT ck_feedback_reviews_override_together
        CHECK ((faculty_override_score IS NULL) = (faculty_override_by_user_id IS NULL)
           AND (faculty_override_score IS NULL) = (faculty_override_at IS NULL)),
    CONSTRAINT ck_feedback_reviews_reason_needs_override
        CHECK (faculty_override_reason IS NULL OR faculty_override_score IS NOT NULL),
    CONSTRAINT ck_feedback_reviews_override_needs_base
        CHECK (faculty_override_score IS NULL OR score IS NOT NULL),
    CONSTRAINT ck_feedback_reviews_published_needs_base
        CHECK (published_at IS NULL OR score IS NOT NULL)
);

CREATE INDEX ix_feedback_reviews_reviewer ON feedback_reviews (reviewer_user_id);

-- -----------------------------------------------------------------------------
-- 16. feedback_upvotes
-- Toggle off = DELETE the row, toggle on = INSERT. App rule: nobody may upvote
-- their own feedback (cross-table check).
-- -----------------------------------------------------------------------------
CREATE TABLE feedback_upvotes (
    feedback_upvote_id BIGINT GENERATED ALWAYS AS IDENTITY,
    feedback_id        BIGINT      NOT NULL,
    user_id            BIGINT      NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT pk_feedback_upvotes PRIMARY KEY (feedback_upvote_id),
    CONSTRAINT uq_feedback_upvotes_feedback_user UNIQUE (feedback_id, user_id),
    CONSTRAINT fk_feedback_upvotes_feedback
        FOREIGN KEY (feedback_id) REFERENCES feedback (feedback_id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_upvotes_user
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_feedback_upvotes_user ON feedback_upvotes (user_id);

-- -----------------------------------------------------------------------------
-- 17. graded_item_issues  (objections)
-- Exactly one target FK, matching issue_type. All target FKs are RESTRICT, so
-- a target that has an objection can never be deleted (17.3 rows 37-40).
-- App rules: only students raise issues, only on a published review, before
-- its objection_deadline, and only if eligible for the item (for a term paper:
-- owner or active collaborator); the student may delete only their own pending
-- issue; only the professor resolves.
-- -----------------------------------------------------------------------------
CREATE TABLE graded_item_issues (
    issue_id            BIGINT GENERATED ALWAYS AS IDENTITY,
    raised_by_user_id   BIGINT      NOT NULL,
    paper_submission_id BIGINT,
    proposal_id         BIGINT,
    term_paper_id       BIGINT,
    feedback_id         BIGINT,
    issue_type          VARCHAR(15) NOT NULL,
    issue_description   TEXT        NOT NULL,
    issue_status        VARCHAR(10) NOT NULL DEFAULT 'pending',
    raised_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_by_user_id BIGINT,
    resolved_at         TIMESTAMPTZ,
    resolution_note     TEXT,
    CONSTRAINT pk_graded_item_issues PRIMARY KEY (issue_id),
    CONSTRAINT fk_graded_item_issues_raised_by
        FOREIGN KEY (raised_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_graded_item_issues_submission
        FOREIGN KEY (paper_submission_id) REFERENCES paper_submissions (submission_id) ON DELETE RESTRICT,
    CONSTRAINT fk_graded_item_issues_proposal
        FOREIGN KEY (proposal_id) REFERENCES proposals (proposal_id) ON DELETE RESTRICT,
    CONSTRAINT fk_graded_item_issues_term_paper
        FOREIGN KEY (term_paper_id) REFERENCES term_papers (term_paper_id) ON DELETE RESTRICT,
    CONSTRAINT fk_graded_item_issues_feedback
        FOREIGN KEY (feedback_id) REFERENCES feedback (feedback_id) ON DELETE RESTRICT,
    CONSTRAINT fk_graded_item_issues_resolved_by
        FOREIGN KEY (resolved_by_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_graded_item_issues_type
        CHECK (issue_type IN ('submission', 'proposal', 'term_paper', 'feedback')),
    CONSTRAINT ck_graded_item_issues_status
        CHECK (issue_status IN ('pending', 'resolved')),
    -- exactly one target, and it must agree with issue_type
    CONSTRAINT ck_graded_item_issues_target CHECK (
           (issue_type = 'submission' AND paper_submission_id IS NOT NULL
                AND proposal_id IS NULL AND term_paper_id IS NULL AND feedback_id IS NULL)
        OR (issue_type = 'proposal' AND proposal_id IS NOT NULL
                AND paper_submission_id IS NULL AND term_paper_id IS NULL AND feedback_id IS NULL)
        OR (issue_type = 'term_paper' AND term_paper_id IS NOT NULL
                AND paper_submission_id IS NULL AND proposal_id IS NULL AND feedback_id IS NULL)
        OR (issue_type = 'feedback' AND feedback_id IS NOT NULL
                AND paper_submission_id IS NULL AND proposal_id IS NULL AND term_paper_id IS NULL)),
    -- pending: no resolution data; resolved: resolver and time required, note optional
    CONSTRAINT ck_graded_item_issues_resolution CHECK (
           (issue_status = 'pending'
                AND resolved_by_user_id IS NULL AND resolved_at IS NULL AND resolution_note IS NULL)
        OR (issue_status = 'resolved'
                AND resolved_by_user_id IS NOT NULL AND resolved_at IS NOT NULL))
);

-- At most one pending issue per student per target; resolved history may repeat.
CREATE UNIQUE INDEX uq_graded_item_issues_pending_submission
    ON graded_item_issues (raised_by_user_id, paper_submission_id)
    WHERE issue_status = 'pending' AND paper_submission_id IS NOT NULL;
CREATE UNIQUE INDEX uq_graded_item_issues_pending_proposal
    ON graded_item_issues (raised_by_user_id, proposal_id)
    WHERE issue_status = 'pending' AND proposal_id IS NOT NULL;
CREATE UNIQUE INDEX uq_graded_item_issues_pending_term_paper
    ON graded_item_issues (raised_by_user_id, term_paper_id)
    WHERE issue_status = 'pending' AND term_paper_id IS NOT NULL;
CREATE UNIQUE INDEX uq_graded_item_issues_pending_feedback
    ON graded_item_issues (raised_by_user_id, feedback_id)
    WHERE issue_status = 'pending' AND feedback_id IS NOT NULL;

CREATE INDEX ix_graded_item_issues_inbox ON graded_item_issues (issue_status, raised_at);
CREATE INDEX ix_graded_item_issues_raised_by ON graded_item_issues (raised_by_user_id);
CREATE INDEX ix_graded_item_issues_submission ON graded_item_issues (paper_submission_id)
    WHERE paper_submission_id IS NOT NULL;
CREATE INDEX ix_graded_item_issues_proposal ON graded_item_issues (proposal_id)
    WHERE proposal_id IS NOT NULL;
CREATE INDEX ix_graded_item_issues_term_paper ON graded_item_issues (term_paper_id)
    WHERE term_paper_id IS NOT NULL;
CREATE INDEX ix_graded_item_issues_feedback ON graded_item_issues (feedback_id)
    WHERE feedback_id IS NOT NULL;

-- -----------------------------------------------------------------------------
-- 18. audit_logs  (created empty; auditing is future work, 16 item 4)
-- Append-only. (entity_type, entity_id) is a logical reference, deliberately
-- NOT a foreign key, so history survives deletion of its target.
-- Deployment note (not done here, no roles are created): the application's DB
-- role should get INSERT and SELECT only on this table - no UPDATE, DELETE or
-- TRUNCATE; purges use a separate privileged role.
-- App rules: action_type / entity_type vocabularies are controlled by the app;
-- never store passwords, secrets or tokens in the JSON snapshots.
-- -----------------------------------------------------------------------------
CREATE TABLE audit_logs (
    audit_log_id    BIGINT GENERATED ALWAYS AS IDENTITY,
    actor_user_id   BIGINT       NOT NULL,
    actor_role      VARCHAR(10)  NOT NULL,                  -- role at the time of the action
    action_type     VARCHAR(50)  NOT NULL,
    entity_type     VARCHAR(50)  NOT NULL,
    entity_id       BIGINT       NOT NULL,
    previous_values JSONB,                                  -- NULL on creation
    new_values      JSONB,                                  -- NULL on deletion
    reason          TEXT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT pk_audit_logs PRIMARY KEY (audit_log_id),
    CONSTRAINT fk_audit_logs_actor
        FOREIGN KEY (actor_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT ck_audit_logs_actor_role CHECK (actor_role IN ('professor', 'TA', 'student')),
    CONSTRAINT ck_audit_logs_snapshot
        CHECK (previous_values IS NOT NULL OR new_values IS NOT NULL)
);

CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id, created_at, audit_log_id);
CREATE INDEX ix_audit_logs_actor ON audit_logs (actor_user_id, created_at);

COMMIT;
