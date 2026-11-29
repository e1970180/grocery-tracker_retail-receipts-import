"""Global pytest fixtures and configuration."""

import os
import socket
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from retail_receipts_import.migrate import SCHEMA, apply_migrations
from tests.privileges import GROUPS, OWNER

RESOLVER_SCHEMA = "resolver_v1"

# A dedicated variable, never libpq's PG* defaults: those may point at the live srv22 database.
TEST_DSN_VAR = "RRI_TEST_DATABASE_URL"
REPO = Path(__file__).resolve().parents[1]
# Role names are cluster-wide, so a server holding the live database is off limits as a whole.
LIVE_DATABASE = "grocery-tracker-dev"
# The group through which common grants its interface; tests stand in for it on their own server.
COMMON_READER = "common_reader"
# The owner's password on throwaway servers only; CI trusts every login, a local server may not.
OWNER_TEST_PASSWORD = "rri-test-owner"
# Shared routines that migrations call, as the live server deparses them.
PUBLIC_ROUTINES_DIR = REPO / "tests" / "fixtures" / "public_routines"
PUBLIC_ROUTINES = ("unaccent_grocery_tracker", "sanitize_text")
CHAINS_STAND_IN = REPO / "tests" / "fixtures" / "common" / "chains_stand_in.sql"

Conn = psycopg.Connection[tuple[object, ...]]
TOKEN = "123456:telegram-secret-token"
GEMINI_KEY = "gemini-secret-key"
DB_PASSWORD = "db-secret-password"


@pytest.fixture
def rri_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, str]:
    """A valid configuration, isolated from the developer's real `.env` and shell."""
    for name in list(os.environ):
        if name.startswith("RRI_") and name != TEST_DSN_VAR:
            monkeypatch.delenv(name)
    # Settings reads `.env` from the working directory; the repo's holds real tokens.
    monkeypatch.chdir(tmp_path)
    values = {
        "RRI_TELEGRAM_BOT_TOKEN": TOKEN,
        "RRI_GEMINI_API_KEY": GEMINI_KEY,
        "RRI_DB_HOST": "db.example",
        "RRI_DB_NAME": "grocery-tracker-dev",
        "RRI_DB_USER": "writer",
        "RRI_DB_PASSWORD": DB_PASSWORD,
        "RRI_TEXTS_PATH": str(REPO / "texts" / "messages.toml"),
        "RRI_ALLOWED_USER_IDS": "12345",
        "RRI_ADMIN_CHAT_ID": "777",
        "RRI_DATA_DIR": str(tmp_path / "data"),
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


@pytest.fixture(autouse=True)
def block_network(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Block external network connections during unit tests unless marked live or integration."""
    if "live" in request.keywords or "integration" in request.keywords:
        return

    def refused_pg_connect(*args: object, **kwargs: object) -> None:
        raise RuntimeError(
            "PostgreSQL access disabled in unit tests; use @pytest.mark.integration."
        )

    # libpq connects from C, so the socket patch below never sees psycopg.
    monkeypatch.setattr(psycopg, "connect", refused_pg_connect)
    monkeypatch.setattr(psycopg.Connection, "connect", refused_pg_connect)

    real_connect = socket.socket.connect

    def guarded_connect(self: socket.socket, address: tuple[str, int] | str | bytes) -> None:
        host = address[0] if isinstance(address, tuple) else address
        if host in ("127.0.0.1", "localhost", "::1"):
            real_connect(self, address)
            return
        raise RuntimeError(
            f"Network access disabled in unit tests (attempted connection to {host!r}). "
            "Mark test with @pytest.mark.live to allow."
        )

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)


def _refuse_live_server(conn: Conn) -> None:
    """Fails when the server holds the live database: test roles would land in its cluster."""
    found = conn.execute(
        "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (LIVE_DATABASE,)
    ).fetchone()
    if found is not None:
        pytest.fail(f"{TEST_DSN_VAR} reaches a server that holds {LIVE_DATABASE!r}")


def _install_common_stand_in(conn: Conn) -> None:
    """Gives the throwaway database what common provides on the live one, minus the chain view.

    The chain tests build the view inside their own rolled-back transaction. A `common_reader`
    that already exists is reused as it is, because tests never change a role they did not create.
    """
    for name in PUBLIC_ROUTINES:
        path = PUBLIC_ROUTINES_DIR / f"{name}.sql"
        if not path.is_file():
            pytest.fail(f"{path.relative_to(REPO)} is missing")
        conn.execute(path.read_bytes())
    conn.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp" SCHEMA public')
    group = sql.Identifier(COMMON_READER)
    if (
        conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (COMMON_READER,)).fetchone()
        is None
    ):
        conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(group))
    database = sql.Identifier(conn.info.dbname)
    conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, group))
    conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(group))
    conn.execute(
        sql.SQL(
            "GRANT EXECUTE ON FUNCTION public.sanitize_text(text),"
            " public.unaccent_grocery_tracker(text) TO {}"
        ).format(group)
    )


def _create_project_roles(conn: Conn) -> None:
    """Provisions the owner and the groups as the admin does, so migrations meet live conditions.

    Like the live server, PUBLIC may neither connect nor use schema public: every right a test
    login exercises must then come from a group. Roles and memberships that already exist are
    reused unchanged.
    """
    database = sql.Identifier(conn.info.dbname)
    conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database))
    conn.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    owner = conn.execute("SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (OWNER,))
    found = owner.fetchone()
    if found is None:
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(OWNER), sql.Literal(OWNER_TEST_PASSWORD)
            )
        )
    elif not found[0]:
        # Altering it would change a role the tests may not have created.
        pytest.fail(f"{OWNER} exists without LOGIN; recreate the throwaway server")
    for name in GROUPS:
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone() is None:
            conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(name)))
    member = conn.execute(
        "SELECT 1 FROM pg_auth_members"
        " WHERE roleid = quote_ident(%s)::regrole AND member = quote_ident(%s)::regrole",
        (COMMON_READER, OWNER),
    )
    if member.fetchone() is None:
        conn.execute(
            sql.SQL("GRANT {} TO {} WITH INHERIT TRUE, SET FALSE").format(
                sql.Identifier(COMMON_READER), sql.Identifier(OWNER)
            )
        )
    conn.execute(
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            database, sql.SQL(", ").join(sql.Identifier(g) for g in GROUPS)
        )
    )


def _prepare_test_database(conn: Conn) -> None:
    """Runs on an autocommit connection before the test writes anything, stand-in included."""
    _refuse_live_server(conn)
    # Fixtures drop the service schemas; never let them near a project database.
    if "grocery-tracker" in conn.info.dbname:
        pytest.fail(f"{TEST_DSN_VAR} points at {conn.info.dbname!r}, not a throwaway database")
    _install_common_stand_in(conn)
    _create_project_roles(conn)


def apply_as_owner(conn: Conn, directory: Path) -> list[str]:
    """Applies migrations over the owner's own login, as the deployment does.

    A superuser run would hide a missing right and leave the ledger owned by the superuser; a
    real session also proves the owner connects through common_reader. `conn` is the admin's,
    kept in the signature so callers name the database they prepared.
    """
    dsn = make_conninfo(_test_dsn(), user=OWNER, password=OWNER_TEST_PASSWORD)
    with psycopg.connect(dsn, autocommit=True, connect_timeout=10) as owner:
        assert owner.info.dbname == conn.info.dbname
        return apply_migrations(owner, directory)


@contextmanager
def temporary_login(admin: Conn, *groups: str) -> Iterator[Conn]:
    """A new login holding only the given memberships, connected over a real session.

    A real connection, not SET ROLE, so the test also proves CONNECT comes through a group.
    The login is this test's own, so dropping it afterwards touches no one else's role.
    """
    # Roles are cluster-wide and CREATE ROLE has no IF NOT EXISTS, so each login is unique.
    name = f"rri_test_login_{uuid.uuid4().hex[:12]}"
    role = sql.Identifier(name)
    # The local throwaway database checks passwords while CI trusts every login; set one for both.
    password = uuid.uuid4().hex
    admin.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password)))
    try:
        if groups:
            admin.execute(
                sql.SQL("GRANT {} TO {} WITH INHERIT TRUE, SET FALSE").format(
                    sql.SQL(", ").join(sql.Identifier(g) for g in groups), role
                )
            )
        dsn = make_conninfo(_test_dsn(), user=name, password=password)
        with psycopg.connect(dsn, autocommit=True, connect_timeout=10) as conn:
            yield conn
    finally:
        admin.execute(sql.SQL("DROP ROLE {}").format(role))


def _test_dsn() -> str:
    dsn = os.environ.get(TEST_DSN_VAR)
    if not dsn:
        pytest.fail(f"{TEST_DSN_VAR} is not set; integration tests need a test PostgreSQL database")
    return dsn


@pytest.fixture
def migrate_conn() -> Iterator[Conn]:
    """Autocommit connection to the throwaway test database with a fresh service schema."""
    with psycopg.connect(_test_dsn(), autocommit=True, connect_timeout=10) as conn:
        _prepare_test_database(conn)
        conn.execute(f"DROP SCHEMA IF EXISTS {RESOLVER_SCHEMA} CASCADE")
        conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        owner = sql.Identifier(OWNER)
        for schema in (SCHEMA, RESOLVER_SCHEMA):
            conn.execute(
                sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(sql.Identifier(schema), owner)
            )
        yield conn
        conn.execute(f"DROP SCHEMA IF EXISTS {RESOLVER_SCHEMA} CASCADE")
        conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")


@pytest.fixture
def receipts_conn(migrate_conn: Conn) -> Conn:
    """`migrate_conn` with every repo migration applied: the schema the writer runs against."""
    apply_as_owner(migrate_conn, REPO / "migrations")
    return migrate_conn


@pytest.fixture
def pg_conn() -> Iterator[Conn]:
    """Connection to the throwaway test database; fails, not skips, so CI cannot go green empty."""
    with psycopg.connect(_test_dsn(), autocommit=True, connect_timeout=10) as conn:
        _prepare_test_database(conn)
        # From here on a test's writes stay in one transaction that the rollback below discards.
        conn.autocommit = False
        yield conn
        # Leaving the block would commit; a test's uncommitted writes must not outlive it.
        conn.rollback()
