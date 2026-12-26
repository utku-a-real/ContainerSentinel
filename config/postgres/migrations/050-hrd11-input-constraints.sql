BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE reporting.reports
    ADD CONSTRAINT reports_title_not_empty
        CHECK (char_length(title) > 0),
    ADD CONSTRAINT reports_owner_not_empty
        CHECK (char_length(owner) > 0);

COMMIT;
