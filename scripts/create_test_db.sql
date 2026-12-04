-- Creates (or fixes) the separate database used by pytest. Run as the postgres superuser:
--   Linux/macOS:  sudo -u postgres psql -f scripts/create_test_db.sql
--   Windows:      psql -U postgres -f scripts/create_test_db.sql
-- Safe to re-run. The tests wipe and rebuild the tables in this database. Never point them at `course`.
SELECT 'CREATE DATABASE course_test OWNER admin'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'course_test') \gexec
\connect course_test
ALTER SCHEMA public OWNER TO admin;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO general_user;
