-- Feature tests. Requires helpers.sql + seed.sql in the same transaction.
-- Every test runs in its own sub-block that is ALWAYS undone, so tests cannot affect one another.
--   t_ok   : the statement must succeed
--   t_err  : the statement must fail with the given SQLSTATE or constraint name
--   t_errc : same, but the failing check is DEFERRABLE, so it is forced "at commit"
--   t_okc  : must succeed AND pass the deferred checks at commit
--   t_true : the query must return TRUE
--   t     : full form with a setup list
-- Area names starting with 'GAP:' document rules the DB deliberately does NOT enforce
-- (they belong to the backend). There, "ok" means "the DB allows it, so backend must check".

CREATE FUNCTION pg_temp.t(a text, nm text, setup text[], final text, mode text, want text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE s text; c text; st text; m text; b boolean;
BEGIN
    BEGIN
        FOREACH s IN ARRAY setup LOOP EXECUTE s; END LOOP;
        IF mode = 'true' THEN EXECUTE final INTO b; ELSE EXECUTE final; END IF;
        IF mode IN ('err_commit', 'ok_commit') THEN EXECUTE 'SET CONSTRAINTS ALL IMMEDIATE'; END IF;
        st := 'OK';
        RAISE EXCEPTION 'undo' USING ERRCODE = 'XX998';
    EXCEPTION WHEN OTHERS THEN
        IF SQLSTATE <> 'XX998' THEN
            GET STACKED DIAGNOSTICS c = CONSTRAINT_NAME;
            st := SQLSTATE; m := SQLERRM;
        END IF;
    END;
    EXECUTE 'SET CONSTRAINTS ALL DEFERRED';
    IF mode IN ('ok', 'ok_commit') THEN
        PERFORM pg_temp.rec(a, nm, st = 'OK', CASE WHEN st = 'OK' THEN 'ok' ELSE 'unexpected error: ' || st || ' ' || left(m, 110) END);
    ELSIF mode = 'true' THEN
        PERFORM pg_temp.rec(a, nm, st = 'OK' AND coalesce(b, false),
            CASE WHEN st <> 'OK' THEN 'query error: ' || st || ' ' || left(m, 110) WHEN coalesce(b, false) THEN 'true' ELSE 'returned ' || coalesce(b::text, 'NULL') END);
    ELSE  -- err / err_commit
        IF st = 'OK' THEN PERFORM pg_temp.rec(a, nm, false, 'expected an error but it succeeded');
        ELSIF want IS NULL OR st = want OR c = want THEN PERFORM pg_temp.rec(a, nm, true, 'rejected: ' || st || ' ' || coalesce(c, left(m, 70)));
        ELSE PERFORM pg_temp.rec(a, nm, false, 'wrong error: ' || st || ' ' || coalesce(c, '') || ' / ' || left(m, 90));
        END IF;
    END IF;
END $$;

CREATE FUNCTION pg_temp.t_ok(a text, nm text, f text) RETURNS void LANGUAGE sql AS $$ SELECT pg_temp.t(a, nm, '{}', f, 'ok') $$;
CREATE FUNCTION pg_temp.t_okc(a text, nm text, f text) RETURNS void LANGUAGE sql AS $$ SELECT pg_temp.t(a, nm, '{}', f, 'ok_commit') $$;
CREATE FUNCTION pg_temp.t_err(a text, nm text, f text, want text) RETURNS void LANGUAGE sql AS $$ SELECT pg_temp.t(a, nm, '{}', f, 'err', want) $$;
CREATE FUNCTION pg_temp.t_errc(a text, nm text, f text, want text) RETURNS void LANGUAGE sql AS $$ SELECT pg_temp.t(a, nm, '{}', f, 'err_commit', want) $$;
CREATE FUNCTION pg_temp.t_true(a text, nm text, q text) RETURNS void LANGUAGE sql AS $$ SELECT pg_temp.t(a, nm, '{}', q, 'true') $$;

-- convenience: insert a paper with sensible defaults
CREATE FUNCTION pg_temp.ins_paper(ttl text, pos int, md text DEFAULT 'Applications', url text DEFAULT 'https://x.org/p',
                                  doi_ text DEFAULT NULL, yr int DEFAULT NULL, pdf text DEFAULT NULL) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE r bigint;
BEGIN
    INSERT INTO research_papers (title, paper_url, pdf_url, doi, publication_year, added_by_user_id, module_id, position, placed_by_user_id)
    VALUES (ttl, url, pdf, doi_, yr, pg_temp.uid('ta1@iiit.test'), pg_temp.mid(md), pos, pg_temp.uid('ta1@iiit.test'))
    RETURNING paper_id INTO r;
    RETURN r;
END $$;

-- =============================================================================
-- 1. USERS
-- =============================================================================
SELECT pg_temp.t_err('Users', 'duplicate email in same semester rejected',
  $q$INSERT INTO users (full_name,email,role,semester) VALUES ('X','s1@iiit.test','student','Monsoon2026')$q$, 'uq_users_email_semester');
SELECT pg_temp.t_err('Users', 'email uniqueness is case-insensitive',
  $q$INSERT INTO users (full_name,email,role,semester) VALUES ('X','S1@IIIT.TEST','student','Monsoon2026')$q$, 'uq_users_email_semester');
SELECT pg_temp.t_ok('Users', 'same email allowed in a different semester',
  $q$INSERT INTO users (full_name,email,role,semester) VALUES ('Student One','s1@iiit.test','student','Winter2027')$q$);
SELECT pg_temp.t_true('Users', 'professor exists in both semesters (seed, mixed-case email)',
  $q$SELECT count(*) = 2 FROM users WHERE lower(email)='prof@iiit.test' AND role='professor'$q$);
SELECT pg_temp.t_err('Users', 'invalid role rejected', $q$INSERT INTO users (full_name,email,role,semester) VALUES ('X','x1@iiit.test','admin','Monsoon2026')$q$, 'ck_users_role');
SELECT pg_temp.t_err('Users', 'role is case-sensitive (Student rejected)', $q$INSERT INTO users (full_name,email,role,semester) VALUES ('X','x2@iiit.test','Student','Monsoon2026')$q$, 'ck_users_role');
SELECT pg_temp.t_ok('Users', 'role TA accepted', $q$INSERT INTO users (full_name,email,role,semester) VALUES ('X','x3@iiit.test','TA','Monsoon2026')$q$);
SELECT pg_temp.t_err('Users', 'invalid GitHub username (spaces/symbol)', $q$INSERT INTO users (full_name,email,role,semester,github_username) VALUES ('X','x4@iiit.test','student','Monsoon2026','bad name!')$q$, 'ck_users_github_username');
SELECT pg_temp.t_err('Users', 'GitHub username cannot start with hyphen', $q$INSERT INTO users (full_name,email,role,semester,github_username) VALUES ('X','x5@iiit.test','student','Monsoon2026','-abc')$q$, 'ck_users_github_username');
SELECT pg_temp.t_err('Users', 'GitHub username longer than 39 chars rejected', $q$INSERT INTO users (full_name,email,role,semester,github_username) VALUES ('X','x6@iiit.test','student','Monsoon2026',repeat('a',40))$q$, '22001');
SELECT pg_temp.t_ok('Users', 'valid GitHub username with hyphen accepted', $q$INSERT INTO users (full_name,email,role,semester,github_username) VALUES ('X','x7@iiit.test','student','Monsoon2026','a-b-c')$q$);
SELECT pg_temp.t_err('Users', 'semester is mandatory', $q$INSERT INTO users (full_name,email,role) VALUES ('X','x8@iiit.test','student')$q$, '23502');
SELECT pg_temp.t_err('Users', 'full_name is mandatory (professor must supply TA name)', $q$INSERT INTO users (email,role,semester) VALUES ('x9@iiit.test','TA','Monsoon2026')$q$, '23502');
SELECT pg_temp.t_true('Users', 'defaults: is_active=true, created_at set, password_hash NULL',
  $q$WITH i AS (INSERT INTO users (full_name,email,role,semester) VALUES ('D','d@iiit.test','TA','Monsoon2026') RETURNING is_active, created_at, password_hash)
     SELECT is_active AND created_at IS NOT NULL AND password_hash IS NULL FROM i$q$);
SELECT pg_temp.t_true('Users', 'deactivating a user keeps their history (soft removal)',
  $q$WITH u AS (UPDATE users SET is_active=false WHERE user_id=pg_temp.uid('s2@iiit.test') RETURNING user_id)
     SELECT (SELECT count(*) FROM paper_submissions WHERE student_user_id=pg_temp.uid('s2@iiit.test')) = 1
        AND (SELECT count(*) FROM u) = 1$q$);
SELECT pg_temp.t_err('Users', 'hard delete of a user with papers is blocked (RESTRICT)', $q$DELETE FROM users WHERE user_id=pg_temp.uid('ta1@iiit.test')$q$, '23503');
SELECT pg_temp.t_err('Users', 'hard delete of a student with submissions is blocked', $q$DELETE FROM users WHERE user_id=pg_temp.uid('s1@iiit.test')$q$, '23503');
SELECT pg_temp.t_err('Users', 'hard delete of professor (override author) is blocked', $q$DELETE FROM users WHERE user_id=pg_temp.uid('prof@iiit.test')$q$, '23503');
SELECT pg_temp.t_err('Users', 'hard delete of a user who only appears as a requester is blocked',
  $q$DELETE FROM users WHERE user_id=pg_temp.uid('s6@iiit.test')$q$, '23503');
SELECT pg_temp.t('Users', 'a user with no activity can be deleted (no FK rows)',
  ARRAY[$q$INSERT INTO users (full_name,email,role,semester) VALUES ('Tmp','tmp@iiit.test','student','Monsoon2026')$q$],
  $q$DELETE FROM users WHERE email='tmp@iiit.test'$q$, 'ok');
SELECT pg_temp.t_true('Users', 'TA list query (role filter, active only) returns 2 TAs',
  $q$SELECT count(*) = 2 FROM users WHERE role='TA' AND is_active AND semester='Monsoon2026'$q$);
SELECT pg_temp.t_true('Users', 'login lookup: email + current semester resolves to exactly one row',
  $q$SELECT count(*) = 1 FROM users WHERE lower(email)=lower('PROF@iiit.test') AND semester='Winter2027'$q$);

-- =============================================================================
-- 2. MODULES AND RESEARCH PAPERS
-- =============================================================================
SELECT pg_temp.t_true('Modules', 'modules list in order',
  $q$SELECT string_agg(module_name, ',' ORDER BY module_order) = 'Foundations,Transformers,Applications' FROM course_modules$q$);
SELECT pg_temp.t_true('Papers', 'papers of a module in position order',
  $q$SELECT string_agg(title, '|' ORDER BY position) = 'Attention Is All You Need|BERT|GPT-3' FROM research_papers WHERE module_id=pg_temp.mid('Foundations')$q$);
SELECT pg_temp.t_err('Modules', 'module_order = 0 rejected', $q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Z',0,pg_temp.uid('ta1@iiit.test'))$q$, 'ck_course_modules_order');
SELECT pg_temp.t_err('Modules', 'negative module_order rejected', $q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Z',-1,pg_temp.uid('ta1@iiit.test'))$q$, 'ck_course_modules_order');
SELECT pg_temp.t_err('Modules', 'created_by_user_id is mandatory', $q$INSERT INTO course_modules (module_name,module_order) VALUES ('NoOwner',9)$q$, '23502');
SELECT pg_temp.t_err('Modules', 'unknown creator rejected', $q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Ghost',9,999999)$q$, '23503');
SELECT pg_temp.t_err('Modules', 'a user who created a module cannot be hard-deleted (RESTRICT)', $q$DELETE FROM users WHERE user_id=pg_temp.uid('ta2@iiit.test') OR user_id=(SELECT created_by_user_id FROM course_modules LIMIT 1)$q$, '23503');
SELECT pg_temp.t_true('Modules', 'modules of a semester are found through their creator (needed by the purge)',
  $q$SELECT count(*)=3 FROM course_modules m JOIN users u ON u.user_id=m.created_by_user_id WHERE u.semester='Monsoon2026'$q$);
SELECT pg_temp.t_true('Modules', 'ordering_locked defaults to false',
  $q$WITH i AS (INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Z',9,pg_temp.uid('ta1@iiit.test')) RETURNING ordering_locked) SELECT NOT ordering_locked FROM i$q$);
SELECT pg_temp.t_ok('Modules', 'duplicate module_order allowed by DB (service enforces per semester, 17.6)',
  $q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Dup',1,pg_temp.uid('ta1@iiit.test'))$q$);
SELECT pg_temp.t_err('Modules', 'module with papers cannot be deleted (RESTRICT)', $q$DELETE FROM course_modules WHERE module_id=pg_temp.mid('Foundations')$q$, 'fk_research_papers_module');
SELECT pg_temp.t('Modules', 'empty module can be deleted',
  ARRAY[$q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Empty',9,pg_temp.uid('ta1@iiit.test'))$q$], $q$DELETE FROM course_modules WHERE module_name='Empty'$q$, 'ok');
SELECT pg_temp.t_errc('Papers', 'duplicate (module, position) rejected at commit (deferrable unique)',
  $q$SELECT pg_temp.ins_paper('Clash', 1, 'Foundations')$q$, 'uq_research_papers_module_position');
SELECT pg_temp.t_okc('Papers', 'two papers can swap positions in one statement',
  $q$UPDATE research_papers SET position = CASE title WHEN 'Attention Is All You Need' THEN 2 WHEN 'BERT' THEN 1 END WHERE title IN ('Attention Is All You Need','BERT')$q$);
SELECT pg_temp.t('Papers', 'after a swap the new order is visible',
  ARRAY[$q$UPDATE research_papers SET position = CASE title WHEN 'Attention Is All You Need' THEN 2 WHEN 'BERT' THEN 1 END WHERE title IN ('Attention Is All You Need','BERT')$q$],
  $q$SELECT string_agg(title,'|' ORDER BY position) = 'BERT|Attention Is All You Need|GPT-3' FROM research_papers WHERE module_id=pg_temp.mid('Foundations')$q$, 'true');
SELECT pg_temp.t('Papers', 'delete a paper then renumber the rest in one transaction (no gaps)',
  ARRAY[$q$SELECT pg_temp.ins_paper('RA',4)$q$, $q$SELECT pg_temp.ins_paper('RB',5)$q$, $q$SELECT pg_temp.ins_paper('RC',6)$q$,
        $q$DELETE FROM research_papers WHERE title='RA'$q$,
        $q$UPDATE research_papers SET position=position-1 WHERE module_id=pg_temp.mid('Applications') AND position>4$q$,
        $q$SET CONSTRAINTS ALL IMMEDIATE$q$],
  $q$SELECT string_agg(position::text,',' ORDER BY position) = '1,2,3,4,5' FROM research_papers WHERE module_id=pg_temp.mid('Applications')$q$, 'true');
SELECT pg_temp.t('Papers', 'moving a paper keeps its paper_id, discussions and submissions',
  ARRAY[$q$UPDATE research_papers SET module_id=pg_temp.mid('Applications'), position=9, placed_by_user_id=pg_temp.uid('ta2@iiit.test'), placed_at=now() WHERE title='Attention Is All You Need'$q$],
  $q$SELECT (SELECT count(*) FROM discussions WHERE paper_id=pg_temp.pid('Attention Is All You Need'))=2
        AND (SELECT count(*) FROM paper_submissions WHERE paper_id=pg_temp.pid('Attention Is All You Need'))=3
        AND (SELECT module_id FROM research_papers WHERE title='Attention Is All You Need')=pg_temp.mid('Applications')$q$, 'true');
SELECT pg_temp.t_err('Papers', 'javascript: URL rejected', $q$SELECT pg_temp.ins_paper('J',20,'Applications','javascript:alert(1)')$q$, 'ck_research_papers_paper_url');
SELECT pg_temp.t_err('Papers', 'ftp:// URL rejected', $q$SELECT pg_temp.ins_paper('J',20,'Applications','ftp://x.org/a')$q$, 'ck_research_papers_paper_url');
SELECT pg_temp.t_ok('Papers', 'http:// and https:// URLs accepted', $q$SELECT pg_temp.ins_paper('H',20,'Applications','HTTP://x.org/a')$q$);
SELECT pg_temp.t_err('Papers', 'bad pdf_url rejected', $q$SELECT pg_temp.ins_paper('J',20,'Applications','https://x.org','10.1000/x',2020,'data:text/html,hi')$q$, 'ck_research_papers_pdf_url');
SELECT pg_temp.t_err('Papers', 'paper_url is mandatory', $q$INSERT INTO research_papers (title,added_by_user_id,module_id,position,placed_by_user_id) VALUES ('N',pg_temp.uid('ta1@iiit.test'),pg_temp.mid('Applications'),20,pg_temp.uid('ta1@iiit.test'))$q$, '23502');
SELECT pg_temp.t_err('Papers', 'position 0 rejected', $q$SELECT pg_temp.ins_paper('P0',0)$q$, 'ck_research_papers_position');
SELECT pg_temp.t_err('Papers', 'year 1800 rejected', $q$SELECT pg_temp.ins_paper('Y',20,'Applications','https://x.org',NULL,1800)$q$, 'ck_research_papers_year');
SELECT pg_temp.t_err('Papers', 'year 2101 rejected', $q$SELECT pg_temp.ins_paper('Y',20,'Applications','https://x.org',NULL,2101)$q$, 'ck_research_papers_year');
SELECT pg_temp.t_err('Papers', 'DOI with URL prefix rejected', $q$SELECT pg_temp.ins_paper('D',20,'Applications','https://x.org','https://doi.org/10.1000/x')$q$, 'ck_research_papers_doi');
SELECT pg_temp.t_err('Papers', 'malformed DOI rejected', $q$SELECT pg_temp.ins_paper('D',20,'Applications','https://x.org','doi:abc')$q$, 'ck_research_papers_doi');
SELECT pg_temp.t_ok('Papers', 'valid bare DOI accepted', $q$SELECT pg_temp.ins_paper('D',20,'Applications','https://x.org','10.1145/3292500.3330701')$q$);
SELECT pg_temp.t_ok('Papers', 'duplicate DOI allowed by DB (service enforces per semester, 17.6)',
  $q$SELECT pg_temp.ins_paper('DupDoi',20,'Applications','https://x.org','10.48550/arxiv.1706.03762')$q$);
SELECT pg_temp.t_true('Papers', 'DOI duplicate lookup uses the partial index query shape',
  $q$SELECT count(*) = 1 FROM research_papers WHERE doi='10.48550/arxiv.1706.03762'$q$);
SELECT pg_temp.t_true('Papers', 'submission window query: enabled and before deadline (open for Attention, closed for RAG)',
  $q$SELECT (SELECT submission_enabled AND (submission_deadline IS NULL OR submission_deadline>now()) FROM research_papers WHERE title='Attention Is All You Need')
        AND NOT (SELECT submission_enabled AND (submission_deadline IS NULL OR submission_deadline>now()) FROM research_papers WHERE title='RAG')$q$);
SELECT pg_temp.t_err('Papers', 'unknown added_by user rejected', $q$INSERT INTO research_papers (title,paper_url,added_by_user_id,module_id,position,placed_by_user_id) VALUES ('U','https://x.org',999999,pg_temp.mid('Applications'),20,pg_temp.uid('ta1@iiit.test'))$q$, '23503');

-- =============================================================================
-- 3. DISCUSSIONS AND COMMENTS
-- =============================================================================
SELECT pg_temp.t_true('Discussions', 'threaded comments: 3 levels via recursive query',
  $q$WITH RECURSIVE th AS (
        SELECT comment_id, 1 AS lvl FROM discussion_comments WHERE discussion_id=pg_temp.dsc('Scaling of multi-head attention') AND parent_comment_id IS NULL
        UNION ALL SELECT c.comment_id, th.lvl+1 FROM discussion_comments c JOIN th ON c.parent_comment_id=th.comment_id)
     SELECT max(lvl)=3 AND count(*)=4 FROM th$q$);
SELECT pg_temp.t_err('Discussions', 'reply whose parent is in another discussion rejected (composite FK)',
  $q$INSERT INTO discussion_comments (discussion_id,author_user_id,parent_comment_id,body) VALUES (pg_temp.dsc('Positional encodings'),pg_temp.uid('s1@iiit.test'),pg_temp.cmt('C1 quadratic in length'),'cross')$q$, 'fk_discussion_comments_parent');
SELECT pg_temp.t_err('Discussions', 'self-parenting rejected',
  $q$UPDATE discussion_comments SET parent_comment_id=comment_id WHERE body='C4 see the sparse variants'$q$, 'ck_discussion_comments_not_self_parent');
SELECT pg_temp.t_err('Discussions', 'reply to a non-existent parent rejected',
  $q$INSERT INTO discussion_comments (discussion_id,author_user_id,parent_comment_id,body) VALUES (pg_temp.dsc('Positional encodings'),pg_temp.uid('s1@iiit.test'),999999,'ghost')$q$, '23503');
SELECT pg_temp.t_err('Discussions', 'discussion title is mandatory', $q$INSERT INTO discussions (paper_id,author_user_id,body) VALUES (pg_temp.pid('BERT'),pg_temp.uid('s1@iiit.test'),'b')$q$, '23502');
SELECT pg_temp.t_err('Discussions', 'comment body is mandatory', $q$INSERT INTO discussion_comments (discussion_id,author_user_id,body) VALUES (pg_temp.dsc('Positional encodings'),pg_temp.uid('s1@iiit.test'),NULL)$q$, '23502');
SELECT pg_temp.t('Discussions', 'deleting a comment removes its whole reply subtree (CASCADE row 8)',
  ARRAY[$q$DELETE FROM discussion_comments WHERE body='C1 quadratic in length'$q$],
  $q$SELECT count(*) = 1 FROM discussion_comments WHERE discussion_id=pg_temp.dsc('Scaling of multi-head attention')$q$, 'true');
SELECT pg_temp.t('Discussions', 'deleting a discussion removes its comments (CASCADE row 6)',
  ARRAY[$q$DELETE FROM discussions WHERE title='Scaling of multi-head attention'$q$],
  $q$SELECT count(*) = 0 FROM discussion_comments WHERE body LIKE 'C_ %'$q$, 'true');
SELECT pg_temp.t_true('Discussions', 'updated_at NULL means never edited',
  $q$SELECT bool_and(updated_at IS NULL) FROM discussions$q$);

-- =============================================================================
-- 4. SUBMISSIONS
-- =============================================================================
SELECT pg_temp.t_err('Submissions', 'second submission by same student for same paper rejected',
  $q$INSERT INTO paper_submissions (paper_id,student_user_id,content) VALUES (pg_temp.pid('Attention Is All You Need'),pg_temp.uid('s1@iiit.test'),'again')$q$, 'uq_paper_submissions_paper_student');
SELECT pg_temp.t_ok('Submissions', 'same student may submit for a different paper',
  $q$INSERT INTO paper_submissions (paper_id,student_user_id,content) VALUES (pg_temp.pid('GPT-3'),pg_temp.uid('s1@iiit.test'),'ok')$q$);
SELECT pg_temp.t_err('Submissions', 'content is mandatory', $q$INSERT INTO paper_submissions (paper_id,student_user_id) VALUES (pg_temp.pid('GPT-3'),pg_temp.uid('s2@iiit.test'))$q$, '23502');
SELECT pg_temp.t_true('Submissions', 'edit in place sets updated_at (submitted_at unchanged)',
  $q$WITH u AS (UPDATE paper_submissions SET content='edited', updated_at=now() WHERE submission_id=pg_temp.sub('s4@iiit.test','BERT') RETURNING submitted_at, updated_at) SELECT updated_at >= submitted_at FROM u$q$);
SELECT pg_temp.t_err('Submissions', 'a submission that has an objection cannot be deleted (RESTRICT row 37)',
  $q$DELETE FROM paper_submissions WHERE submission_id=pg_temp.sub('s1@iiit.test','Attention Is All You Need')$q$, 'fk_graded_item_issues_submission');
SELECT pg_temp.t_err('Submissions', 'a paper with an objected submission cannot be deleted (chain blocked by RESTRICT)',
  $q$DELETE FROM research_papers WHERE title='Attention Is All You Need'$q$, 'fk_graded_item_issues_submission');

SELECT pg_temp.t('Cascade', 'delete paper cascades discussions, comments, ungraded submissions and empty reviews; audit row survives (rows 4,6,8,9,11)',
  ARRAY[$q$SELECT pg_temp.ins_paper('Cascade Paper', 30)$q$,
        $q$INSERT INTO discussions (paper_id,author_user_id,title,body) VALUES (pg_temp.pid('Cascade Paper'),pg_temp.uid('s1@iiit.test'),'CD','b')$q$,
        $q$INSERT INTO discussion_comments (discussion_id,author_user_id,body) VALUES (pg_temp.dsc('CD'),pg_temp.uid('s2@iiit.test'),'CC1')$q$,
        $q$INSERT INTO discussion_comments (discussion_id,author_user_id,parent_comment_id,body) VALUES (pg_temp.dsc('CD'),pg_temp.uid('s3@iiit.test'),pg_temp.cmt('CC1'),'CC2')$q$,
        $q$INSERT INTO paper_submissions (paper_id,student_user_id,content) VALUES (pg_temp.pid('Cascade Paper'),pg_temp.uid('s5@iiit.test'),'x')$q$,
        $q$INSERT INTO submission_reviews (submission_id,reviewer_user_id) VALUES (pg_temp.sub('s5@iiit.test','Cascade Paper'),pg_temp.uid('ta1@iiit.test'))$q$,
        $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values) VALUES (pg_temp.uid('ta1@iiit.test'),'TA','paper_deleted','research_paper',pg_temp.pid('Cascade Paper'),'{}')$q$,
        $q$DELETE FROM research_papers WHERE title='Cascade Paper'$q$],
  $q$SELECT (SELECT count(*) FROM discussions WHERE title='CD')=0
        AND (SELECT count(*) FROM discussion_comments WHERE body IN ('CC1','CC2'))=0
        AND (SELECT count(*) FROM paper_submissions WHERE content='x')=0
        AND (SELECT count(*) FROM audit_logs WHERE action_type='paper_deleted')=1$q$, 'true');

-- =============================================================================
-- 5. THE FOUR REVIEW TABLES (identical rules, tested for each)
-- =============================================================================
CREATE TEMP TABLE t_kind (tbl text, tcol text, g text, og text,
                          with_review text, without_review text, uq text, ck text);
INSERT INTO t_kind VALUES
 ('submission_reviews',  'submission_id', 'grade', 'faculty_override_grade',
    $$pg_temp.sub('s1@iiit.test','Attention Is All You Need')$$, $$pg_temp.sub('s4@iiit.test','BERT')$$,
    'uq_submission_reviews_submission', 'ck_submission_reviews'),
 ('proposal_reviews',    'proposal_id',   'grade', 'faculty_override_grade',
    $$pg_temp.prop('Efficient fine-tuning')$$, $$pg_temp.prop('Sparse attention')$$,
    'uq_proposal_reviews_proposal', 'ck_proposal_reviews'),
 ('term_paper_reviews',  'term_paper_id', 'grade', 'faculty_override_grade',
    $$pg_temp.tp('LoRA study')$$, $$pg_temp.tp('MM retrieval')$$,
    'uq_term_paper_reviews_term_paper', 'ck_term_paper_reviews'),
 ('feedback_reviews',    'feedback_id',   'score', 'faculty_override_score',
    $$pg_temp.fb('F1 good idea but narrow')$$, $$pg_temp.fb('F2 cite more work')$$,
    'uq_feedback_reviews_feedback', 'ck_feedback_reviews');

DO $do$
DECLARE k t_kind; a text; ins text; reviewer text := $$pg_temp.uid('ta1@iiit.test')$$; prof text := $$pg_temp.uid('prof@iiit.test')$$;
BEGIN
  FOR k IN SELECT * FROM t_kind LOOP
    a := 'Reviews: ' || k.tbl;
    ins := format('INSERT INTO %1$s (%2$s, reviewer_user_id, %3$s) VALUES (%4$s, %5$s, %%s)', k.tbl, k.tcol, k.g, k.without_review, reviewer);

    PERFORM pg_temp.t_ok(a, 'grade 0 is valid (zero is a grade, not missing)', format(ins, '0'));
    PERFORM pg_temp.t_ok(a, 'grade 10 is valid', format(ins, '10'));
    PERFORM pg_temp.t_ok(a, 'quarter-point grade 8.25 is valid', format(ins, '8.25'));
    PERFORM pg_temp.t_true(a, 'grade 8.25 is stored exactly (NUMERIC, no float error)',
        format($f$WITH i AS (%s RETURNING %s AS g) SELECT g = 8.25 FROM i$f$, format(ins,'8.25'), k.g));
    PERFORM pg_temp.t_err(a, 'grade 10.01 rejected', format(ins, '10.01'), k.ck || '_' || CASE WHEN k.g='score' THEN 'score' ELSE 'grade' END);
    PERFORM pg_temp.t_err(a, 'negative grade rejected', format(ins, '-0.5'), k.ck || '_' || CASE WHEN k.g='score' THEN 'score' ELSE 'grade' END);
    PERFORM pg_temp.t_err(a, 'grade 100 rejected (numeric overflow)', format(ins, '100'), '22003');
    PERFORM pg_temp.t_ok(a, 'review row with NULL grade (ungraded draft) allowed',
        format('INSERT INTO %s (%s, reviewer_user_id) VALUES (%s, %s)', k.tbl, k.tcol, k.without_review, reviewer));
    PERFORM pg_temp.t_err(a, 'second review row for the same target rejected (one shared review)',
        format('INSERT INTO %s (%s, reviewer_user_id, %s) VALUES (%s, %s, 5)', k.tbl, k.tcol, k.g, k.with_review, reviewer), k.uq);
    PERFORM pg_temp.t_err(a, 'reviewer is mandatory',
        format('INSERT INTO %s (%s, %s) VALUES (%s, 5)', k.tbl, k.tcol, k.g, k.without_review), '23502');
    PERFORM pg_temp.t_err(a, 'unknown reviewer rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, %s) VALUES (%s, 999999, 5)', k.tbl, k.tcol, k.g, k.without_review), '23503');
    PERFORM pg_temp.t_err(a, 'review for unknown target rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, %s) VALUES (999999, %s, 5)', k.tbl, k.tcol, k.g, reviewer), '23503');

    -- override rules
    PERFORM pg_temp.t_ok(a, 'faculty override with base grade, actor and time accepted',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, %s, faculty_override_by_user_id, faculty_override_at, faculty_override_reason) VALUES (%s, %s, 4, 7, %s, now(), %L)',
               k.tbl, k.tcol, k.g, k.og, k.without_review, reviewer, prof, 'regrade'));
    PERFORM pg_temp.t_err(a, 'override without a base grade rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, faculty_override_by_user_id, faculty_override_at) VALUES (%s, %s, 7, %s, now())',
               k.tbl, k.tcol, k.og, k.without_review, reviewer, prof), k.ck || '_override_needs_base');
    PERFORM pg_temp.t_err(a, 'override value without actor/time rejected (all-or-none)',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, %s) VALUES (%s, %s, 4, 7)', k.tbl, k.tcol, k.g, k.og, k.without_review, reviewer), k.ck || '_override_together');
    PERFORM pg_temp.t_err(a, 'override actor without value rejected (all-or-none)',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, faculty_override_by_user_id, faculty_override_at) VALUES (%s, %s, 4, %s, now())',
               k.tbl, k.tcol, k.g, k.without_review, reviewer, prof), k.ck || '_override_together');
    PERFORM pg_temp.t_err(a, 'override reason without an override rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, faculty_override_reason) VALUES (%s, %s, 4, %L)', k.tbl, k.tcol, k.g, k.without_review, reviewer, 'why'), k.ck || '_reason_needs_override');
    PERFORM pg_temp.t_err(a, 'override above 10 rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, %s, faculty_override_by_user_id, faculty_override_at) VALUES (%s, %s, 4, 11, %s, now())',
               k.tbl, k.tcol, k.g, k.og, k.without_review, reviewer, prof), k.ck || '_override_' || CASE WHEN k.g='score' THEN 'score' ELSE 'grade' END);
    PERFORM pg_temp.t_ok(a, 'override of 0 is valid (zero is an override, not missing)',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, %s, faculty_override_by_user_id, faculty_override_at) VALUES (%s, %s, 4, 0, %s, now())',
               k.tbl, k.tcol, k.g, k.og, k.without_review, reviewer, prof));

    -- publishing / objection window
    PERFORM pg_temp.t_err(a, 'publishing a review with no base grade rejected',
        format('INSERT INTO %s (%s, reviewer_user_id, published_at) VALUES (%s, %s, now())', k.tbl, k.tcol, k.without_review, reviewer), k.ck || '_published_needs_base');
    PERFORM pg_temp.t_ok(a, 'publish with grade and objection deadline accepted',
        format('INSERT INTO %s (%s, reviewer_user_id, %s, published_at, objection_deadline) VALUES (%s, %s, 6, now(), now() + interval %L)', k.tbl, k.tcol, k.g, k.without_review, reviewer, '3 days'));
    PERFORM pg_temp.t_err(a, 'cannot blank the base grade of a published review (CHECK violation)',
        format('UPDATE %s SET %s = NULL WHERE %s = %s', k.tbl, k.g, k.tcol, k.with_review), '23514');
    PERFORM pg_temp.t(a, 'a later TA edit keeps the faculty override (effective value stays the override)',
        ARRAY[format('UPDATE %1$s SET %2$s = 7, faculty_override_by_user_id = %3$s, faculty_override_at = now() WHERE %4$s = %5$s', k.tbl, k.og, prof, k.tcol, k.with_review)],
        format($f$WITH u AS (UPDATE %1$s SET %2$s = 1, reviewer_user_id = pg_temp.uid('ta2@iiit.test') WHERE %3$s = %4$s RETURNING %5$s o, %2$s g)
                 SELECT coalesce(o, g) = 7 AND g = 1 FROM u$f$, k.tbl, k.g, k.tcol, k.with_review, k.og), 'true');
  END LOOP;
END $do$;

-- concrete grade facts from the seed
SELECT pg_temp.t_true('Reviews: effective grade', 'effective = COALESCE(override, base): s1 8.25, s2 6, s3 7 (override), BERT row NULL',
  $q$SELECT (SELECT coalesce(r.faculty_override_grade, r.grade) FROM submission_reviews r WHERE submission_id=pg_temp.sub('s1@iiit.test','Attention Is All You Need'))=8.25
       AND (SELECT coalesce(r.faculty_override_grade, r.grade) FROM submission_reviews r WHERE submission_id=pg_temp.sub('s2@iiit.test','Attention Is All You Need'))=6
       AND (SELECT coalesce(r.faculty_override_grade, r.grade) FROM submission_reviews r WHERE submission_id=pg_temp.sub('s3@iiit.test','Attention Is All You Need'))=7
       AND (SELECT coalesce(r.faculty_override_grade, r.grade) FROM submission_reviews r WHERE submission_id=pg_temp.sub('s1@iiit.test','BERT')) IS NULL$q$);
SELECT pg_temp.t_true('Reviews: effective grade', 'term paper 8.5 (override), feedback F5 7 (override), F1 9, proposal 9',
  $q$SELECT (SELECT coalesce(faculty_override_grade,grade) FROM term_paper_reviews WHERE term_paper_id=pg_temp.tp('LoRA study'))=8.5
       AND (SELECT coalesce(faculty_override_score,score) FROM feedback_reviews WHERE feedback_id=pg_temp.fb('F5 thoughts'))=7
       AND (SELECT coalesce(faculty_override_score,score) FROM feedback_reviews WHERE feedback_id=pg_temp.fb('F1 good idea but narrow'))=9
       AND (SELECT coalesce(faculty_override_grade,grade) FROM proposal_reviews WHERE proposal_id=pg_temp.prop('Efficient fine-tuning'))=9$q$);
SELECT pg_temp.t_true('Reviews: visibility', 'student-facing query hides unpublished grades (s2 sees none, s1 sees 1)',
  $q$SELECT (SELECT count(*) FROM submission_reviews r JOIN paper_submissions ps USING (submission_id)
               WHERE ps.student_user_id=pg_temp.uid('s2@iiit.test') AND r.published_at IS NOT NULL)=0
       AND (SELECT count(*) FROM submission_reviews r JOIN paper_submissions ps USING (submission_id)
               WHERE ps.student_user_id=pg_temp.uid('s1@iiit.test') AND r.published_at IS NOT NULL)=1$q$);
SELECT pg_temp.t_true('Reviews: visibility', 'staff query sees drafts too (3 submission reviews for Attention paper)',
  $q$SELECT count(*)=3 FROM submission_reviews r JOIN paper_submissions ps USING (submission_id) WHERE ps.paper_id=pg_temp.pid('Attention Is All You Need')$q$);
SELECT pg_temp.t_true('Reviews: grading queue', 'ungraded items for BERT = 2 (NULL-grade row + no row at all)',
  $q$SELECT count(*)=2 FROM paper_submissions ps LEFT JOIN submission_reviews r USING (submission_id)
       WHERE ps.paper_id=pg_temp.pid('BERT') AND coalesce(r.faculty_override_grade, r.grade) IS NULL$q$);
SELECT pg_temp.t('Reviews: upsert', 'TA grading upsert on the unique target keeps ONE row and replaces reviewer/time',
  ARRAY[$q$INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade) VALUES (pg_temp.sub('s2@iiit.test','Attention Is All You Need'),pg_temp.uid('ta2@iiit.test'),9)
           ON CONFLICT (submission_id) DO UPDATE SET grade=EXCLUDED.grade, reviewer_user_id=EXCLUDED.reviewer_user_id, reviewed_at=now()$q$],
  $q$SELECT count(*)=1 AND max(grade)=9 AND max(reviewer_user_id)=pg_temp.uid('ta2@iiit.test') FROM submission_reviews WHERE submission_id=pg_temp.sub('s2@iiit.test','Attention Is All You Need')$q$, 'true');
SELECT pg_temp.t_ok('Reviews: publish', 'TA can publish a draft with a grade (set published_at + deadline)',
  $q$UPDATE submission_reviews SET published_at=now(), objection_deadline=now()+interval '3 days' WHERE submission_id=pg_temp.sub('s2@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_ok('Reviews: deadline', 'objection deadline can be extended',
  $q$UPDATE submission_reviews SET objection_deadline=objection_deadline+interval '2 days' WHERE submission_id=pg_temp.sub('s1@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_true('Reviews: objection window', 'open window query: published + deadline in future + numeric effective grade = 2 reviews',
  $q$SELECT count(*)=2 FROM submission_reviews WHERE published_at IS NOT NULL AND objection_deadline>now() AND coalesce(faculty_override_grade,grade) IS NOT NULL$q$);
-- =============================================================================
-- 6. PROPOSALS, TERM PAPERS, COLLABORATION
-- =============================================================================
SELECT pg_temp.t_true('Proposals', 'default status is available',
  $q$WITH i AS (INSERT INTO proposals (title,description,created_by_user_id) VALUES ('NP','d',pg_temp.uid('s1@iiit.test')) RETURNING proposal_status) SELECT proposal_status='available' FROM i$q$);
SELECT pg_temp.t_err('Proposals', 'invalid status rejected', $q$INSERT INTO proposals (title,description,created_by_user_id,proposal_status) VALUES ('NP','d',pg_temp.uid('s1@iiit.test'),'closed')$q$, 'ck_proposals_status');
SELECT pg_temp.t_err('Proposals', 'description is mandatory', $q$INSERT INTO proposals (title,created_by_user_id) VALUES ('NP',pg_temp.uid('s1@iiit.test'))$q$, '23502');
SELECT pg_temp.t_ok('Proposals', 'reference_links stores multiple URLs as text; NULL allowed',
  $q$INSERT INTO proposals (title,description,created_by_user_id,reference_links) VALUES ('NP2','d',pg_temp.uid('s1@iiit.test'),E'https://a.org\nhttps://b.org')$q$);
SELECT pg_temp.t_true('Proposals', 'available/taken filter: 2 available, 2 taken',
  $q$SELECT count(*) FILTER (WHERE proposal_status='available')=2 AND count(*) FILTER (WHERE proposal_status='taken')=2 FROM proposals$q$);
SELECT pg_temp.t_true('Proposals', 'consistency query: taken proposals without a term paper = 0 (backend can run this as a check)',
  $q$SELECT count(*)=0 FROM proposals p WHERE proposal_status='taken' AND NOT EXISTS (SELECT 1 FROM term_papers t WHERE t.proposal_id=p.proposal_id)$q$);
SELECT pg_temp.t_err('Term papers', 'second term paper for the same proposal rejected',
  $q$INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (pg_temp.prop('Efficient fine-tuning'),'Second',pg_temp.uid('s2@iiit.test'),'https://github.com/x/y')$q$, 'uq_term_papers_proposal');
SELECT pg_temp.t_err('Term papers', 'term paper for unknown proposal rejected',
  $q$INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (999999,'T',pg_temp.uid('s2@iiit.test'),'https://github.com/x/y')$q$, '23503');
SELECT pg_temp.t_err('Term papers', 'non-http link rejected', $q$INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (pg_temp.prop('Sparse attention'),'T',pg_temp.uid('s2@iiit.test'),'git@github.com:x/y.git')$q$, 'ck_term_papers_url');
SELECT pg_temp.t('Term papers', 'creating a term paper + marking proposal taken in one transaction works',
  ARRAY[$q$INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (pg_temp.prop('Sparse attention'),'SA paper',pg_temp.uid('s2@iiit.test'),'https://drive.example.org/file/1')$q$,
        $q$UPDATE proposals SET proposal_status='taken' WHERE title='Sparse attention'$q$],
  $q$SELECT proposal_status='taken' FROM proposals WHERE title='Sparse attention'$q$, 'true');
SELECT pg_temp.t_err('Term papers', 'taken proposal cannot be deleted (RESTRICT row 15)',
  $q$DELETE FROM proposals WHERE title='Efficient fine-tuning'$q$, 'fk_term_papers_proposal');
SELECT pg_temp.t_err('Term papers', 'term paper with an objection cannot be deleted (RESTRICT row 39)',
  $q$DELETE FROM term_papers WHERE title='LoRA study'$q$, 'fk_graded_item_issues_term_paper');

SELECT pg_temp.t('Cascade', 'delete term paper cascades collaborators, requests, review, ungraded feedback, its review and votes; proposal can be released (rows 17,19,22,30,31,34)',
  ARRAY[$q$INSERT INTO proposals (title,description,created_by_user_id,proposal_status) VALUES ('CP','d',pg_temp.uid('s5@iiit.test'),'taken')$q$,
        $q$INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (pg_temp.prop('CP'),'CTP',pg_temp.uid('s6@iiit.test'),'https://github.com/a/b')$q$,
        $q$INSERT INTO term_paper_collaborators (term_paper_id,user_id) VALUES (pg_temp.tp('CTP'),pg_temp.uid('s1@iiit.test'))$q$,
        $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('CTP'),pg_temp.uid('s2@iiit.test'))$q$,
        $q$INSERT INTO term_paper_reviews (term_paper_id,reviewer_user_id) VALUES (pg_temp.tp('CTP'),pg_temp.uid('ta1@iiit.test'))$q$,
        $q$INSERT INTO feedback (author_user_id,term_paper_id,content) VALUES (pg_temp.uid('s2@iiit.test'),pg_temp.tp('CTP'),'CFB')$q$,
        $q$INSERT INTO feedback_reviews (feedback_id,reviewer_user_id) VALUES (pg_temp.fb('CFB'),pg_temp.uid('ta1@iiit.test'))$q$,
        $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('CFB'),pg_temp.uid('s3@iiit.test'))$q$,
        $q$DELETE FROM term_papers WHERE title='CTP'$q$,
        $q$UPDATE proposals SET proposal_status='available' WHERE title='CP'$q$],
  $q$SELECT (SELECT count(*) FROM term_paper_collaborators WHERE term_paper_id IS NOT NULL AND user_id=pg_temp.uid('s1@iiit.test') AND term_paper_id NOT IN (SELECT term_paper_id FROM term_papers))=0
        AND (SELECT count(*) FROM feedback WHERE content='CFB')=0
        AND (SELECT count(*) FROM term_paper_reviews WHERE term_paper_id NOT IN (SELECT term_paper_id FROM term_papers))=0
        AND (SELECT count(*) FROM collaboration_requests WHERE term_paper_id NOT IN (SELECT term_paper_id FROM term_papers))=0
        AND (SELECT count(*) FROM feedback_reviews WHERE feedback_id NOT IN (SELECT feedback_id FROM feedback))=0
        AND (SELECT count(*) FROM feedback_upvotes WHERE feedback_id NOT IN (SELECT feedback_id FROM feedback))=0
        AND (SELECT proposal_status FROM proposals WHERE title='CP')='available'$q$, 'true');
SELECT pg_temp.t('Cascade', 'delete proposal cascades its proposal review, ungraded feedback, feedback review and votes (rows 25,29,31,34)',
  ARRAY[$q$INSERT INTO proposals (title,description,created_by_user_id) VALUES ('CP2','d',pg_temp.uid('s5@iiit.test'))$q$,
        $q$INSERT INTO proposal_reviews (proposal_id,reviewer_user_id) VALUES (pg_temp.prop('CP2'),pg_temp.uid('ta1@iiit.test'))$q$,
        $q$INSERT INTO feedback (author_user_id,proposal_id,content) VALUES (pg_temp.uid('s2@iiit.test'),pg_temp.prop('CP2'),'CFB2')$q$,
        $q$INSERT INTO feedback_reviews (feedback_id,reviewer_user_id) VALUES (pg_temp.fb('CFB2'),pg_temp.uid('ta1@iiit.test'))$q$,
        $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('CFB2'),pg_temp.uid('s3@iiit.test'))$q$,
        $q$DELETE FROM proposals WHERE title='CP2'$q$],
  $q$SELECT (SELECT count(*) FROM feedback WHERE content='CFB2')=0
        AND (SELECT count(*) FROM proposal_reviews WHERE proposal_id NOT IN (SELECT proposal_id FROM proposals))=0
        AND (SELECT count(*) FROM feedback_reviews WHERE feedback_id NOT IN (SELECT feedback_id FROM feedback))=0$q$, 'true');
SELECT pg_temp.t('Term papers', 'proposal with an objection cannot be deleted (RESTRICT row 38)',
  ARRAY[$q$INSERT INTO proposals (title,description,created_by_user_id) VALUES ('IP','d',pg_temp.uid('s5@iiit.test'))$q$,
        $q$INSERT INTO proposal_reviews (proposal_id,reviewer_user_id,grade,published_at,objection_deadline) VALUES (pg_temp.prop('IP'),pg_temp.uid('ta1@iiit.test'),5,now(),now()+interval '1 day')$q$,
        $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s5@iiit.test'),pg_temp.prop('IP'),'proposal','obj')$q$],
  $q$DELETE FROM proposals WHERE title='IP'$q$, 'err', 'fk_graded_item_issues_proposal');

-- collaboration
SELECT pg_temp.t_err('Collaboration', 'duplicate pending request by same user for same paper rejected',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s5@iiit.test'))$q$, 'uq_collaboration_requests_pending');
SELECT pg_temp.t_ok('Collaboration', 'new pending request allowed after an earlier one was resolved (s6 was accepted)',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s6@iiit.test'))$q$);
SELECT pg_temp.t_ok('Collaboration', 'different users may each have a pending request',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s4@iiit.test'))$q$);
SELECT pg_temp.t_true('Collaboration', 'request history kept: s3 has one rejected and one pending request',
  $q$SELECT count(*) FILTER (WHERE request_status='rejected')=1 AND count(*) FILTER (WHERE request_status='pending')=1 FROM collaboration_requests WHERE requester_user_id=pg_temp.uid('s3@iiit.test')$q$);
SELECT pg_temp.t_err('Collaboration', 'pending request with a reviewer rejected',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id,reviewed_by_user_id,reviewed_at) VALUES (pg_temp.tp('MM retrieval'),pg_temp.uid('s4@iiit.test'),pg_temp.uid('prof@iiit.test'),now())$q$, 'ck_collaboration_requests_resolution');
SELECT pg_temp.t_err('Collaboration', 'accepted request without reviewer/time rejected',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id,request_status) VALUES (pg_temp.tp('MM retrieval'),pg_temp.uid('s4@iiit.test'),'accepted')$q$, 'ck_collaboration_requests_resolution');
SELECT pg_temp.t_err('Collaboration', 'invalid request status rejected',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id,request_status,reviewed_by_user_id,reviewed_at) VALUES (pg_temp.tp('MM retrieval'),pg_temp.uid('s4@iiit.test'),'maybe',pg_temp.uid('prof@iiit.test'),now())$q$, 'ck_collaboration_requests_status');
SELECT pg_temp.t_ok('Collaboration', 'owner resolves a pending request (accept) and membership is created in one transaction',
  $q$WITH r AS (UPDATE collaboration_requests SET request_status='accepted', reviewed_by_user_id=pg_temp.uid('s1@iiit.test'), reviewed_at=now()
                 WHERE requester_user_id=pg_temp.uid('s5@iiit.test') AND request_status='pending' RETURNING term_paper_id, requester_user_id)
     INSERT INTO term_paper_collaborators (term_paper_id,user_id) SELECT term_paper_id, requester_user_id FROM r$q$);
SELECT pg_temp.t_err('Collaboration', 'resolving a request without reviewer rejected',
  $q$UPDATE collaboration_requests SET request_status='accepted' WHERE requester_user_id=pg_temp.uid('s5@iiit.test') AND request_status='pending'$q$, 'ck_collaboration_requests_resolution');
SELECT pg_temp.t_ok('Collaboration', 'requester may cancel (delete) own pending request',
  $q$DELETE FROM collaboration_requests WHERE requester_user_id=pg_temp.uid('s5@iiit.test') AND request_status='pending'$q$);
SELECT pg_temp.t_err('Collaboration', 'duplicate membership row rejected',
  $q$INSERT INTO term_paper_collaborators (term_paper_id,user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s2@iiit.test'))$q$, 'uq_term_paper_collaborators_paper_user');
SELECT pg_temp.t_err('Collaboration', 'invalid collaborator status rejected',
  $q$INSERT INTO term_paper_collaborators (term_paper_id,user_id,collaborator_status) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s5@iiit.test'),'banned')$q$, 'ck_term_paper_collaborators_status');
SELECT pg_temp.t_ok('Collaboration', 'rejoin = update the existing removed row back to active',
  $q$UPDATE term_paper_collaborators SET collaborator_status='active', joined_at=now() WHERE term_paper_id=pg_temp.tp('LoRA study') AND user_id=pg_temp.uid('s3@iiit.test')$q$);
SELECT pg_temp.t_true('Collaboration', 'default collaborator status is active; active members of LoRA study = 1',
  $q$SELECT count(*)=1 FROM term_paper_collaborators WHERE term_paper_id=pg_temp.tp('LoRA study') AND collaborator_status='active'$q$);
SELECT pg_temp.t_true('Collaboration', 'owner-or-active-collaborator test used for objections (s2 yes, s3 removed no, s5 no)',
  $q$SELECT (SELECT bool_or(true) FROM term_paper_collaborators WHERE term_paper_id=pg_temp.tp('LoRA study') AND user_id=pg_temp.uid('s2@iiit.test') AND collaborator_status='active')
      AND NOT EXISTS (SELECT 1 FROM term_paper_collaborators WHERE term_paper_id=pg_temp.tp('LoRA study') AND user_id=pg_temp.uid('s3@iiit.test') AND collaborator_status='active')
      AND NOT EXISTS (SELECT 1 FROM term_paper_collaborators WHERE term_paper_id=pg_temp.tp('LoRA study') AND user_id=pg_temp.uid('s5@iiit.test'))$q$);

-- =============================================================================
-- 7. FEEDBACK AND UPVOTES
-- =============================================================================
SELECT pg_temp.t_err('Feedback', 'feedback with both targets rejected',
  $q$INSERT INTO feedback (author_user_id,proposal_id,term_paper_id,content) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Sparse attention'),pg_temp.tp('LoRA study'),'x')$q$, 'ck_feedback_one_target');
SELECT pg_temp.t_err('Feedback', 'feedback with no target rejected',
  $q$INSERT INTO feedback (author_user_id,content) VALUES (pg_temp.uid('s1@iiit.test'),'x')$q$, 'ck_feedback_one_target');
SELECT pg_temp.t_ok('Feedback', 'feedback on a proposal accepted',
  $q$INSERT INTO feedback (author_user_id,proposal_id,content) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Sparse attention'),'p')$q$);
SELECT pg_temp.t_ok('Feedback', 'feedback on a term paper accepted',
  $q$INSERT INTO feedback (author_user_id,term_paper_id,content) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.tp('LoRA study'),'t')$q$);
SELECT pg_temp.t_err('Feedback', 'content is mandatory', $q$INSERT INTO feedback (author_user_id,proposal_id) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Sparse attention'))$q$, '23502');
SELECT pg_temp.t_err('Votes', 'duplicate upvote rejected',
  $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('F1 good idea but narrow'),pg_temp.uid('s3@iiit.test'))$q$, 'uq_feedback_upvotes_feedback_user');
SELECT pg_temp.t('Votes', 'vote toggle: remove then add again works',
  ARRAY[$q$DELETE FROM feedback_upvotes WHERE feedback_id=pg_temp.fb('F1 good idea but narrow') AND user_id=pg_temp.uid('s3@iiit.test')$q$,
        $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('F1 good idea but narrow'),pg_temp.uid('s3@iiit.test'))$q$],
  $q$SELECT count(*)=4 FROM feedback_upvotes WHERE feedback_id=pg_temp.fb('F1 good idea but narrow')$q$, 'true');
SELECT pg_temp.t_err('Votes', 'upvote on non-existent feedback rejected', $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (999999,pg_temp.uid('s3@iiit.test'))$q$, '23503');
SELECT pg_temp.t_true('Votes', 'vote count and public voter roles derive from rows (4 votes: student, student, TA, professor)',
  $q$SELECT count(*)=4 AND count(*) FILTER (WHERE u.role='student')=2 AND count(*) FILTER (WHERE u.role='TA')=1 AND count(*) FILTER (WHERE u.role='professor')=1
       FROM feedback_upvotes v JOIN users u ON u.user_id=v.user_id WHERE v.feedback_id=pg_temp.fb('F1 good idea but narrow')$q$);
SELECT pg_temp.t_true('Feedback', 'feedback page query: list for a proposal with author role, vote count and effective score',
  $q$SELECT count(*)=3 AND max(votes)=4 AND max(eff) = 9
       FROM (SELECT f.feedback_id, u.role, (SELECT count(*) FROM feedback_upvotes v WHERE v.feedback_id=f.feedback_id) AS votes,
                    coalesce(r.faculty_override_score, r.score) AS eff
               FROM feedback f JOIN users u ON u.user_id=f.author_user_id LEFT JOIN feedback_reviews r ON r.feedback_id=f.feedback_id
              WHERE f.proposal_id=pg_temp.prop('Efficient fine-tuning') ORDER BY f.created_at) q$q$);
SELECT pg_temp.t('Cascade', 'deleting ungraded feedback removes its votes and empty review (rows 31,34)',
  ARRAY[$q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('F4 ungraded comment'),pg_temp.uid('s1@iiit.test'))$q$,
        $q$DELETE FROM feedback WHERE content='F4 ungraded comment'$q$],
  $q$SELECT count(*)=0 FROM feedback_upvotes WHERE feedback_id NOT IN (SELECT feedback_id FROM feedback)$q$, 'true');
SELECT pg_temp.t_err('Feedback', 'feedback with an objection cannot be deleted (RESTRICT row 40)',
  $q$DELETE FROM feedback WHERE content='F5 thoughts'$q$, 'fk_graded_item_issues_feedback');

-- =============================================================================
-- 8. OBJECTIONS (graded_item_issues)
-- =============================================================================
SELECT pg_temp.t_err('Objections', 'issue with no target rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),'submission','x')$q$, 'ck_graded_item_issues_target');
SELECT pg_temp.t_err('Objections', 'issue with two targets rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.sub('s1@iiit.test','BERT'),pg_temp.prop('Sparse attention'),'submission','x')$q$, 'ck_graded_item_issues_target');
SELECT pg_temp.t_err('Objections', 'issue_type that disagrees with the populated target rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'feedback','x')$q$, 'ck_graded_item_issues_target');
SELECT pg_temp.t_err('Objections', 'unknown issue_type rejected (CHECK violation)',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'other','x')$q$, '23514');
SELECT pg_temp.t_err('Objections', 'unknown issue_status (e.g. withdrawn) rejected (CHECK violation)',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description,issue_status) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal','x','withdrawn')$q$, '23514');
SELECT pg_temp.t_err('Objections', 'description is mandatory',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal')$q$, '23502');
SELECT pg_temp.t_err('Objections', 'pending issue carrying a resolver rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description,resolved_by_user_id) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal','x',pg_temp.uid('prof@iiit.test'))$q$, 'ck_graded_item_issues_resolution');
SELECT pg_temp.t_err('Objections', 'pending issue carrying a resolution note rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description,resolution_note) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal','x','n')$q$, 'ck_graded_item_issues_resolution');
SELECT pg_temp.t_err('Objections', 'resolved issue without resolver/time rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description,issue_status) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal','x','resolved')$q$, 'ck_graded_item_issues_resolution');
SELECT pg_temp.t_ok('Objections', 'resolved issue with resolver+time and no note accepted',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description,issue_status,resolved_by_user_id,resolved_at) VALUES (pg_temp.uid('s4@iiit.test'),pg_temp.prop('Sparse attention'),'proposal','x','resolved',pg_temp.uid('prof@iiit.test'),now())$q$);
-- one pending per student per target, for each of the four target kinds
SELECT pg_temp.t_err('Objections', 'duplicate pending on a submission rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.sub('s1@iiit.test','Attention Is All You Need'),'submission','dup')$q$, 'uq_graded_item_issues_pending_submission');
SELECT pg_temp.t_err('Objections', 'duplicate pending on a proposal rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Efficient fine-tuning'),'proposal','dup')$q$, 'uq_graded_item_issues_pending_proposal');
SELECT pg_temp.t_err('Objections', 'duplicate pending on a term paper rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,term_paper_id,issue_type,issue_description) VALUES (pg_temp.uid('s2@iiit.test'),pg_temp.tp('LoRA study'),'term_paper','dup')$q$, 'uq_graded_item_issues_pending_term_paper');
SELECT pg_temp.t_err('Objections', 'duplicate pending on feedback rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,feedback_id,issue_type,issue_description) VALUES (pg_temp.uid('s5@iiit.test'),pg_temp.fb('F5 thoughts'),'feedback','dup')$q$, 'uq_graded_item_issues_pending_feedback');
SELECT pg_temp.t_true('Objections', 'resolved history may repeat: s3 has 1 resolved + 1 pending on the same submission',
  $q$SELECT count(*)=2 AND count(*) FILTER (WHERE issue_status='pending')=1 FROM graded_item_issues WHERE raised_by_user_id=pg_temp.uid('s3@iiit.test') AND paper_submission_id=pg_temp.sub('s3@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_ok('Objections', 'different students may each have a pending issue on the same target (term paper: collaborator s3 after rejoin)',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,term_paper_id,issue_type,issue_description) VALUES (pg_temp.uid('s3@iiit.test'),pg_temp.tp('LoRA study'),'term_paper','mine too')$q$);
SELECT pg_temp.t('Objections', 'faculty resolves, then the student may raise a new pending issue',
  ARRAY[$q$UPDATE graded_item_issues SET issue_status='resolved', resolved_by_user_id=pg_temp.uid('prof@iiit.test'), resolved_at=now(), resolution_note='kept grade' WHERE raised_by_user_id=pg_temp.uid('s1@iiit.test') AND proposal_id=pg_temp.prop('Efficient fine-tuning')$q$],
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Efficient fine-tuning'),'proposal','new round')$q$, 'ok');
SELECT pg_temp.t('Objections', 'student deletes own pending issue; the slot is released and can be reused',
  ARRAY[$q$DELETE FROM graded_item_issues WHERE raised_by_user_id=pg_temp.uid('s1@iiit.test') AND proposal_id=pg_temp.prop('Efficient fine-tuning') AND issue_status='pending'$q$],
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),pg_temp.prop('Efficient fine-tuning'),'proposal','again')$q$, 'ok');
SELECT pg_temp.t_err('Objections', 'objection on unknown target rejected',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('s1@iiit.test'),999999,'proposal','x')$q$, '23503');
SELECT pg_temp.t_true('Objections', 'faculty inbox query: pending issues oldest first = 5 rows',
  $q$SELECT count(*)=5 FROM (SELECT * FROM graded_item_issues WHERE issue_status='pending' ORDER BY raised_at) q$q$);
SELECT pg_temp.t_true('Objections', 'inbox resolves target via XOR and joins the shared review: s3 pending submission issue shows effective grade 7 and its override',
  $q$SELECT coalesce(r.faculty_override_grade, r.grade)=7 AND r.faculty_override_grade IS NOT NULL
       FROM graded_item_issues i JOIN submission_reviews r ON r.submission_id=i.paper_submission_id
      WHERE i.issue_status='pending' AND i.raised_by_user_id=pg_temp.uid('s3@iiit.test') AND i.paper_submission_id IS NOT NULL$q$);

-- =============================================================================
-- 9. DELETION POLICY (section 17.3) read straight from the catalog
-- =============================================================================
SELECT pg_temp.t_true('Deletion policy', 'exactly 24 FKs point at users and every one is RESTRICT (R1)',
  $q$SELECT count(*)=24 AND bool_and(confdeltype='r') FROM pg_constraint WHERE contype='f' AND confrelid='users'::regclass$q$);
SELECT pg_temp.t_true('Deletion policy', 'no FK anywhere uses SET NULL or SET DEFAULT (R5)',
  $q$SELECT count(*)=0 FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace AND confdeltype IN ('n','d')$q$);
SELECT pg_temp.t_true('Deletion policy', 'no FK uses ON UPDATE CASCADE/SET (R6)',
  $q$SELECT count(*)=0 FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace AND confupdtype<>'a'$q$);
SELECT pg_temp.t_true('Deletion policy', 'the 13 CASCADE FKs are exactly the ones listed in 17.3 (rows 4,6,8,9,11,17,19,22,25,29,30,31,34)',
  $q$SELECT array_agg(conname::text ORDER BY conname::text) = ARRAY[
      'fk_collaboration_requests_term_paper','fk_discussion_comments_discussion','fk_discussion_comments_parent','fk_discussions_paper',
      'fk_feedback_proposal','fk_feedback_reviews_feedback','fk_feedback_term_paper','fk_feedback_upvotes_feedback',
      'fk_paper_submissions_paper','fk_proposal_reviews_proposal','fk_submission_reviews_submission',
      'fk_term_paper_collaborators_term_paper','fk_term_paper_reviews_term_paper']
     FROM pg_constraint WHERE contype='f' AND confdeltype='c' AND connamespace='public'::regnamespace$q$);
SELECT pg_temp.t_true('Deletion policy', 'the 4 objection-target FKs are RESTRICT (rows 37-40)',
  $q$SELECT count(*)=4 AND bool_and(confdeltype='r') FROM pg_constraint WHERE conrelid='graded_item_issues'::regclass AND contype='f' AND conname ~ '_(submission|proposal|term_paper|feedback)$'$q$);

-- =============================================================================
-- 10. AUDIT LOG AND PRIVILEGES (run as the application role)
-- =============================================================================
SELECT pg_temp.t_true('Audit', 'tests are running as the application role general_user', $q$SELECT current_user='general_user'$q$);
SELECT pg_temp.t_ok('Audit', 'app role can INSERT an audit event',
  $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values) VALUES (pg_temp.uid('ta1@iiit.test'),'TA','grade_updated','submission_review',1,'{"grade":7}')$q$);
SELECT pg_temp.t_err('Audit', 'event with neither snapshot rejected',
  $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id) VALUES (pg_temp.uid('ta1@iiit.test'),'TA','x','y',1)$q$, 'ck_audit_logs_snapshot');
SELECT pg_temp.t_err('Audit', 'invalid actor_role rejected',
  $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values) VALUES (pg_temp.uid('ta1@iiit.test'),'admin','x','y',1,'{}')$q$, 'ck_audit_logs_actor_role');
SELECT pg_temp.t_err('Audit', 'unknown actor rejected', $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values) VALUES (999999,'TA','x','y',1,'{}')$q$, '23503');
SELECT pg_temp.t_ok('Audit', 'entity_id may reference a row that does not exist (logical reference, no FK)',
  $q$INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,previous_values) VALUES (pg_temp.uid('ta1@iiit.test'),'TA','issue_deleted','graded_item_issue',424242,'{"a":1}')$q$);
SELECT pg_temp.t_true('Audit', 'JSONB snapshot queryable (new_values->>grade)',
  $q$SELECT (new_values->>'grade')::numeric = 8.25 FROM audit_logs WHERE action_type='grade_assigned'$q$);
SELECT pg_temp.t_true('Audit', 'timeline query by entity returns events in order',
  $q$SELECT count(*)=1 FROM (SELECT * FROM audit_logs WHERE entity_type='submission_review' AND entity_id=3 ORDER BY created_at, audit_log_id) q$q$);
SELECT pg_temp.t_err('Audit', 'app role cannot UPDATE audit_logs', $q$UPDATE audit_logs SET reason='tamper'$q$, '42501');
SELECT pg_temp.t_err('Audit', 'app role cannot DELETE from audit_logs', $q$DELETE FROM audit_logs$q$, '42501');
SELECT pg_temp.t_err('Audit', 'app role cannot TRUNCATE audit_logs', $q$TRUNCATE audit_logs$q$, '42501');
SELECT pg_temp.t_err('Privileges', 'app role cannot TRUNCATE other tables', $q$TRUNCATE users CASCADE$q$, '42501');
SELECT pg_temp.t_err('Privileges', 'app role cannot create tables', $q$CREATE TABLE public.hack (x int)$q$, '42501');
SELECT pg_temp.t_err('Privileges', 'app role cannot alter tables', $q$ALTER TABLE users ADD COLUMN hack int$q$, '42501');
SELECT pg_temp.t_err('Privileges', 'app role cannot drop tables', $q$DROP TABLE users CASCADE$q$, '42501');
SELECT pg_temp.t_err('Privileges', 'app role cannot drop the schema', $q$DROP SCHEMA public CASCADE$q$, '42501');

-- =============================================================================
-- 11. GAPS: rules the DB does NOT enforce (backend / trigger must). "ok" = DB allows it.
-- =============================================================================
SELECT pg_temp.t_ok('GAP: backend must enforce', 'comment reply cycle (C1 becomes child of its own descendant C3)',
  $q$UPDATE discussion_comments SET parent_comment_id=pg_temp.cmt('C3 reply to C2') WHERE body='C1 quadratic in length'$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'term-paper owner listed as a collaborator of own paper',
  $q$INSERT INTO term_paper_collaborators (term_paper_id,user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s1@iiit.test'))$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'collaboration request on your own term paper',
  $q$INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('LoRA study'),pg_temp.uid('s1@iiit.test'))$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'self-upvote (user votes on own feedback)',
  $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('F2 cite more work'),pg_temp.uid('ta1@iiit.test'))$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'proposal marked taken with no term paper (status sync)',
  $q$UPDATE proposals SET proposal_status='taken' WHERE title='Explainability'$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'a student recorded as reviewer / faculty override author',
  $q$INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade,faculty_override_grade,faculty_override_by_user_id,faculty_override_at) VALUES (pg_temp.sub('s4@iiit.test','BERT'),pg_temp.uid('s1@iiit.test'),5,6,pg_temp.uid('s2@iiit.test'),now())$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'a review published with no objection deadline (objections then simply never open)',
  $q$INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade,published_at) VALUES (pg_temp.sub('s4@iiit.test','BERT'),pg_temp.uid('ta1@iiit.test'),5,now())$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'objection on an UNPUBLISHED review (s2 draft)',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description) VALUES (pg_temp.uid('s2@iiit.test'),pg_temp.sub('s2@iiit.test','Attention Is All You Need'),'submission','x')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'objection raised by a TA, or after the deadline has passed',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('ta1@iiit.test'),pg_temp.prop('Efficient fine-tuning'),'proposal','x')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'someone else (not the author) objects to a student-authored summary',
  $q$INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description) VALUES (pg_temp.uid('s6@iiit.test'),pg_temp.sub('s3@iiit.test','Attention Is All You Need'),'submission','not mine')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'deleting a GRADED submission that has no objection (guard R3 is service-level)',
  $q$DELETE FROM paper_submissions WHERE submission_id=pg_temp.sub('s2@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'deleting GRADED feedback that has no objection',
  $q$DELETE FROM feedback WHERE content='F1 good idea but narrow'$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'editing a graded submission after grading or after the deadline (R9)',
  $q$UPDATE paper_submissions SET content='changed after grading' WHERE submission_id=pg_temp.sub('s1@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'unpublishing a published review (rule: published reviews cannot be unpublished)',
  $q$UPDATE submission_reviews SET published_at=NULL WHERE submission_id=pg_temp.sub('s1@iiit.test','Attention Is All You Need')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'user with role TA authoring a student-only summary / student submitting after being a TA',
  $q$INSERT INTO paper_submissions (paper_id,student_user_id,content) VALUES (pg_temp.pid('GPT-3'),pg_temp.uid('ta1@iiit.test'),'ta summary')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'deactivated user (is_active=false) still referenced as author/voter',
  $q$INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('F2 cite more work'),pg_temp.uid('s7@iiit.test'))$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'research paper moved/added into a locked module (ordering_locked)',
  $q$SELECT pg_temp.ins_paper('InLocked', 50, 'Transformers')$q$);
SELECT pg_temp.t_ok('GAP: backend must enforce', 'module_order duplicated / left with gaps (service-level per semester)',
  $q$INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('Gap',42,pg_temp.uid('ta1@iiit.test'))$q$);
