BEGIN;

DO $$
DECLARE
    t RECORD;
    observed TEXT;
BEGIN
    FOR t IN
        SELECT * FROM (VALUES
            ('Minimum boundary', 'X', 'test-owner', 'public', 0::bigint, '00000'),
            ('Maximum boundary', repeat('X', 200), repeat('Y', 100),
                'internal', 2147483647, '00000'),
            ('Empty title', '', 'test-owner', 'public', 1, '23514'),
            ('Oversized title', repeat('X', 201), 'test-owner',
                'public', 1, '22001'),
            ('Empty owner', 'Test', '', 'public', 1, '23514'),
            ('Oversized owner', 'Test', repeat('Y', 101),
                'public', 1, '22001'),
            ('Invalid classification', 'Test', 'test-owner',
                'unknown', 1, '23514'),
            ('Negative rows', 'Test', 'test-owner', 'public', -1, '23514'),
            ('Integer overflow', 'Test', 'test-owner',
                'public', 2147483648, '22003'),
            ('Null title', NULL::text, 'test-owner', 'public', 1, '23502'),
	    ('Blank title', E' \t\n', 'test-owner', 'public', 1, '23514')
        ) AS cases(label, title, owner, classification, rows, expected)
    LOOP
        observed := '00000';

        BEGIN
            INSERT INTO reporting.reports
                (id, title, owner, classification, rows)
            VALUES (
                'HRD11-' || gen_random_uuid()::text,
                t.title,
                t.owner,
                t.classification,
                t.rows::integer
            );
        EXCEPTION WHEN OTHERS THEN
            GET STACKED DIAGNOSTICS observed = RETURNED_SQLSTATE;
        END;

        IF observed <> t.expected THEN
            RAISE EXCEPTION '% expected %, received %',
                t.label, t.expected, observed;
        END IF;

        RAISE NOTICE 'PASS: % | SQLSTATE=%', t.label, observed;
    END LOOP;

    RAISE NOTICE 'SUCCESS: 11 database checks passed';
END
$$;

ROLLBACK;
