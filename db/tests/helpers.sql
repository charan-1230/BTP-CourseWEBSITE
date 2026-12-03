-- Test helpers (temp objects only; vanish at the end of the session).
-- Included by run_all.sql / purge_admin.sql inside a transaction that is rolled back.

CREATE TEMP TABLE t_res (n serial, area text, name text, ok boolean, detail text);

CREATE FUNCTION pg_temp.rec(a text, nm text, passed boolean, d text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO t_res(area, name, ok, detail) VALUES (a, nm, passed, d);
END $$;

-- The statement must FAIL. `want` (optional) is an SQLSTATE or a constraint name,
-- so a test cannot pass for the wrong reason.
CREATE FUNCTION pg_temp.expect_err(a text, nm text, stmt text, want text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE c text; st text; m text;
BEGIN
    BEGIN
        EXECUTE stmt;
        RAISE EXCEPTION 'no error' USING ERRCODE = 'XX999';
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS c = CONSTRAINT_NAME;
        st := SQLSTATE; m := SQLERRM;
    END;
    IF st = 'XX999' THEN
        PERFORM pg_temp.rec(a, nm, false, 'expected an error but the statement succeeded');
    ELSIF want IS NULL OR st = want OR c = want THEN
        PERFORM pg_temp.rec(a, nm, true, 'rejected: ' || st || ' ' || coalesce(c, left(m, 80)));
    ELSE
        PERFORM pg_temp.rec(a, nm, false, 'wrong error: ' || st || ' ' || coalesce(c, '') || ' / ' || left(m, 80));
    END IF;
END $$;

-- Same, but the failing check is DEFERRABLE: force it at "commit time".
CREATE FUNCTION pg_temp.expect_err_at_commit(a text, nm text, stmt text, want text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE c text; st text; m text;
BEGIN
    BEGIN
        EXECUTE stmt;
        SET CONSTRAINTS ALL IMMEDIATE;
        RAISE EXCEPTION 'no error' USING ERRCODE = 'XX999';
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS c = CONSTRAINT_NAME;
        st := SQLSTATE; m := SQLERRM;
    END;
    SET CONSTRAINTS ALL DEFERRED;
    IF st = 'XX999' THEN
        PERFORM pg_temp.rec(a, nm, false, 'expected an error at commit but none');
    ELSIF want IS NULL OR st = want OR c = want THEN
        PERFORM pg_temp.rec(a, nm, true, 'rejected at commit: ' || st || ' ' || coalesce(c, left(m, 80)));
    ELSE
        PERFORM pg_temp.rec(a, nm, false, 'wrong error: ' || st || ' ' || coalesce(c, '') || ' / ' || left(m, 80));
    END IF;
END $$;

-- The statement must SUCCEED (its effects are kept).
CREATE FUNCTION pg_temp.expect_ok(a text, nm text, stmt text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE m text;
BEGIN
    BEGIN
        EXECUTE stmt;
    EXCEPTION WHEN OTHERS THEN
        m := SQLSTATE || ' ' || SQLERRM;
    END;
    IF m IS NULL THEN PERFORM pg_temp.rec(a, nm, true, 'ok');
    ELSE PERFORM pg_temp.rec(a, nm, false, 'unexpected error: ' || left(m, 120));
    END IF;
END $$;

-- The query must return TRUE.
CREATE FUNCTION pg_temp.expect_true(a text, nm text, q text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE b boolean; m text;
BEGIN
    BEGIN
        EXECUTE q INTO b;
    EXCEPTION WHEN OTHERS THEN
        m := SQLSTATE || ' ' || SQLERRM;
    END;
    IF m IS NOT NULL THEN PERFORM pg_temp.rec(a, nm, false, 'query error: ' || left(m, 120));
    ELSE PERFORM pg_temp.rec(a, nm, coalesce(b, false), CASE WHEN coalesce(b, false) THEN 'true' ELSE 'returned ' || coalesce(b::text, 'NULL') END);
    END IF;
END $$;

-- Lookups by natural key so the test SQL never hard-codes identity values.
CREATE FUNCTION pg_temp.uid(e text, s text DEFAULT 'Monsoon2026') RETURNS bigint LANGUAGE sql AS
$$ SELECT user_id FROM users WHERE lower(email) = lower(e) AND semester = s $$;
CREATE FUNCTION pg_temp.mid(n text) RETURNS bigint LANGUAGE sql AS
$$ SELECT module_id FROM course_modules WHERE module_name = n $$;
CREATE FUNCTION pg_temp.pid(t text) RETURNS bigint LANGUAGE sql AS
$$ SELECT paper_id FROM research_papers WHERE title = t $$;
CREATE FUNCTION pg_temp.dsc(t text) RETURNS bigint LANGUAGE sql AS
$$ SELECT discussion_id FROM discussions WHERE title = t $$;
CREATE FUNCTION pg_temp.cmt(b text) RETURNS bigint LANGUAGE sql AS
$$ SELECT comment_id FROM discussion_comments WHERE body = b $$;
CREATE FUNCTION pg_temp.sub(e text, t text) RETURNS bigint LANGUAGE sql AS
$$ SELECT submission_id FROM paper_submissions
   WHERE student_user_id = pg_temp.uid(e) AND paper_id = pg_temp.pid(t) $$;
CREATE FUNCTION pg_temp.prop(t text) RETURNS bigint LANGUAGE sql AS
$$ SELECT proposal_id FROM proposals WHERE title = t $$;
CREATE FUNCTION pg_temp.tp(t text) RETURNS bigint LANGUAGE sql AS
$$ SELECT term_paper_id FROM term_papers WHERE title = t $$;
CREATE FUNCTION pg_temp.fb(c text) RETURNS bigint LANGUAGE sql AS
$$ SELECT feedback_id FROM feedback WHERE content = c $$;
