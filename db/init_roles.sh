#!/bin/bash
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'helpdesk_reader') THEN
            CREATE ROLE helpdesk_reader WITH LOGIN PASSWORD '${POSTGRES_READER_PASSWORD}';
        ELSE
            ALTER ROLE helpdesk_reader WITH LOGIN PASSWORD '${POSTGRES_READER_PASSWORD}';
        END IF;

        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'helpdesk_deleter') THEN
            CREATE ROLE helpdesk_deleter WITH LOGIN PASSWORD '${POSTGRES_DELETER_PASSWORD}';
        ELSE
            ALTER ROLE helpdesk_deleter WITH LOGIN PASSWORD '${POSTGRES_DELETER_PASSWORD}';
        END IF;
    END
    \$\$;

    GRANT CONNECT ON DATABASE "${POSTGRES_DB}" TO helpdesk_reader;
    GRANT USAGE ON SCHEMA public TO helpdesk_reader;
    GRANT SELECT ON companies, employees, leave_balances, it_tickets TO helpdesk_reader;
    REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON companies, employees, leave_balances, it_tickets FROM helpdesk_reader;

    GRANT CONNECT ON DATABASE "${POSTGRES_DB}" TO helpdesk_deleter;
    GRANT USAGE ON SCHEMA public TO helpdesk_deleter;
    GRANT SELECT, DELETE ON companies, employees, leave_balances, it_tickets TO helpdesk_deleter;
    REVOKE INSERT, UPDATE, TRUNCATE ON companies, employees, leave_balances, it_tickets FROM helpdesk_deleter;
EOSQL

if [ "${APP_ENV:-development}" != "production" ] && [ -f /opt/helpdesk/demo_seed.sql ]; then
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /opt/helpdesk/demo_seed.sql
fi

if [ -n "${POSTGRES_TEST_DB:-}" ] && [ "${POSTGRES_TEST_DB}" != "${POSTGRES_DB}" ]; then
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -c "CREATE DATABASE \"${POSTGRES_TEST_DB}\";" || true
fi
