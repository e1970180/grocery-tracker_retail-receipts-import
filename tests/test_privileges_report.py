"""The server check's verdict, judged from catalog rows alone so it runs without PostgreSQL."""

from tests.privileges import (
    COMMON_READER,
    EXPECTED_MEMBERSHIPS,
    OWNER,
    READER,
    SCHEMA,
    SERVICE,
    WRITER,
    Membership,
    report,
)

ALL_ROLES = {name for pair in EXPECTED_MEMBERSHIPS for name in pair}
SAFE: set[Membership] = {(group, member, True, False) for group, member in EXPECTED_MEMBERSHIPS}


def _ok(
    found: set[Membership],
    roles: set[str] = ALL_ROLES,
    defaults: list[tuple[str, str]] | None = None,
) -> bool:
    return report(set(), set(), defaults or [], found, roles)[1]


def test_the_full_table_with_safe_memberships_matches() -> None:
    lines, ok = report(set(), set(), [], SAFE, ALL_ROLES)
    assert ok
    assert lines[-1] == "matches the matrix"


def test_a_membership_that_allows_set_role_differs() -> None:
    found = (SAFE - {(WRITER, SERVICE, True, False)}) | {(WRITER, SERVICE, True, True)}
    assert not _ok(found)


def test_a_membership_without_inherit_differs() -> None:
    found = (SAFE - {(WRITER, SERVICE, True, False)}) | {(WRITER, SERVICE, False, False)}
    assert not _ok(found)


def test_a_lost_membership_differs() -> None:
    lines, ok = report(set(), set(), [], SAFE - {(WRITER, SERVICE, True, False)}, ALL_ROLES)
    assert not ok
    assert f"missing membership: {SERVICE} in {WRITER}" in lines


def test_a_membership_outside_the_table_differs() -> None:
    lines, ok = report(set(), set(), [], SAFE | {(READER, SERVICE, True, False)}, ALL_ROLES)
    assert not ok
    assert any(line.endswith("(not in the table)") for line in lines)


def test_a_login_not_created_yet_is_no_missing_membership() -> None:
    found = {(COMMON_READER, OWNER, True, False)}
    assert _ok(found, roles={OWNER, COMMON_READER, WRITER})


def test_a_default_grant_differs() -> None:
    assert not _ok(SAFE, defaults=[(OWNER, SCHEMA)])


def test_a_missing_or_extra_right_differs() -> None:
    right = (WRITER, f"table {SCHEMA}.receipts", "DELETE", False)
    assert not report({right}, set(), [], SAFE, ALL_ROLES)[1]
    assert not report(set(), {right}, [], SAFE, ALL_ROLES)[1]
