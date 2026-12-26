BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

GRANT CONNECT ON DATABASE sentinel TO sentinel_app;

REVOKE CONNECT, TEMPORARY
ON DATABASE sentinel FROM PUBLIC;

REVOKE TEMPORARY
ON DATABASE sentinel FROM sentinel_app;

REVOKE USAGE, CREATE
ON SCHEMA public FROM PUBLIC, sentinel_app;

COMMIT;
