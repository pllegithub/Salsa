-- Creates the salsa database and its two login roles on the RDS instance:
--   salsa_reader: SELECT on every table, now and later (the API and the MCP server);
--   salsa_writer: creates the tables, so it owns them and writes to them (the local pipeline).
--
-- Run once, as the instance's master user, from a host inside the VPC:
--
--   psql -v reader_password='<reader password>' -v writer_password='<writer password>' \
--     -f infra/db/bootstrap.sql \
--     "host=<rds-endpoint> dbname=postgres user=<master-user> sslmode=require"

\set ON_ERROR_STOP on

CREATE ROLE salsa_reader LOGIN PASSWORD :'reader_password';
CREATE ROLE salsa_writer LOGIN PASSWORD :'writer_password';

CREATE DATABASE salsa;
REVOKE ALL ON DATABASE salsa FROM PUBLIC;
GRANT CONNECT ON DATABASE salsa TO salsa_reader, salsa_writer;

\connect salsa

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO salsa_reader;
GRANT USAGE, CREATE ON SCHEMA public TO salsa_writer;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO salsa_reader;
-- The master user isn't a superuser on RDS: it sets salsa_writer's default privileges as a member.
GRANT salsa_writer TO CURRENT_USER;
ALTER DEFAULT PRIVILEGES FOR ROLE salsa_writer IN SCHEMA public
    GRANT SELECT ON TABLES TO salsa_reader;
