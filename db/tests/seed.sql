-- Realistic sample data for ONE semester (Monsoon2026) plus a returning professor
-- in Winter2027. Runs inside the test transaction (helpers.sql must be loaded first).
-- All rows are discarded by the final ROLLBACK.

-- ---- users -----------------------------------------------------------------
INSERT INTO users (full_name, email, github_username, role, semester) VALUES
 ('Prof. Rao',     'prof@iiit.test', 'profrao',  'professor', 'Monsoon2026'),
 ('Tara TA',       'ta1@iiit.test',  'tara-ta',  'TA',        'Monsoon2026'),
 ('Tej TA',        'ta2@iiit.test',  NULL,       'TA',        'Monsoon2026'),
 ('Student One',   's1@iiit.test',   's1-dev',   'student',   'Monsoon2026'),
 ('Student Two',   's2@iiit.test',   's2-dev',   'student',   'Monsoon2026'),
 ('Student Three', 's3@iiit.test',   NULL,       'student',   'Monsoon2026'),
 ('Student Four',  's4@iiit.test',   NULL,       'student',   'Monsoon2026'),
 ('Student Five',  's5@iiit.test',   NULL,       'student',   'Monsoon2026'),
 ('Student Six',   's6@iiit.test',   NULL,       'student',   'Monsoon2026');
INSERT INTO users (full_name, email, role, semester, is_active) VALUES
 ('Student Seven (left)', 's7@iiit.test', 'student', 'Monsoon2026', false);
-- the professor again, next semester, same email (central-auth identity)
INSERT INTO users (full_name, email, role, semester) VALUES
 ('Prof. Rao', 'Prof@IIIT.test', 'professor', 'Winter2027');

-- ---- modules and papers ----------------------------------------------------
INSERT INTO course_modules (module_name, module_description, module_order, ordering_locked, created_by_user_id)
SELECT m.n, m.d, m.o, m.l, pg_temp.uid('prof@iiit.test') FROM (VALUES
 ('Foundations',  'Core ideas',        1, false),
 ('Transformers', 'Vision and text',   2, true),
 ('Applications', 'Using the models',  3, false)) AS m(n, d, o, l);

INSERT INTO research_papers
 (title, abstract, publication_year, doi, paper_url, pdf_url,
  added_by_user_id, module_id, position, placed_by_user_id, submission_enabled, submission_deadline)
SELECT t.title, 'abstract', t.yr, t.doi, t.url, t.pdf,
       pg_temp.uid('ta1@iiit.test'), pg_temp.mid(t.m), t.pos, pg_temp.uid('ta1@iiit.test'),
       t.en, t.dl
FROM (VALUES
 ('Attention Is All You Need', 2017, '10.48550/arxiv.1706.03762', 'https://arxiv.org/abs/1706.03762', 'https://arxiv.org/pdf/1706.03762', 'Foundations', 1, true,  now() + interval '7 days'),
 ('BERT',                      2018, '10.48550/arxiv.1810.04805', 'https://arxiv.org/abs/1810.04805', NULL,                              'Foundations', 2, true,  NULL::timestamptz),
 ('GPT-3',                     2020, NULL,                        'https://arxiv.org/abs/2005.14165', NULL,                              'Foundations', 3, true,  NULL),
 ('ViT',                       2020, '10.48550/arxiv.2010.11929', 'https://arxiv.org/abs/2010.11929', NULL,                              'Transformers',1, true,  NULL),
 ('Swin',                      2021, NULL,                        'https://arxiv.org/abs/2103.14030', NULL,                              'Transformers',2, true,  NULL),
 ('CLIP',                      2021, NULL,                        'https://arxiv.org/abs/2103.00020', NULL,                              'Applications',1, true,  NULL),
 ('LoRA',                      2021, '10.48550/arxiv.2106.09685', 'https://arxiv.org/abs/2106.09685', NULL,                              'Applications',2, true,  NULL),
 ('RAG',                       2020, NULL,                        'http://example.org/rag',           NULL,                              'Applications',3, false, NULL)
) AS t(title, yr, doi, url, pdf, m, pos, en, dl);

-- ---- discussions and a 3-level comment thread -------------------------------
INSERT INTO discussions (paper_id, author_user_id, title, body) VALUES
 (pg_temp.pid('Attention Is All You Need'), pg_temp.uid('s1@iiit.test'),  'Scaling of multi-head attention', 'How does it scale with sequence length?'),
 (pg_temp.pid('Attention Is All You Need'), pg_temp.uid('s2@iiit.test'),  'Positional encodings',            'Why sinusoidal?'),
 (pg_temp.pid('BERT'),                      pg_temp.uid('ta1@iiit.test'), 'Masked LM intuition',             'Discuss the masking rate.');

INSERT INTO discussion_comments (discussion_id, author_user_id, parent_comment_id, body) VALUES
 (pg_temp.dsc('Scaling of multi-head attention'), pg_temp.uid('s2@iiit.test'),  NULL, 'C1 quadratic in length'),
 (pg_temp.dsc('Scaling of multi-head attention'), pg_temp.uid('ta1@iiit.test'), NULL, 'C4 see the sparse variants');
INSERT INTO discussion_comments (discussion_id, author_user_id, parent_comment_id, body) VALUES
 (pg_temp.dsc('Scaling of multi-head attention'), pg_temp.uid('s3@iiit.test'),  pg_temp.cmt('C1 quadratic in length'), 'C2 reply to C1');
INSERT INTO discussion_comments (discussion_id, author_user_id, parent_comment_id, body) VALUES
 (pg_temp.dsc('Scaling of multi-head attention'), pg_temp.uid('s1@iiit.test'),  pg_temp.cmt('C2 reply to C1'), 'C3 reply to C2');

-- ---- summaries / opinions --------------------------------------------------
INSERT INTO paper_submissions (paper_id, student_user_id, content) VALUES
 (pg_temp.pid('Attention Is All You Need'), pg_temp.uid('s1@iiit.test'), '# s1 summary'),
 (pg_temp.pid('Attention Is All You Need'), pg_temp.uid('s2@iiit.test'), '# s2 summary'),
 (pg_temp.pid('Attention Is All You Need'), pg_temp.uid('s3@iiit.test'), '# s3 summary'),
 (pg_temp.pid('BERT'),                      pg_temp.uid('s1@iiit.test'), '# s1 bert'),
 (pg_temp.pid('BERT'),                      pg_temp.uid('s4@iiit.test'), '# s4 bert');

-- ---- submission reviews: published, draft, overridden, ungraded ------------
INSERT INTO submission_reviews (submission_id, reviewer_user_id, grade, feedback, objection_deadline, published_at) VALUES
 (pg_temp.sub('s1@iiit.test','Attention Is All You Need'), pg_temp.uid('ta1@iiit.test'), 8.25, 'good', now() + interval '3 days', now());
INSERT INTO submission_reviews (submission_id, reviewer_user_id, grade, feedback) VALUES
 (pg_temp.sub('s2@iiit.test','Attention Is All You Need'), pg_temp.uid('ta1@iiit.test'), 6, 'draft, not published');
INSERT INTO submission_reviews (submission_id, reviewer_user_id, grade, feedback, objection_deadline, published_at,
                                faculty_override_grade, faculty_override_by_user_id, faculty_override_at, faculty_override_reason) VALUES
 (pg_temp.sub('s3@iiit.test','Attention Is All You Need'), pg_temp.uid('ta1@iiit.test'), 4, 'weak', now() + interval '3 days', now(),
  7, pg_temp.uid('prof@iiit.test'), now(), 'regraded after review');
INSERT INTO submission_reviews (submission_id, reviewer_user_id) VALUES
 (pg_temp.sub('s1@iiit.test','BERT'), pg_temp.uid('ta2@iiit.test'));   -- ungraded row (NULL grade)

-- ---- proposals, term papers, collaboration ---------------------------------
INSERT INTO proposals (title, description, created_by_user_id, proposal_status, reference_links) VALUES
 ('Efficient fine-tuning', 'LoRA study',       pg_temp.uid('s1@iiit.test'),   'taken',     E'https://arxiv.org/abs/2106.09685\nhttps://example.org/notes'),
 ('Sparse attention',      'Long sequences',   pg_temp.uid('s2@iiit.test'),   'available', NULL),
 ('Explainability',        'Attribution',      pg_temp.uid('ta1@iiit.test'),  'available', NULL),
 ('Multimodal retrieval',  'Image-text search', pg_temp.uid('prof@iiit.test'), 'taken',     NULL);

INSERT INTO term_papers (proposal_id, title, description, owner_user_id, github_repo_url) VALUES
 (pg_temp.prop('Efficient fine-tuning'), 'LoRA study',    'term paper', pg_temp.uid('s1@iiit.test'),   'https://github.com/s1-dev/lora-study'),
 (pg_temp.prop('Multimodal retrieval'),  'MM retrieval',  NULL,         pg_temp.uid('prof@iiit.test'), 'https://github.com/profrao/mm');

INSERT INTO term_paper_collaborators (term_paper_id, user_id, collaborator_status) VALUES
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s2@iiit.test'),  'active'),
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s3@iiit.test'),  'removed'),
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s4@iiit.test'),  'withdrawn'),
 (pg_temp.tp('MM retrieval'), pg_temp.uid('ta1@iiit.test'), 'active');

INSERT INTO collaboration_requests (term_paper_id, requester_user_id, request_message, request_status, reviewed_by_user_id, reviewed_at) VALUES
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s5@iiit.test'), 'my GitHub is s5',  'pending',  NULL, NULL),
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s6@iiit.test'), NULL,               'accepted', pg_temp.uid('s1@iiit.test'), now()),
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s3@iiit.test'), 'earlier try',      'rejected', pg_temp.uid('s1@iiit.test'), now()),
 (pg_temp.tp('LoRA study'),   pg_temp.uid('s3@iiit.test'), 'trying again',     'pending',  NULL, NULL),
 (pg_temp.tp('MM retrieval'), pg_temp.uid('s2@iiit.test'), NULL,               'pending',  NULL, NULL);

-- ---- proposal / term-paper reviews -----------------------------------------
INSERT INTO proposal_reviews (proposal_id, reviewer_user_id, grade, feedback, objection_deadline, published_at) VALUES
 (pg_temp.prop('Efficient fine-tuning'), pg_temp.uid('ta1@iiit.test'), 9, 'strong', now() + interval '2 days', now());
INSERT INTO proposal_reviews (proposal_id, reviewer_user_id, grade) VALUES
 (pg_temp.prop('Explainability'), pg_temp.uid('ta2@iiit.test'), 7.5);          -- draft
INSERT INTO term_paper_reviews (term_paper_id, reviewer_user_id, grade, feedback, objection_deadline, published_at,
                                faculty_override_grade, faculty_override_by_user_id, faculty_override_at) VALUES
 (pg_temp.tp('LoRA study'), pg_temp.uid('ta1@iiit.test'), 8, 'solid', now() + interval '5 days', now(),
  8.5, pg_temp.uid('prof@iiit.test'), now());

-- ---- feedback, feedback reviews, upvotes -----------------------------------
INSERT INTO feedback (author_user_id, proposal_id, term_paper_id, content) VALUES
 (pg_temp.uid('s2@iiit.test'),  pg_temp.prop('Efficient fine-tuning'), NULL, 'F1 good idea but narrow'),
 (pg_temp.uid('ta1@iiit.test'), pg_temp.prop('Efficient fine-tuning'), NULL, 'F2 cite more work'),
 (pg_temp.uid('s3@iiit.test'),  NULL, pg_temp.tp('LoRA study'),        'F3 repo needs a README'),
 (pg_temp.uid('s4@iiit.test'),  pg_temp.prop('Sparse attention'), NULL, 'F4 ungraded comment'),
 (pg_temp.uid('s5@iiit.test'),  pg_temp.prop('Efficient fine-tuning'), NULL, 'F5 thoughts');

INSERT INTO feedback_reviews (feedback_id, reviewer_user_id, score, review_note, objection_deadline, published_at) VALUES
 (pg_temp.fb('F1 good idea but narrow'), pg_temp.uid('ta1@iiit.test'), 9, 'insightful', now() + interval '2 days', now());
INSERT INTO feedback_reviews (feedback_id, reviewer_user_id, score) VALUES
 (pg_temp.fb('F3 repo needs a README'), pg_temp.uid('ta2@iiit.test'), 5);       -- draft
INSERT INTO feedback_reviews (feedback_id, reviewer_user_id, score, objection_deadline, published_at,
                              faculty_override_score, faculty_override_by_user_id, faculty_override_at) VALUES
 (pg_temp.fb('F5 thoughts'), pg_temp.uid('ta1@iiit.test'), 6, now() + interval '2 days', now(),
  7, pg_temp.uid('prof@iiit.test'), now());

INSERT INTO feedback_upvotes (feedback_id, user_id) VALUES
 (pg_temp.fb('F1 good idea but narrow'), pg_temp.uid('s3@iiit.test')),
 (pg_temp.fb('F1 good idea but narrow'), pg_temp.uid('s4@iiit.test')),
 (pg_temp.fb('F1 good idea but narrow'), pg_temp.uid('ta1@iiit.test')),
 (pg_temp.fb('F1 good idea but narrow'), pg_temp.uid('prof@iiit.test')),
 (pg_temp.fb('F3 repo needs a README'),  pg_temp.uid('s1@iiit.test'));

-- ---- objections (one of each target kind pending, plus resolved history) ----
INSERT INTO graded_item_issues (raised_by_user_id, paper_submission_id, issue_type, issue_description) VALUES
 (pg_temp.uid('s1@iiit.test'), pg_temp.sub('s1@iiit.test','Attention Is All You Need'), 'submission', 'I think I deserve more');
INSERT INTO graded_item_issues (raised_by_user_id, proposal_id, issue_type, issue_description) VALUES
 (pg_temp.uid('s1@iiit.test'), pg_temp.prop('Efficient fine-tuning'), 'proposal', 'rubric question');
INSERT INTO graded_item_issues (raised_by_user_id, term_paper_id, issue_type, issue_description) VALUES
 (pg_temp.uid('s2@iiit.test'), pg_temp.tp('LoRA study'), 'term_paper', 'collaborator objection');
INSERT INTO graded_item_issues (raised_by_user_id, feedback_id, issue_type, issue_description) VALUES
 (pg_temp.uid('s5@iiit.test'), pg_temp.fb('F5 thoughts'), 'feedback', 'score too low');
INSERT INTO graded_item_issues (raised_by_user_id, paper_submission_id, issue_type, issue_description,
                                issue_status, resolved_by_user_id, resolved_at, resolution_note) VALUES
 (pg_temp.uid('s3@iiit.test'), pg_temp.sub('s3@iiit.test','Attention Is All You Need'), 'submission', 'first objection',
  'resolved', pg_temp.uid('prof@iiit.test'), now(), 'override applied');
INSERT INTO graded_item_issues (raised_by_user_id, paper_submission_id, issue_type, issue_description) VALUES
 (pg_temp.uid('s3@iiit.test'), pg_temp.sub('s3@iiit.test','Attention Is All You Need'), 'submission', 'second objection');

-- ---- audit rows (table is normally empty; just exercising it) --------------
INSERT INTO audit_logs (actor_user_id, actor_role, action_type, entity_type, entity_id, previous_values, new_values, reason) VALUES
 (pg_temp.uid('ta1@iiit.test'),  'TA',        'grade_assigned',       'submission_review', 1, NULL, '{"grade": 8.25}'::jsonb, NULL),
 (pg_temp.uid('prof@iiit.test'), 'professor', 'faculty_override_set', 'submission_review', 3, '{"grade": 4}', '{"override": 7}', 'regraded'),
 (pg_temp.uid('s1@iiit.test'),   'student',   'issue_deleted',        'graded_item_issue', 99, '{"status": "pending"}', NULL, NULL);
