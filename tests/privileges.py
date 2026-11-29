"""The project's privileges as the roles table of docs/deployment.md states them, and as the
catalog reports them.

Shared by the privilege test and by the check of a provisioned server, so both compare against
one literal table. The check only reads; run it from a full clone with an admin DSN:
    RRI_CHECK_DATABASE_URL=... uv run python -m tests.privileges
"""

import os
import sys
from typing import Any

import psycopg

OWNER = "receipts-import_developer"
WRITER = "receipts-import_writer"
FEED_READER = "receipts-import_feed_reader"
READER = "receipts-import_reader"
EDITOR = "receipts-import_editor"
SERVICE = "receipts-import_service"
WORKSTATION = "receipts-import_workstation"
RESOLVER_LOGIN = "resolver_dev_reader"
COMMON_READER = "common_reader"
GROUPS = (WRITER, FEED_READER, READER, EDITOR)

SCHEMA = "retail_receipts_import"
RESOLVER_SCHEMA = "resolver_v1"

# (grantee, object, privilege, grantable)
Privilege = tuple[str, str, str, bool]

_TABLES = ("receipts", "receipt_lines", "receipt_settlements", "receipt_feed")
_VIEWS = tuple(f"view {RESOLVER_SCHEMA}.{name}" for name in _TABLES[:3]) + (
    f"view {RESOLVER_SCHEMA}.feed",
)
_PROCEDURES = (
    f"procedure {SCHEMA}.delete_receipt(uuid)",
    f"procedure {SCHEMA}.delete_receipt(text, timestamp with time zone)",
    f"procedure {SCHEMA}.update_line_printed_text(uuid, text)",
    f"procedure {SCHEMA}.update_line_printed_text(uuid, integer, text)",
)
ITEM_KEY = f"function {SCHEMA}.item_key(text, text)"
TRIGGER_FUNCTION = f"function {SCHEMA}.set_receipt_line_item_key()"
OWNER_RUN_ROUTINES = (ITEM_KEY, *_PROCEDURES)


def _expected() -> frozenset[Privilege]:
    # The owner's CONNECT is its only right of its own: the database is the admin's, not ours.
    rows: set[Privilege] = {(role, "database", "CONNECT", False) for role in (OWNER, *GROUPS)}
    for group in (WRITER, READER, EDITOR):
        rows.add((group, f"schema {SCHEMA}", "USAGE", False))
    for group in (FEED_READER, READER):
        rows.add((group, f"schema {RESOLVER_SCHEMA}", "USAGE", False))
        rows.update((group, view, "SELECT", False) for view in _VIEWS)
    rows.add((WRITER, f"table {SCHEMA}.receipts", "SELECT", False))
    rows.update((WRITER, f"table {SCHEMA}.{t}", "INSERT", False) for t in _TABLES)
    rows.add((WRITER, f"sequence {SCHEMA}.receipt_feed_seq_seq", "USAGE", False))
    rows.add((WRITER, ITEM_KEY, "EXECUTE", False))
    rows.update((READER, f"table {SCHEMA}.{t}", "SELECT", False) for t in _TABLES)
    rows.update((EDITOR, procedure, "EXECUTE", False) for procedure in _PROCEDURES)
    return frozenset(rows)


EXPECTED = _expected()

# (group, member) for every membership of the table; each is INHERIT TRUE, SET FALSE.
EXPECTED_MEMBERSHIPS = frozenset(
    {
        (COMMON_READER, OWNER),
        (WRITER, SERVICE),
        (COMMON_READER, SERVICE),
        (READER, WORKSTATION),
        (EDITOR, WORKSTATION),
        (COMMON_READER, WORKSTATION),
        (FEED_READER, RESOLVER_LOGIN),
    }
)

# One row per right held on the database, schema public, the project schemas, and every
# relation, column and routine in them. An object's owner holds its rights implicitly, so those
# rows are left out; extension members are the admin's, not the project's. On the database and
# schema public only project roles and PUBLIC count, because common grants there too.
_ACTUAL = r"""
WITH acl AS (
    SELECT 'shared' AS scope, 'database' AS object, d.datdba AS owner, a.*
    FROM pg_database d, aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a
    WHERE d.datname = current_database()
  UNION ALL
    SELECT CASE n.nspname WHEN 'public' THEN 'shared' ELSE 'project' END,
           format('schema %%s', n.nspname), n.nspowner, a.*
    FROM pg_namespace n, aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a
    WHERE n.nspname IN ('public', %(schema)s, %(resolver)s)
  UNION ALL
    SELECT 'project',
           format('%%s %%s.%%s',
                  CASE c.relkind WHEN 'S' THEN 'sequence' WHEN 'v' THEN 'view'
                                 WHEN 'm' THEN 'materialized view' ELSE 'table' END,
                  n.nspname, c.relname),
           c.relowner, a.*
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace,
    aclexplode(coalesce(c.relacl,
                        acldefault((CASE c.relkind WHEN 'S' THEN 's' ELSE 'r' END)::"char",
                                   c.relowner))) a
    WHERE n.nspname IN (%(schema)s, %(resolver)s)
      AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')
      AND NOT EXISTS (SELECT 1 FROM pg_depend e
                      WHERE e.classid = 'pg_class'::regclass AND e.objid = c.oid
                        AND e.deptype = 'e')
  UNION ALL
    SELECT 'project', format('column %%s.%%s.%%s', n.nspname, c.relname, att.attname),
           c.relowner, a.*
    FROM pg_attribute att
    JOIN pg_class c ON c.oid = att.attrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace,
    aclexplode(att.attacl) a
    WHERE n.nspname IN (%(schema)s, %(resolver)s) AND att.attnum > 0 AND NOT att.attisdropped
  UNION ALL
    SELECT 'project',
           format('%%s %%s.%%s(%%s)',
                  CASE p.prokind WHEN 'p' THEN 'procedure' ELSE 'function' END,
                  n.nspname, p.proname, oidvectortypes(p.proargtypes)),
           p.proowner, a.*
    FROM pg_proc p
    JOIN pg_namespace n ON n.oid = p.pronamespace,
    aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a
    WHERE n.nspname IN (%(schema)s, %(resolver)s)
      AND NOT EXISTS (SELECT 1 FROM pg_depend e
                      WHERE e.classid = 'pg_proc'::regclass AND e.objid = p.oid
                        AND e.deptype = 'e')
)
SELECT CASE acl.grantee WHEN 0 THEN 'PUBLIC' ELSE r.rolname END,
       acl.object, acl.privilege_type, acl.is_grantable
FROM acl
LEFT JOIN pg_roles r ON r.oid = acl.grantee
WHERE acl.grantee <> acl.owner
  AND (acl.scope = 'project'
       OR acl.grantee = 0
       OR r.rolname LIKE 'receipts-import\_%%'
       OR r.rolname = %(resolver_login)s)
"""

_PARAMS = {"schema": SCHEMA, "resolver": RESOLVER_SCHEMA, "resolver_login": RESOLVER_LOGIN}


def actual_privileges(conn: psycopg.Connection[Any]) -> frozenset[Privilege]:
    """Every right the catalog shows within the matrix's scope, implicit owner rights excluded."""
    rows = conn.execute(_ACTUAL, _PARAMS).fetchall()
    return frozenset((str(g), str(o), str(p), bool(x)) for g, o, p, x in rows)


Membership = tuple[str, str, bool, bool]


def memberships(conn: psycopg.Connection[Any]) -> set[Membership]:
    """(group, member, inherit, set) for every membership this project grants.

    That is any membership in a project role, and a project role's membership in common_reader.
    A login's memberships in other projects' groups are theirs to judge, not this check's.
    """
    rows = conn.execute(
        r"SELECT g.rolname, m.rolname, am.inherit_option, am.set_option"
        r" FROM pg_auth_members am"
        r" JOIN pg_roles g ON g.oid = am.roleid"
        r" JOIN pg_roles m ON m.oid = am.member"
        r" WHERE g.rolname LIKE 'receipts-import\_%%'"
        r" OR (g.rolname = %s AND m.rolname LIKE 'receipts-import\_%%')",
        (COMMON_READER,),
    ).fetchall()
    return {(str(g), str(m), bool(i), bool(s)) for g, m, i, s in rows}


def existing_roles(conn: psycopg.Connection[Any]) -> set[str]:
    """The roles of the membership table that exist on this server."""
    names = sorted({name for pair in EXPECTED_MEMBERSHIPS for name in pair})
    rows = conn.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", (names,))
    return {str(row[0]) for row in rows.fetchall()}


def default_acl_rows(conn: psycopg.Connection[Any]) -> list[tuple[str, str]]:
    """Default grants set by a project role or inside a project schema; none should exist."""
    rows = conn.execute(
        r"SELECT r.rolname, coalesce(n.nspname, '')"
        r" FROM pg_default_acl d"
        r" JOIN pg_roles r ON r.oid = d.defaclrole"
        r" LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace"
        r" WHERE r.rolname LIKE 'receipts-import\_%%' OR n.nspname IN (%s, %s)",
        (SCHEMA, RESOLVER_SCHEMA),
    ).fetchall()
    return [(str(role), str(schema)) for role, schema in rows]


def routine_security(conn: psycopg.Connection[Any]) -> dict[str, tuple[bool, list[str] | None]]:
    """Each project routine's SECURITY DEFINER flag and its pinned settings."""
    rows = conn.execute(
        "SELECT format('%%s %%s.%%s(%%s)',"
        " CASE p.prokind WHEN 'p' THEN 'procedure' ELSE 'function' END,"
        " n.nspname, p.proname, oidvectortypes(p.proargtypes)),"
        " p.prosecdef, p.proconfig"
        " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
        " WHERE n.nspname = %s",
        (SCHEMA,),
    ).fetchall()
    return {str(name): (bool(definer), config) for name, definer, config in rows}


def compare(conn: psycopg.Connection[Any]) -> tuple[set[Privilege], set[Privilege]]:
    """(missing, extra) against the matrix; both empty when the catalog matches it."""
    actual = actual_privileges(conn)
    return set(EXPECTED - actual), set(actual - EXPECTED)


def report(
    missing: set[Privilege],
    extra: set[Privilege],
    defaults: list[tuple[str, str]],
    found: set[Membership],
    roles: set[str],
) -> tuple[list[str], bool]:
    """The check's lines and verdict. A login not created yet is no missing membership."""
    pairs = {(group, member) for group, member, _, _ in found}
    absent = {p for p in EXPECTED_MEMBERSHIPS - pairs if p[0] in roles and p[1] in roles}
    lines = [f"missing: {row}" for row in sorted(missing)]
    lines += [f"extra: {row}" for row in sorted(extra)]
    lines += [f"default grant: {row}" for row in defaults]
    lines += [f"missing membership: {member} in {group}" for group, member in sorted(absent)]
    unexpected = []
    for group, member, inherit, set_ in sorted(found):
        line = f"membership: {member} in {group} inherit={inherit} set={set_}"
        if (group, member) not in EXPECTED_MEMBERSHIPS:
            unexpected.append(line)
            line += " (not in the table)"
        elif (inherit, set_) != (True, False):
            unexpected.append(line)
        lines.append(line)
    ok = not (missing or extra or defaults or absent or unexpected)
    lines.append("matches the matrix" if ok else "DIFFERS from the matrix")
    return lines, ok


def main() -> int:
    """Prints every difference from the matrix; the DSN is never printed."""
    dsn = os.environ.get("RRI_CHECK_DATABASE_URL")
    if not dsn:
        print("RRI_CHECK_DATABASE_URL is not set")
        return 2
    # The server enforces read-only: psycopg's read_only does not apply to autocommit sessions.
    options = "-c default_transaction_read_only=on"
    with psycopg.connect(dsn, autocommit=True, connect_timeout=10, options=options) as conn:
        missing, extra = compare(conn)
        lines, ok = report(
            missing, extra, default_acl_rows(conn), memberships(conn), existing_roles(conn)
        )
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
