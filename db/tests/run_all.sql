-- Run from the repo root as the APPLICATION role:
--   PGPASSWORD=user psql -h localhost -U general_user -d course -X -f db/tests/run_all.sql
-- Everything happens in one transaction that is ROLLED BACK at the end.
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
\o /dev/null
\i db/tests/helpers.sql
\i db/tests/seed.sql
\i db/tests/features.sql
\o
\i db/tests/report.sql
ROLLBACK;
