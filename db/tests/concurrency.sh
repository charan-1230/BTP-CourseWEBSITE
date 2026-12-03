#!/usr/bin/env bash
# Concurrency tests with two real sessions. Needs COMMITTED data, so it runs in a throwaway schema
# (t_scratch, created from db/tests/scratch_schema.sql, dropped at the end). Run from repo root as admin.
#   PGPASSWORD=admin bash db/tests/concurrency.sh
export PGOPTIONS='-c search_path=t_scratch'
P="psql -h localhost -U admin -d course -X -q"
$P -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO users (full_name,email,role,semester) VALUES
 ('Prof','p@t','professor','S'),('TA','ta@t','TA','S'),('S1','s1@t','student','S'),('S2','s2@t','student','S'),('S3','s3@t','student','S');
INSERT INTO course_modules (module_name,module_order,created_by_user_id) SELECT 'M',1,user_id FROM users WHERE email='ta@t';
INSERT INTO research_papers (title,paper_url,added_by_user_id,module_id,position,placed_by_user_id)
  SELECT 'P1','https://x.org',(SELECT user_id FROM users WHERE email='ta@t'),module_id,1,(SELECT user_id FROM users WHERE email='ta@t') FROM course_modules;
INSERT INTO paper_submissions (paper_id,student_user_id,content) SELECT paper_id,(SELECT user_id FROM users WHERE email='s1@t'),'c' FROM research_papers;
INSERT INTO proposals (title,description,created_by_user_id) SELECT 'Prop','d',user_id FROM users WHERE email='s1@t';
INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) SELECT proposal_id,'TP',(SELECT user_id FROM users WHERE email='s1@t'),'https://github.com/a/b' FROM proposals;
INSERT INTO proposals (title,description,created_by_user_id) SELECT 'Prop2','d',user_id FROM users WHERE email='s1@t';
INSERT INTO feedback (author_user_id,proposal_id,content) SELECT (SELECT user_id FROM users WHERE email='s2@t'),proposal_id,'fb' FROM proposals WHERE title='Prop';
INSERT INTO submission_reviews (submission_id,reviewer_user_id,grade,published_at,objection_deadline)
  SELECT submission_id,(SELECT user_id FROM users WHERE email='ta@t'),5,now(),now()+interval '1 day' FROM paper_submissions;
SQL

race() {  # race NAME "stmt A" "stmt B"   (A holds its transaction open for 2s so B really overlaps)
  local name=$1 a=$2 b=$3
  ( $P -c "BEGIN; $a; SELECT pg_sleep(2); COMMIT;" >/tmp/cA.$$ 2>&1; echo "rc=$?" >>/tmp/cA.$$ ) &
  sleep 0.5
  ( $P -c "BEGIN; $b; COMMIT;" >/tmp/cB.$$ 2>&1; echo "rc=$?" >>/tmp/cB.$$ ) &
  wait
  local okA=$(grep -c 'rc=0' /tmp/cA.$$) okB=$(grep -c 'rc=0' /tmp/cB.$$)
  echo "--- $name: sessionA=$([ $okA = 1 ] && echo OK || echo FAILED) sessionB=$([ $okB = 1 ] && echo OK || echo FAILED)"
  grep -h -m1 'ERROR' /tmp/cA.$$ /tmp/cB.$$ | sed 's/^/      /' | cut -c1-170
  rm -f /tmp/cA.$$ /tmp/cB.$$
}

ISSUE="INSERT INTO graded_item_issues (raised_by_user_id,paper_submission_id,issue_type,issue_description) SELECT s.student_user_id,s.submission_id,'submission','race' FROM paper_submissions s"
race "T1 same student raises the same objection twice at once (expect exactly one OK)" "$ISSUE" "$ISSUE"
VOTE="INSERT INTO feedback_upvotes (feedback_id,user_id) SELECT feedback_id,(SELECT user_id FROM users WHERE email='s3@t') FROM feedback"
race "T2 double-click upvote (expect exactly one OK)" "$VOTE" "$VOTE"
UPS="INSERT INTO term_papers (proposal_id,title,owner_user_id,github_repo_url) SELECT proposal_id,'Claim',(SELECT user_id FROM users WHERE email='s2@t'),'https://github.com/c/d' FROM proposals WHERE title='Prop2'"
race "T3 two students claim the same proposal (expect exactly one OK)" "$UPS" "$UPS"
GR1="INSERT INTO term_paper_reviews (term_paper_id,reviewer_user_id,grade) SELECT term_paper_id,(SELECT user_id FROM users WHERE email='ta@t'),7 FROM term_papers WHERE title='TP' ON CONFLICT (term_paper_id) DO UPDATE SET grade=EXCLUDED.grade"
GR2="INSERT INTO term_paper_reviews (term_paper_id,reviewer_user_id,grade) SELECT term_paper_id,(SELECT user_id FROM users WHERE email='prof@t' OR email='p@t' LIMIT 1),9 FROM term_papers WHERE title='TP' ON CONFLICT (term_paper_id) DO UPDATE SET grade=EXCLUDED.grade"
race "T4 two graders upsert the same term-paper review (expect BOTH OK, one row)" "$GR1" "$GR2"
echo "      rows in term_paper_reviews: $($P -t -A -c 'select count(*) from term_paper_reviews') (grade now $($P -t -A -c 'select grade from term_paper_reviews'))"
REQ="INSERT INTO collaboration_requests (term_paper_id,requester_user_id) SELECT term_paper_id,(SELECT user_id FROM users WHERE email='s3@t') FROM term_papers WHERE title='TP'"
race "T5 duplicate pending collaboration request at once (expect exactly one OK)" "$REQ" "$REQ"
POS="INSERT INTO research_papers (title,paper_url,added_by_user_id,module_id,position,placed_by_user_id) SELECT 'Slot','https://x.org',(SELECT user_id FROM users WHERE email='ta@t'),module_id,2,(SELECT user_id FROM users WHERE email='ta@t') FROM course_modules"
race "T6 two TAs put a paper in the same (module, position) (deferred unique: expect one commit to fail)" "$POS" "$POS"

$P -c "DROP SCHEMA t_scratch CASCADE" 2>&1 | grep -v NOTICE
echo "scratch schema dropped"
