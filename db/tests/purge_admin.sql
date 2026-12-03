-- Semester purge test (design 17.6). Run as ADMIN (purge is an admin script; it also needs to delete audit rows):
--   PGPASSWORD=admin psql -h localhost -U admin -d course -X -f db/tests/purge_admin.sql
-- One transaction, ROLLED BACK at the end.
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
\o /dev/null
\i db/tests/helpers.sql
\i db/tests/seed.sql

CREATE TEMP TABLE t_cnt (snap text, tbl text, n bigint);
CREATE FUNCTION pg_temp.snap(s text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE t text;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1 LOOP
    EXECUTE format('INSERT INTO t_cnt SELECT %L, %L, count(*) FROM %I', s, t, t);
  END LOOP;
END $$;

-- Monsoon2026 baseline = everything seeded so far (the seed's Winter2027 user is its only Winter row)
SELECT pg_temp.snap('baseline');

-- A full Winter2027 chain touching every table
INSERT INTO users (full_name,email,role,semester) VALUES ('Winter Student','w1@iiit.test','student','Winter2027'), ('Winter TA','wta@iiit.test','TA','Winter2027');
INSERT INTO course_modules (module_name,module_order,created_by_user_id) VALUES ('W Module',1,pg_temp.uid('wta@iiit.test','Winter2027')), ('W Empty Module',2,pg_temp.uid('wta@iiit.test','Winter2027'));
INSERT INTO research_papers (title,paper_url,added_by_user_id,module_id,position,placed_by_user_id)
  VALUES ('W Paper','https://x.org/w',pg_temp.uid('wta@iiit.test','Winter2027'),pg_temp.mid('W Module'),1,pg_temp.uid('wta@iiit.test','Winter2027'));
INSERT INTO discussions (paper_id,author_user_id,title,body) VALUES (pg_temp.pid('W Paper'),pg_temp.uid('w1@iiit.test','Winter2027'),'W Disc','b');
INSERT INTO discussion_comments (discussion_id,author_user_id,body) VALUES (pg_temp.dsc('W Disc'),pg_temp.uid('w1@iiit.test','Winter2027'),'W c1');
INSERT INTO discussion_comments (discussion_id,author_user_id,parent_comment_id,body) VALUES (pg_temp.dsc('W Disc'),pg_temp.uid('wta@iiit.test','Winter2027'),pg_temp.cmt('W c1'),'W c2');
INSERT INTO paper_submissions (paper_id,student_user_id,content) VALUES (pg_temp.pid('W Paper'),pg_temp.uid('w1@iiit.test','Winter2027'),'w sub');
INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade,published_at,objection_deadline)
  VALUES ((SELECT submission_id FROM paper_submissions WHERE content='w sub'),pg_temp.uid('wta@iiit.test','Winter2027'),8,now(),now()+interval '1 day');
INSERT INTO proposals (title,description,created_by_user_id,proposal_status) VALUES ('W Prop','d',pg_temp.uid('w1@iiit.test','Winter2027'),'taken');
INSERT INTO proposal_reviews (proposal_id,reviewer_user_id,grade,published_at,objection_deadline) VALUES (pg_temp.prop('W Prop'),pg_temp.uid('wta@iiit.test','Winter2027'),7,now(),now()+interval '1 day');
INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) VALUES (pg_temp.prop('W Prop'),'W TP',pg_temp.uid('w1@iiit.test','Winter2027'),'https://github.com/w/w');
INSERT INTO term_paper_collaborators (term_paper_id,user_id) VALUES (pg_temp.tp('W TP'),pg_temp.uid('wta@iiit.test','Winter2027'));
INSERT INTO collaboration_requests (term_paper_id,requester_user_id) VALUES (pg_temp.tp('W TP'),pg_temp.uid('wta@iiit.test','Winter2027'));
INSERT INTO term_paper_reviews (term_paper_id,reviewer_user_id,grade,published_at,objection_deadline) VALUES (pg_temp.tp('W TP'),pg_temp.uid('wta@iiit.test','Winter2027'),6,now(),now()+interval '1 day');
INSERT INTO feedback (author_user_id,proposal_id,content) VALUES (pg_temp.uid('w1@iiit.test','Winter2027'),pg_temp.prop('W Prop'),'W fb');
INSERT INTO feedback_reviews (feedback_id,reviewer_user_id,score,published_at,objection_deadline) VALUES (pg_temp.fb('W fb'),pg_temp.uid('wta@iiit.test','Winter2027'),5,now(),now()+interval '1 day');
INSERT INTO feedback_upvotes (feedback_id,user_id) VALUES (pg_temp.fb('W fb'),pg_temp.uid('wta@iiit.test','Winter2027'));
INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description) VALUES (pg_temp.uid('w1@iiit.test','Winter2027'),(SELECT submission_id FROM paper_submissions WHERE content='w sub'),'submission','w obj');
INSERT INTO graded_item_issues (raised_by_user_id,proposal_id,issue_type,issue_description) VALUES (pg_temp.uid('w1@iiit.test','Winter2027'),pg_temp.prop('W Prop'),'proposal','w obj2');
INSERT INTO graded_item_issues (raised_by_user_id,term_paper_id,issue_type,issue_description) VALUES (pg_temp.uid('w1@iiit.test','Winter2027'),pg_temp.tp('W TP'),'term_paper','w obj3');
INSERT INTO graded_item_issues (raised_by_user_id,feedback_id,issue_type,issue_description) VALUES (pg_temp.uid('w1@iiit.test','Winter2027'),pg_temp.fb('W fb'),'feedback','w obj4');
INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values) VALUES (pg_temp.uid('wta@iiit.test','Winter2027'),'TA','grade_assigned','submission_review',1,'{}');
SELECT pg_temp.snap('with_winter');

-- Purge Winter2027 in the order of 17.6, no reliance on CASCADE shortcuts
CREATE TEMP TABLE t_w AS SELECT user_id FROM users WHERE semester='Winter2027';
SELECT pg_temp.expect_err('Purge', 'deleting a Winter user before their history is removed is blocked (RESTRICT)',
  $q$DELETE FROM users WHERE semester='Winter2027'$q$, '23503');
DELETE FROM feedback_upvotes           WHERE user_id IN (SELECT user_id FROM t_w);
DELETE FROM graded_item_issues         WHERE raised_by_user_id IN (SELECT user_id FROM t_w);
DELETE FROM submission_reviews         WHERE reviewer_user_id IN (SELECT user_id FROM t_w);
DELETE FROM proposal_reviews           WHERE reviewer_user_id IN (SELECT user_id FROM t_w);
DELETE FROM term_paper_reviews         WHERE reviewer_user_id IN (SELECT user_id FROM t_w);
DELETE FROM feedback_reviews           WHERE reviewer_user_id IN (SELECT user_id FROM t_w);
DELETE FROM feedback                   WHERE author_user_id IN (SELECT user_id FROM t_w);
DELETE FROM term_paper_collaborators   WHERE user_id IN (SELECT user_id FROM t_w);
DELETE FROM collaboration_requests     WHERE requester_user_id IN (SELECT user_id FROM t_w);
DELETE FROM term_papers                WHERE owner_user_id IN (SELECT user_id FROM t_w);
DELETE FROM proposals                  WHERE created_by_user_id IN (SELECT user_id FROM t_w);
DELETE FROM discussion_comments        WHERE author_user_id IN (SELECT user_id FROM t_w);
DELETE FROM discussions                WHERE author_user_id IN (SELECT user_id FROM t_w);
DELETE FROM paper_submissions          WHERE student_user_id IN (SELECT user_id FROM t_w);
DELETE FROM research_papers            WHERE added_by_user_id IN (SELECT user_id FROM t_w);
DELETE FROM course_modules             WHERE created_by_user_id IN (SELECT user_id FROM t_w);
SELECT pg_temp.expect_err('Purge', 'users still blocked while their audit_logs rows exist (19.1 step 12 comes before users)',
  $q$DELETE FROM users WHERE semester='Winter2027'$q$, '23503');
DELETE FROM audit_logs                 WHERE actor_user_id IN (SELECT user_id FROM t_w);
DELETE FROM users                      WHERE user_id IN (SELECT user_id FROM t_w);
SELECT pg_temp.snap('after_purge');

\o
\echo
\echo '=== PURGE: table counts  baseline (Monsoon + seeded Winter prof) | with Winter data | after purge ==='
SELECT b.tbl, b.n AS baseline, w.n AS with_winter, a.n AS after_purge,
       CASE WHEN b.tbl='users' THEN a.n = b.n - 1          -- baseline holds the seeded Winter professor, purged too
            ELSE a.n = b.n END AS back_to_monsoon_only
FROM t_cnt b JOIN t_cnt w ON w.tbl=b.tbl AND w.snap='with_winter' JOIN t_cnt a ON a.tbl=b.tbl AND a.snap='after_purge'
WHERE b.snap='baseline' ORDER BY b.tbl;
\echo '=== FAILURES in purge assertions (should be empty) ==='
SELECT area, name, detail FROM t_res WHERE NOT ok;
\echo '=== leftover Winter rows (should be 0 users) ==='
SELECT (SELECT count(*) FROM users WHERE semester='Winter2027') AS winter_users,
       (SELECT count(*) FROM course_modules WHERE module_name LIKE 'W %') AS winter_modules_left;
ROLLBACK;
