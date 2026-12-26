BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE reporting.reports
    DROP CONSTRAINT reports_title_not_empty,
    ADD CONSTRAINT reports_title_not_blank
        CHECK (title ~ '[^[:space:]]');

COMMIT;
