-- Performance check at ~2x the expected size (500 users). Run as ADMIN (ANALYZE needs ownership); rolled back.
--   PGPASSWORD=admin psql -h localhost -U admin -d course -X -f db/tests/perf.sql
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
\o /dev/null
INSERT INTO users (full_name,email,role,semester)
  SELECT 'P'||i, 'u'||i||'@perf.test', CASE WHEN i=1 THEN 'professor' WHEN i<=5 THEN 'TA' ELSE 'student' END, 'Monsoon2026' FROM generate_series(1,500) i;
CREATE TEMP TABLE t_stu AS SELECT row_number() OVER (ORDER BY user_id) rn, user_id FROM users WHERE role='student';
CREATE TEMP TABLE t_ta  AS SELECT user_id FROM users WHERE role='TA' LIMIT 1;
INSERT INTO course_modules (module_name,module_order,created_by_user_id) SELECT 'M'||i, i, (SELECT user_id FROM t_ta) FROM generate_series(1,12) i;
CREATE TEMP TABLE t_mod AS SELECT row_number() OVER (ORDER BY module_id) rn, module_id FROM course_modules;
INSERT INTO research_papers (title,paper_url,added_by_user_id,module_id,position,placed_by_user_id)
  SELECT 'Paper '||i, 'https://x.org/'||i, (SELECT user_id FROM t_ta), m.module_id, ((i-1)%10)+1, (SELECT user_id FROM t_ta)
  FROM generate_series(1,120) i JOIN t_mod m ON m.rn=((i-1)/10)+1;
CREATE TEMP TABLE t_pap AS SELECT row_number() OVER (ORDER BY paper_id) rn, paper_id FROM research_papers;
INSERT INTO discussions (paper_id,author_user_id,title,body)
  SELECT p.paper_id, s.user_id, 'D'||i, 'body' FROM generate_series(1,400) i JOIN t_pap p ON p.rn=((i-1)%120)+1 JOIN t_stu s ON s.rn=((i-1)%495)+1;
CREATE TEMP TABLE t_dis AS SELECT row_number() OVER (ORDER BY discussion_id) rn, discussion_id FROM discussions;
INSERT INTO discussion_comments (discussion_id,author_user_id,body)
  SELECT d.discussion_id, s.user_id, 'c'||i FROM generate_series(1,20000) i JOIN t_dis d ON d.rn=((i-1)%400)+1 JOIN t_stu s ON s.rn=((i*7)%495)+1;
-- every student submits for 40 papers (19,800 rows); 70% graded; 40% of those published
INSERT INTO paper_submissions (paper_id,student_user_id,content)
  SELECT p.paper_id, s.user_id, 'summary' FROM t_stu s JOIN t_pap p ON p.rn <= 40;
INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade,published_at,objection_deadline)
  SELECT submission_id, (SELECT user_id FROM t_ta), (submission_id%10)+ 0.25,
         CASE WHEN submission_id%5<2 THEN now() END, CASE WHEN submission_id%5<2 THEN now()+interval '3 days' END
  FROM paper_submissions WHERE submission_id%10<7;
INSERT INTO proposals (title,description,created_by_user_id,proposal_status)
  SELECT 'Prop'||i,'d',s.user_id,'available' FROM generate_series(1,1000) i JOIN t_stu s ON s.rn=((i-1)%495)+1;
CREATE TEMP TABLE t_prop AS SELECT row_number() OVER (ORDER BY proposal_id) rn, proposal_id FROM proposals;
INSERT INTO feedback (author_user_id,proposal_id,content)
  SELECT s.user_id, p.proposal_id, 'fb'||i FROM generate_series(1,4000) i JOIN t_prop p ON p.rn=((i-1)%1000)+1 JOIN t_stu s ON s.rn=((i*3)%495)+1;
INSERT INTO feedback_reviews (feedback_id,reviewer_user_id,score)
  SELECT feedback_id,(SELECT user_id FROM t_ta),(feedback_id%10) FROM feedback WHERE feedback_id%2=0;
INSERT INTO feedback_upvotes (feedback_id,user_id)
  SELECT f.feedback_id, s.user_id FROM feedback f JOIN t_stu s ON s.rn=((f.feedback_id*13+s.rn)%495)+1 WHERE s.rn<=3 ;
INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description)
  SELECT ps.student_user_id, ps.submission_id,'submission','obj' FROM paper_submissions ps JOIN submission_reviews r USING (submission_id)
  WHERE r.published_at IS NOT NULL AND ps.submission_id%20=0;
INSERT INTO audit_logs (actor_user_id,actor_role,action_type,entity_type,entity_id,new_values)
  SELECT (SELECT user_id FROM t_ta),'TA','grade_updated','submission_review',(i%5000)+1,'{"grade":7}' FROM generate_series(1,50000) i;
ANALYZE;
\o
\echo '=== data volume ==='
SELECT 'users' t, count(*) FROM users UNION ALL SELECT 'papers',count(*) FROM research_papers UNION ALL SELECT 'comments',count(*) FROM discussion_comments
UNION ALL SELECT 'submissions',count(*) FROM paper_submissions UNION ALL SELECT 'submission_reviews',count(*) FROM submission_reviews
UNION ALL SELECT 'feedback',count(*) FROM feedback UNION ALL SELECT 'upvotes',count(*) FROM feedback_upvotes
UNION ALL SELECT 'issues',count(*) FROM graded_item_issues UNION ALL SELECT 'audit_logs',count(*) FROM audit_logs;

\echo '=== Q1 paper list of one module in order ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT paper_id,title,position FROM research_papers WHERE module_id=(SELECT module_id FROM t_mod WHERE rn=3) ORDER BY position;
\echo '=== Q2 discussion list of a paper with comment counts ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT d.discussion_id,d.title,(SELECT count(*) FROM discussion_comments c WHERE c.discussion_id=d.discussion_id) FROM discussions d WHERE d.paper_id=(SELECT paper_id FROM t_pap WHERE rn=5);
\echo '=== Q3 comment thread of one discussion ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT comment_id,parent_comment_id,body FROM discussion_comments WHERE discussion_id=(SELECT discussion_id FROM t_dis WHERE rn=7) ORDER BY created_at;
\echo '=== Q4 grading queue: all submissions of a paper with effective grade (staff view, left join) ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT ps.submission_id, u.full_name, coalesce(r.faculty_override_grade,r.grade) FROM paper_submissions ps JOIN users u ON u.user_id=ps.student_user_id LEFT JOIN submission_reviews r ON r.submission_id=ps.submission_id WHERE ps.paper_id=(SELECT paper_id FROM t_pap WHERE rn=3);
\echo '=== Q5 a student sees their own published grades ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT ps.paper_id, coalesce(r.faculty_override_grade,r.grade) FROM paper_submissions ps JOIN submission_reviews r ON r.submission_id=ps.submission_id WHERE ps.student_user_id=(SELECT user_id FROM t_stu WHERE rn=10) AND r.published_at IS NOT NULL;
\echo '=== Q6 feedback list of a proposal with author role, votes, score ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT f.feedback_id,u.role,(SELECT count(*) FROM feedback_upvotes v WHERE v.feedback_id=f.feedback_id),coalesce(r.faculty_override_score,r.score) FROM feedback f JOIN users u ON u.user_id=f.author_user_id LEFT JOIN feedback_reviews r ON r.feedback_id=f.feedback_id WHERE f.proposal_id=(SELECT proposal_id FROM t_prop WHERE rn=8) ORDER BY f.created_at;
\echo '=== Q7 faculty objection inbox (pending, oldest first) ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT i.issue_id,i.issue_type,i.raised_at FROM graded_item_issues i WHERE i.issue_status='pending' ORDER BY i.raised_at LIMIT 50;
\echo '=== Q8 audit timeline for one entity ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT * FROM audit_logs WHERE entity_type='submission_review' AND entity_id=42 ORDER BY created_at, audit_log_id;
\echo '=== Q9 login lookup ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT * FROM users WHERE lower(email)=lower('U123@perf.test') AND semester='Monsoon2026';
\echo '=== Q10 pending-duplicate check used before inserting an objection ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT 1 FROM graded_item_issues WHERE raised_by_user_id=(SELECT user_id FROM t_stu WHERE rn=20) AND paper_submission_id=12345 AND issue_status='pending';
\echo '=== Q11 vote count + user vote check ==='
EXPLAIN (ANALYZE, COSTS OFF) SELECT count(*) FROM feedback_upvotes WHERE feedback_id=(SELECT min(feedback_id) FROM feedback);
ROLLBACK;
