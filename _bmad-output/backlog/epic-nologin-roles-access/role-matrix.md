# Role matrix

Names confirmed by the owner on 2026-11-28.

## Roles

| Role | Kind | Replaces | Member of |
| --- | --- | --- | --- |
| `receipts-import_developer` | login, owner of both schemas, runs migrations | `rri_dev_owner` | `common_reader` |
| `receipts-import_writer` | group | direct grants of `rri_dev_writer` | none |
| `receipts-import_feed_reader` | group | direct grants of `resolver_dev_reader` | none |
| `receipts-import_reader` | group | new | none |
| `receipts-import_editor` | group | owner use for curation | none |
| `receipts-import_service` | login, the service | `rri_dev_writer` | `receipts-import_writer`, `common_reader` |
| `receipts-import_workstation` | login, development workstation | `rri_dev_developer`, renamed only after `taxonomy` has left it | `receipts-import_reader`, `receipts-import_editor`, `common_reader` |
| `resolver_dev_reader` | login of the Resolver | unchanged | `receipts-import_feed_reader` |

All memberships are `INHERIT TRUE, SET FALSE`. Each project group has `CONNECT` on the database, granted by the admin because `postgres` owns it, and `USAGE` on the schemas it uses.

## Group privileges

| Group | Privileges |
| --- | --- |
| `receipts-import_writer` | `SELECT`, `INSERT` on `receipts`; `INSERT` on `receipt_lines`, `receipt_settlements`, `receipt_feed`; `USAGE` on the feed sequence; `EXECUTE` on `item_key(text,text)` |
| `receipts-import_feed_reader` | `SELECT` on the views of `resolver_v1` |
| `receipts-import_reader` | `SELECT` on the tables of `retail_receipts_import` except the migrations ledger, and on the views of `resolver_v1` |
| `receipts-import_editor` | `EXECUTE` on `delete_receipt` and `update_line_printed_text` (all signatures); no direct table write |

Any further right an insert turns out to need is added to this table first, then granted.

## State on 2026-11-28 (read from the catalog)

- No project groups. `rri_dev_writer` and `resolver_dev_reader` hold direct grants.
- Default privileges of `rri_dev_owner` grant to the writer and the Resolver login.
- Project functions and procedures have the default `EXECUTE` for `PUBLIC`.
- `rri_dev_developer` is a member of `rri_dev_owner` with `SET TRUE`.
- `rri_dev_owner`, `rri_dev_writer`, `rri_dev_developer` hold direct `USAGE` on schema `public`; `rri_dev_developer` also holds direct grants on `units`, `dimensions`, `unit_text`, `dimension_text` issued by `common_developer`.
- All three are now members of `common_reader`.
- `rri_dev_developer` also owns the schema `taxonomy` (5 tables, 6 functions) and holds `CREATE` and `TEMPORARY` on the database; these belong to `taxonomy`, as may its grants on the four unit and dimension tables.
