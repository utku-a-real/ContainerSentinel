BEGIN;

CREATE SCHEMA IF NOT EXISTS reporting;

CREATE TABLE IF NOT EXISTS reporting.reports (
    id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(200) NOT NULL
        CONSTRAINT reports_title_not_blank
	CHECK (title ~ '[^[:space:]]'),
    owner VARCHAR(100) NOT NULL
        CONSTRAINT reports_owner_not_empty
	CHECK (char_length(owner) > 0),
    classification VARCHAR(20) NOT NULL
        CHECK (classification IN (
            'public',
            'internal',
            'confidential'
        )),
    rows INTEGER NOT NULL CHECK (rows >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

GRANT CONNECT ON DATABASE sentinel TO sentinel_app;

GRANT USAGE ON SCHEMA reporting TO sentinel_app;

GRANT SELECT, INSERT
ON TABLE reporting.reports
TO sentinel_app;

REVOKE CONNECT, TEMPORARY
ON DATABASE sentinel FROM PUBLIC;

REVOKE TEMPORARY
ON DATABASE sentinel FROM sentinel_app;

REVOKE USAGE, CREATE
ON SCHEMA public FROM PUBLIC, sentinel_app;

COMMIT;
