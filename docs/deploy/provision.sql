-- Provisions one environment: the owner and two logins, the four no-login groups, the database
-- and both service schemas. Every right on the project's objects is granted by the migrations to
-- the groups; logins get rights only by membership. It creates nothing of common's: the chain view
-- and the shared routines are common's, and the owner and logins reach them through a membership
-- in common_reader that the admin grants once common is set up (docs/deployment.md). The
-- Resolver's login is not created here; it is onboarded with one GRANT (docs/deployment.md).
-- Run once as the PostgreSQL admin, from the repository root:
--   psql -h <host> -p <port> -U postgres -d postgres -v ON_ERROR_STOP=1 \
--        -v db=grocery-tracker-dev -f docs/deploy/provision.sql
-- psql asks for each login's password; none is written to a file or the shell history.

-- Runs migrations and administration only; no application connects as the owner.
CREATE ROLE "receipts-import_developer" LOGIN;
-- The service.
CREATE ROLE "receipts-import_service" LOGIN;
-- A person at the development workstation: reads and curates, never migrates.
CREATE ROLE "receipts-import_workstation" LOGIN;
\password "receipts-import_developer"
\password "receipts-import_service"
\password "receipts-import_workstation"

-- Groups hold every right, own nothing and cannot connect by themselves.
CREATE ROLE "receipts-import_writer" NOLOGIN;
CREATE ROLE "receipts-import_feed_reader" NOLOGIN;
CREATE ROLE "receipts-import_reader" NOLOGIN;
CREATE ROLE "receipts-import_editor" NOLOGIN;

-- SET FALSE keeps session_user and current_user the login's own name; PostgreSQL 16+ would
-- otherwise default to SET TRUE.
GRANT "receipts-import_writer" TO "receipts-import_service" WITH INHERIT TRUE, SET FALSE;
GRANT "receipts-import_reader", "receipts-import_editor" TO "receipts-import_workstation"
    WITH INHERIT TRUE, SET FALSE;

CREATE DATABASE :"db";
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
-- The owner holds its own CONNECT, so migrations never depend on another project's group;
-- every other login connects through its project group.
GRANT CONNECT ON DATABASE :"db" TO "receipts-import_developer", "receipts-import_writer",
    "receipts-import_feed_reader", "receipts-import_reader", "receipts-import_editor";

\connect :"db"

-- Schema public is reached only through common's group, never by PUBLIC.
REVOKE ALL ON SCHEMA public FROM PUBLIC;
-- The item key migration needs uuid-ossp; it stays an admin-provisioned extension in public.
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" SCHEMA public;

CREATE SCHEMA retail_receipts_import AUTHORIZATION "receipts-import_developer";
CREATE SCHEMA resolver_v1 AUTHORIZATION "receipts-import_developer";
