"""The test database guard, checked without a server so it also runs where PostgreSQL is absent."""

from dataclasses import dataclass, field
from typing import Any, cast

import psycopg
import pytest
from psycopg import sql

from tests.conftest import (
    COMMON_READER,
    LIVE_DATABASE,
    TEST_DSN_VAR,
    Conn,
    _install_common_stand_in,
    _prepare_test_database,
)
from tests.privileges import GROUPS, OWNER


@dataclass
class _Info:
    dbname: str


@dataclass
class _Result:
    row: tuple[Any, ...] | None

    def fetchone(self) -> tuple[Any, ...] | None:
        return self.row


@dataclass
class _RecordingConnection:
    """Answers catalog lookups from fixed sets and records every statement it is given."""

    databases: set[str] = field(default_factory=set)
    roles: set[str] = field(default_factory=set)
    nologin: set[str] = field(default_factory=set)
    members: set[tuple[str, str]] = field(default_factory=set)
    dbname: str = "rri_test"
    statements: list[str] = field(default_factory=list)
    autocommit: bool = True

    @property
    def info(self) -> _Info:
        return _Info(self.dbname)

    def __enter__(self) -> _RecordingConnection:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, query: object, params: tuple[Any, ...] = ()) -> _Result:
        text = query.as_string() if isinstance(query, sql.Composable) else str(query)
        self.statements.append(text)
        if "pg_database" in text:
            return _Result((1,) if params[0] in self.databases else None)
        if "pg_auth_members" in text:
            return _Result((1,) if (params[0], params[1]) in self.members else None)
        if "pg_roles" in text:
            name = params[0]
            return _Result((name not in self.nologin,) if name in self.roles else None)
        return _Result(None)


def _prepare(conn: _RecordingConnection) -> None:
    _prepare_test_database(cast(Conn, conn))


def test_server_with_live_database_is_refused_before_any_other_statement() -> None:
    conn = _RecordingConnection(databases={LIVE_DATABASE, "rri_test"})
    with pytest.raises(pytest.fail.Exception, match=LIVE_DATABASE):
        _prepare(conn)
    assert len(conn.statements) == 1
    assert "pg_database" in conn.statements[0]


@pytest.mark.parametrize("fixture", ["migrate_conn", "pg_conn"])
def test_fixtures_refuse_live_server_before_any_other_statement(
    fixture: str, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn = _RecordingConnection(databases={LIVE_DATABASE})
    monkeypatch.setenv(TEST_DSN_VAR, "postgresql://unused")
    monkeypatch.setattr(psycopg, "connect", lambda *args, **kwargs: conn)
    with pytest.raises(pytest.fail.Exception, match=LIVE_DATABASE):
        request.getfixturevalue(fixture)
    assert len(conn.statements) == 1
    assert "pg_database" in conn.statements[0]


def test_project_database_name_is_refused_before_any_write() -> None:
    conn = _RecordingConnection(dbname="grocery-tracker-test")
    with pytest.raises(pytest.fail.Exception, match="not a throwaway database"):
        _prepare(conn)
    assert len(conn.statements) == 1


def test_missing_group_is_created_without_login() -> None:
    conn = _RecordingConnection()
    _prepare(conn)
    assert "pg_database" in conn.statements[0]
    assert f'CREATE ROLE "{COMMON_READER}" NOLOGIN' in conn.statements


def test_existing_group_is_reused_not_changed() -> None:
    conn = _RecordingConnection(roles={COMMON_READER})
    _install_common_stand_in(cast(Conn, conn))
    changes = [
        s for s in conn.statements if s.startswith(("CREATE ROLE", "ALTER ROLE", "DROP ROLE"))
    ]
    assert changes == []
    assert f'GRANT USAGE ON SCHEMA public TO "{COMMON_READER}"' in conn.statements


def test_missing_project_roles_are_created_and_only_the_owner_logs_in() -> None:
    conn = _RecordingConnection(roles={COMMON_READER})
    _prepare(conn)
    for name in GROUPS:
        assert f'CREATE ROLE "{name}" NOLOGIN' in conn.statements
    assert [s for s in conn.statements if s.startswith(f'CREATE ROLE "{OWNER}" LOGIN PASSWORD ')]


def test_an_owner_that_cannot_log_in_is_refused_not_altered() -> None:
    conn = _RecordingConnection(roles={COMMON_READER, OWNER}, nologin={OWNER})
    with pytest.raises(pytest.fail.Exception, match="recreate the throwaway server"):
        _prepare(conn)
    assert not [s for s in conn.statements if s.startswith("ALTER ROLE")]


def test_existing_project_roles_and_memberships_are_reused_not_changed() -> None:
    conn = _RecordingConnection(
        roles={COMMON_READER, OWNER, *GROUPS}, members={(COMMON_READER, OWNER)}
    )
    _prepare(conn)
    changes = ("CREATE ROLE", "ALTER ROLE", "DROP ROLE", f'GRANT "{COMMON_READER}"')
    assert [s for s in conn.statements if s.startswith(changes)] == []


def test_public_loses_connect_and_schema_public_as_on_the_live_server() -> None:
    conn = _RecordingConnection()
    _prepare(conn)
    assert 'REVOKE ALL ON DATABASE "rri_test" FROM PUBLIC' in conn.statements
    assert "REVOKE ALL ON SCHEMA public FROM PUBLIC" in conn.statements
    roles = ", ".join(f'"{r}"' for r in (OWNER, *GROUPS))
    assert f'GRANT CONNECT ON DATABASE "rri_test" TO {roles}' in conn.statements
    assert f'GRANT "{COMMON_READER}" TO "{OWNER}" WITH INHERIT TRUE, SET FALSE' in conn.statements
