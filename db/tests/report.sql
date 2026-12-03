\echo
\echo '=== FAILURES (should be empty) ==='
SELECT n, area, name, detail FROM t_res WHERE NOT ok AND area NOT LIKE 'GAP:%' ORDER BY n;
\echo
\echo '=== SUMMARY BY AREA ==='
SELECT area, count(*) FILTER (WHERE ok) AS passed, count(*) FILTER (WHERE NOT ok) AS failed
FROM t_res WHERE area NOT LIKE 'GAP:%' GROUP BY area ORDER BY min(n);
\echo
\echo '=== TOTAL ==='
SELECT count(*) AS tests, count(*) FILTER (WHERE ok) AS passed, count(*) FILTER (WHERE NOT ok) AS failed
FROM t_res WHERE area NOT LIKE 'GAP:%';
\echo
\echo '=== GAPS: things the DB allows, so the backend must enforce (allowed=true) ==='
SELECT name, ok AS db_allows, CASE WHEN ok THEN 'backend must enforce' ELSE detail END AS note FROM t_res WHERE area LIKE 'GAP:%' ORDER BY n;
