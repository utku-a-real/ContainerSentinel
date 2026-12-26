SELECT current_user, session_user, current_database();

SELECT count(*) AS reports_before
FROM reporting.reports;

BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

DO $test$
DECLARE
    test_case RECORD;
    passed INTEGER := 0;
    test_id TEXT := 'RPT-' ||
        replace(gen_random_uuid()::text, '-', '');
BEGIN
    IF current_user <> 'sentinel_app'
       OR session_user <> 'sentinel_app' THEN
        RAISE EXCEPTION 'Incorrect test identity';
    END IF;

    -- Positive tests
    PERFORM 1 FROM reporting.reports LIMIT 1;

    RAISE NOTICE 'PASS: SELECT permitted';
    passed := passed + 1;

    INSERT INTO reporting.reports
        (id, title, owner, classification, rows)
    VALUES
        (test_id, 'HRD14 permission validation',
         'principal:00000000000000000000000000000000',
         'internal', 0);

    RAISE NOTICE 'PASS: INSERT permitted';
    passed := passed + 1;

    -- Negative tests
    FOR test_case IN
        SELECT * FROM (
            VALUES
                ('UPDATE',
                 'UPDATE reporting.reports SET rows = 0 WHERE false'),

                ('DELETE',
                 'DELETE FROM reporting.reports WHERE false'),

                ('TRUNCATE',
                 'TRUNCATE TABLE reporting.reports'),

                ('CREATE reporting table',
                 'CREATE TABLE reporting.cs_hrd14_probe (id integer)'),

                ('CREATE public table',
                 'CREATE TABLE public.cs_hrd14_probe (id integer)'),

                ('CREATE temporary table',
                 'CREATE TEMP TABLE cs_hrd14_probe (id integer)'),

                ('CREATE schema',
                 'CREATE SCHEMA cs_hrd14_probe'),

                ('CREATE role',
                 'CREATE ROLE cs_hrd14_probe NOLOGIN')
        ) AS cases(label, statement)
    LOOP
        BEGIN
            EXECUTE test_case.statement;

            RAISE EXCEPTION
                'FAIL: % unexpectedly permitted',
                test_case.label;

        EXCEPTION
            WHEN insufficient_privilege THEN
                RAISE NOTICE
                    'PASS: % denied | SQLSTATE=%',
                    test_case.label, SQLSTATE;

                passed := passed + 1;
        END;
    END LOOP;

    RAISE NOTICE 'SUCCESS: % privilege checks passed', passed;
END;
$test$;

ROLLBACK;

SELECT count(*) AS reports_after
FROM reporting.reports;
