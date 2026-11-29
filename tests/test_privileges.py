"""The project's rights match the roles table of docs/deployment.md, and each group can do its job
and nothing else."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

from retail_receipts_import.adapters.postgres.receipts import WriteKind, write_receipt
from retail_receipts_import.domain.receipt import (
    NormalizedReceipt,
    ReceiptLine,
    Settlement,
    SettlementKind,
    telegram_source,
)
from retail_receipts_import.migrate import MigrationError
from tests.conftest import COMMON_READER, REPO, _test_dsn, apply_as_owner, temporary_login
from tests.privileges import (
    EDITOR,
    FEED_READER,
    GROUPS,
    OWNER,
    OWNER_RUN_ROUTINES,
    READER,
    SCHEMA,
    TRIGGER_FUNCTION,
    WRITER,
    actual_privileges,
    compare,
    default_acl_rows,
    existing_roles,
    main,
    memberships,
    report,
    routine_security,
)

pytestmark = pytest.mark.integration

Conn = psycopg.Connection[tuple[object, ...]]

TABLES = ("receipts", "receipt_lines", "receipt_settlements", "receipt_feed")
VIEWS = ("feed", "receipts", "receipt_lines", "receipt_settlements")
LEDGER = f"SELECT * FROM {SCHEMA}.schema_migrations"
PINNED = ["search_path=pg_catalog, pg_temp"]


def _receipt(purchased_at: datetime) -> NormalizedReceipt:
    return NormalizedReceipt(
        payload_version=1,
        chain_id="spar",
        store_name="SPAR",
        purchased_at=purchased_at,
        total=Decimal("3.00"),
        lines=[
            ReceiptLine(printed_text="Kruh", quantity=Decimal(1), printed_amount=Decimal("1.00")),
            ReceiptLine(printed_text="Mlijeko", quantity=Decimal(1), printed_amount=Decimal(2)),
        ],
        settlements=[Settlement(kind=SettlementKind.CARD, printed_text="K", amount=Decimal(3))],
    )


def _store(conn: Conn, minute: int = 0) -> uuid.UUID:
    receipt_id = uuid.uuid7()
    result = write_receipt(
        conn,
        receipt_id,
        _receipt(datetime(2026, 11, 29, 10, minute, tzinfo=UTC)),
        telegram_source(1, minute, "Ana"),
    )
    assert result.kind is WriteKind.STORED
    return receipt_id


def _refused(conn: Conn, statement: str, params: tuple[object, ...] = ()) -> None:
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(statement.encode(), params)


def _events(conn: Conn, receipt_id: uuid.UUID) -> list[object]:
    rows = conn.execute(
        "SELECT event FROM resolver_v1.feed WHERE receipt_id = %s ORDER BY seq", (receipt_id,)
    ).fetchall()
    return [row[0] for row in rows]


def test_catalog_matches_role_matrix(receipts_conn: Conn) -> None:
    missing, extra = compare(receipts_conn)
    assert (missing, extra) == (set(), set())


def test_memberships_inherit_and_never_allow_set_role(receipts_conn: Conn) -> None:
    found = memberships(receipts_conn)
    assert (COMMON_READER, OWNER, True, False) in found
    assert {(inherit, set_) for _, _, inherit, set_ in found} == {(True, False)}


def test_memberships_of_a_temporary_login_are_seen(receipts_conn: Conn) -> None:
    with temporary_login(receipts_conn, WRITER) as login:
        name = login.info.user
        assert (WRITER, name, True, False) in memberships(receipts_conn)
        _, ok = report(set(), set(), [], memberships(receipts_conn), existing_roles(receipts_conn))
        assert not ok


def test_the_server_check_matches_a_migrated_database(
    receipts_conn: Conn, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("RRI_CHECK_DATABASE_URL", _test_dsn())
    assert main() == 0
    assert capsys.readouterr().out.splitlines()[-1] == "matches the matrix"


def test_a_login_without_a_group_cannot_connect(receipts_conn: Conn) -> None:
    name = f"rri_test_login_{uuid.uuid4().hex[:12]}"
    password = uuid.uuid4().hex
    role = sql.Identifier(name)
    receipts_conn.execute(
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password))
    )
    try:
        dsn = make_conninfo(_test_dsn(), user=name, password=password)
        with pytest.raises(psycopg.OperationalError, match="permission denied for database"):
            psycopg.connect(dsn, connect_timeout=10).close()
    finally:
        receipts_conn.execute(sql.SQL("DROP ROLE {}").format(role))


def test_no_default_grants_remain(receipts_conn: Conn) -> None:
    assert default_acl_rows(receipts_conn) == []


def test_a_default_grant_by_the_owner_is_reported(receipts_conn: Conn) -> None:
    # Rolled back: it proves the check above can fail, and leaves no default grant behind.
    with receipts_conn.transaction(force_rollback=True):
        receipts_conn.execute(
            sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT SELECT ON TABLES TO {}").format(
                sql.Identifier(OWNER), sql.Identifier(READER)
            )
        )
        defaults = default_acl_rows(receipts_conn)
        assert defaults == [(OWNER, "")]
        _, ok = report(set(), set(), defaults, set(), set())
        assert not ok
    assert default_acl_rows(receipts_conn) == []


def test_curation_and_item_key_run_as_owner_with_a_pinned_path(receipts_conn: Conn) -> None:
    security = routine_security(receipts_conn)
    for routine in OWNER_RUN_ROUTINES:
        assert security[routine] == (True, PINNED), routine
    assert security[TRIGGER_FUNCTION] == (False, None)


def test_groups_cannot_log_in_and_own_nothing(receipts_conn: Conn) -> None:
    rows = receipts_conn.execute(
        "SELECT r.rolname, r.rolcanlogin,"
        " EXISTS (SELECT 1 FROM pg_shdepend s WHERE s.refobjid = r.oid AND s.deptype = 'o')"
        " FROM pg_roles r WHERE r.rolname = ANY(%s)",
        (list(GROUPS),),
    ).fetchall()
    assert sorted(rows) == sorted((group, False, False) for group in GROUPS)


def test_owner_connects_only_through_common_reader(receipts_conn: Conn) -> None:
    row = receipts_conn.execute(
        "SELECT has_database_privilege(%s, current_database(), 'CONNECT')", (OWNER,)
    ).fetchone()
    assert row == (True,)
    assert not any(grantee == OWNER for grantee, *_ in actual_privileges(receipts_conn))


def test_an_extra_right_is_reported(receipts_conn: Conn) -> None:
    with receipts_conn.transaction(force_rollback=True):
        receipts_conn.execute(
            sql.SQL("GRANT DELETE ON {}.receipts TO {}").format(
                sql.Identifier(SCHEMA), sql.Identifier(WRITER)
            )
        )
        missing, extra = compare(receipts_conn)
        assert missing == set()
        assert extra == {(WRITER, f"table {SCHEMA}.receipts", "DELETE", False)}
    assert compare(receipts_conn) == (set(), set())


def test_migration_fails_where_a_group_is_missing(migrate_conn: Conn, tmp_path: Path) -> None:
    for migration in sorted((REPO / "migrations").glob("000[1-8]_*.sql")):
        (tmp_path / migration.name).write_bytes(migration.read_bytes())
    apply_as_owner(migrate_conn, tmp_path)
    before = actual_privileges(migrate_conn)
    grants = (REPO / "migrations" / "0009_group_grants.sql").read_text(encoding="utf-8")
    absent = f"rri_test_absent_{uuid.uuid4().hex[:12]}"
    (tmp_path / "0009_group_grants.sql").write_text(
        grants.replace(EDITOR, absent), encoding="utf-8"
    )

    with pytest.raises(MigrationError, match="0009_group_grants.sql"):
        apply_as_owner(migrate_conn, tmp_path)

    ledger = migrate_conn.execute(f"SELECT max(version) FROM {SCHEMA}.schema_migrations")
    assert ledger.fetchone() == (8,)
    assert actual_privileges(migrate_conn) == before


def test_service_stores_receipts_and_nothing_more(receipts_conn: Conn) -> None:
    with temporary_login(receipts_conn, WRITER, COMMON_READER) as service:
        receipt_id = _store(service)
        keys = receipts_conn.execute(
            f"SELECT item_key = {SCHEMA}.item_key('spar', printed_text)"
            f" FROM {SCHEMA}.receipt_lines WHERE receipt_id = %s",
            (receipt_id,),
        ).fetchall()
        assert keys == [(True,), (True,)]

        _refused(service, f"UPDATE {SCHEMA}.receipts SET buyer_name = 'X'")
        _refused(service, f"DELETE FROM {SCHEMA}.receipts")
        _refused(service, f"SELECT * FROM {SCHEMA}.receipt_lines")
        _refused(service, LEDGER)
        _refused(service, "SELECT * FROM resolver_v1.feed")
        _refused(service, f"CALL {SCHEMA}.delete_receipt(%s)", (receipt_id,))


def test_feed_reader_reads_the_views_only(receipts_conn: Conn) -> None:
    receipt_id = _store(receipts_conn)
    with temporary_login(receipts_conn, FEED_READER) as feed_reader:
        for view in VIEWS:
            rows = feed_reader.execute(
                sql.SQL("SELECT count(*) > 0 FROM resolver_v1.{} WHERE receipt_id = %s").format(
                    sql.Identifier(view)
                ),
                (receipt_id,),
            ).fetchone()
            assert rows == (True,), view
        for table in TABLES:
            _refused(feed_reader, f"SELECT * FROM {SCHEMA}.{table}")
        _refused(feed_reader, LEDGER)


def test_reader_reads_but_never_writes(receipts_conn: Conn) -> None:
    receipt_id = _store(receipts_conn)
    with temporary_login(receipts_conn, READER) as reader:
        for relation in [f"{SCHEMA}.{t}" for t in TABLES] + [f"resolver_v1.{v}" for v in VIEWS]:
            row = reader.execute(
                f"SELECT count(*) > 0 FROM {relation} WHERE receipt_id = %s".encode(), (receipt_id,)
            ).fetchone()
            assert row == (True,), relation
        _refused(reader, LEDGER)
        _refused(
            reader,
            f"INSERT INTO {SCHEMA}.receipt_feed (receipt_id, event) VALUES (%s, 'stored')",
            (uuid.uuid7(),),
        )
        _refused(
            reader,
            f"CALL {SCHEMA}.update_line_printed_text(%s, 1, 'X')",
            (receipt_id,),
        )


def test_editor_curates_through_the_procedures_only(receipts_conn: Conn) -> None:
    by_id, by_key = _store(receipts_conn, minute=1), _store(receipts_conn, minute=2)
    with temporary_login(receipts_conn, READER, EDITOR) as editor:
        line = editor.execute(
            f"SELECT line_id FROM {SCHEMA}.receipt_lines WHERE receipt_id = %s AND line_no = 1",
            (by_id,),
        ).fetchone()
        assert line is not None
        editor.execute(f"CALL {SCHEMA}.update_line_printed_text(%s, %s)", (line[0], "Kruh bijeli"))
        editor.execute(f"CALL {SCHEMA}.update_line_printed_text(%s, 2, %s)", (by_key, "Mlijeko 1L"))
        # Read as the superuser: the corrected lines carry the key of their new text.
        corrected = receipts_conn.execute(
            f"SELECT printed_text, item_key = {SCHEMA}.item_key('spar', printed_text)"
            f" FROM {SCHEMA}.receipt_lines"
            " WHERE (receipt_id, line_no) IN ((%s, 1), (%s, 2)) ORDER BY printed_text",
            (by_id, by_key),
        ).fetchall()
        assert corrected == [("Kruh bijeli", True), ("Mlijeko 1L", True)]

        _refused(editor, f"UPDATE {SCHEMA}.receipt_lines SET printed_text = 'X'")
        _refused(editor, f"DELETE FROM {SCHEMA}.receipts")

        editor.execute(f"CALL {SCHEMA}.delete_receipt(%s)", (by_id,))
        editor.execute(
            f"CALL {SCHEMA}.delete_receipt('spar', %s)",
            (datetime(2026, 11, 29, 10, 2, tzinfo=UTC),),
        )
        assert _events(editor, by_id) == ["stored", "corrected", "deleted"]
        assert _events(editor, by_key) == ["stored", "corrected", "deleted"]
        remaining = editor.execute(
            f"SELECT count(*) FROM {SCHEMA}.receipts WHERE receipt_id = ANY(%s)",
            ([by_id, by_key],),
        ).fetchone()
        assert remaining == (0,)


@pytest.mark.parametrize("group", GROUPS)
def test_a_member_cannot_switch_into_its_group(receipts_conn: Conn, group: str) -> None:
    with (
        temporary_login(receipts_conn, group) as login,
        pytest.raises(errors.InsufficientPrivilege),
    ):
        login.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(group)))
