"""The admin's provisioning script grants the roles the deployment documents, and only those.

The script runs through psql, which the suite does not drive, so its statements are checked as
text; the privilege test then proves what the migrations grant on top of it.
"""

import re

from tests.conftest import REPO
from tests.privileges import GROUPS, OWNER, SERVICE, WORKSTATION

SCRIPT = (REPO / "docs" / "deploy" / "provision.sql").read_text(encoding="utf-8")
# One statement per entry, comments and psql meta-commands left out.
STATEMENTS = [
    " ".join(s.split())
    for s in re.sub(r"--[^\n]*|^\\[^\n]*", "", SCRIPT, flags=re.MULTILINE).split(";")
    if s.strip()
]


def _quoted(names: tuple[str, ...]) -> list[str]:
    return [f'"{name}"' for name in names]


def test_groups_cannot_log_in_and_logins_can() -> None:
    for group in _quoted(GROUPS):
        assert f"CREATE ROLE {group} NOLOGIN" in STATEMENTS
    for login in _quoted((OWNER, SERVICE, WORKSTATION)):
        assert f"CREATE ROLE {login} LOGIN" in STATEMENTS


def test_every_membership_inherits_and_forbids_set_role() -> None:
    # A membership GRANT names roles, an object GRANT names privileges; catch either spelling.
    privilege = r"(ALL|CONNECT|CREATE|DELETE|EXECUTE|INSERT|SELECT|TEMP|TEMPORARY|UPDATE|USAGE)\b"
    memberships = [s for s in STATEMENTS if re.match(rf"GRANT (?!{privilege})", s)]
    assert memberships == [
        f'GRANT "receipts-import_writer" TO "{SERVICE}" WITH INHERIT TRUE, SET FALSE',
        f'GRANT "receipts-import_reader", "receipts-import_editor" TO "{WORKSTATION}"'
        " WITH INHERIT TRUE, SET FALSE",
    ]


def test_only_the_owner_and_groups_connect_and_no_default_grants_are_set() -> None:
    connect = [s for s in STATEMENTS if re.match(r"GRANT .* ON DATABASE ", s)]
    roles = ", ".join(_quoted((OWNER, *GROUPS)))
    assert connect == [f'GRANT CONNECT ON DATABASE :"db" TO {roles}']
    assert 'REVOKE ALL ON DATABASE :"db" FROM PUBLIC' in STATEMENTS
    assert "REVOKE ALL ON SCHEMA public FROM PUBLIC" in STATEMENTS
    assert not [s for s in STATEMENTS if s.startswith("ALTER DEFAULT")]


def test_both_schemas_belong_to_the_owner() -> None:
    for schema in ("retail_receipts_import", "resolver_v1"):
        assert f'CREATE SCHEMA {schema} AUTHORIZATION "{OWNER}"' in STATEMENTS
