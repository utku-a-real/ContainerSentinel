\getenv app_password APP_DB_PASSWORD

CREATE ROLE sentinel_app
    WITH LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD :'app_password';

\unset app_password
