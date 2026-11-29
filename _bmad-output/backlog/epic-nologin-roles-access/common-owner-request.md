# Request to the owner of `common`

Settled on 2026-11-29 by the owner's decision: the grants below were revoked as `common_developer`. `rri_dev_developer` still reads these tables through `common_reader`. Kept as a record.

On 2026-11-29 the live database `grocery-tracker-dev` was switched to the `receipts-import_*` roles. `rri_dev_owner` is now `receipts-import_developer`, and `rri_dev_writer` is now `receipts-import_service`. Both logins reach `public` and `public.chains_v1` only through `common_reader`, and they no longer hold a direct USAGE on schema `public`. `receipts-import_developer` is in no `receipts-import_*` group, so its CONNECT to the database also comes only from `common_reader`: if `common_reader` loses CONNECT, our migrations stop.

These direct grants were issued by `common_developer` to the login `rri_dev_developer`. Our switch left them in place, because they are yours to remove or keep:

| Object | Privileges |
|---|---|
| `public.dimension_text` | SELECT, REFERENCES |
| `public.dimensions` | SELECT, REFERENCES |
| `public.unit_text` | SELECT, REFERENCES |
| `public.units` | SELECT, REFERENCES |

`rri_dev_developer` is still a member of `common_reader` (inherit, no set), granted by `postgres`.

Needed from `common`, on your own schedule:

1. Decide whether these grants stay. `taxonomy`, which used them through this login, no longer uses `rri_dev_developer`. `retail-receipts-import` does not need them, since it reads `public` through `common_reader`.
2. Tell us when it is done. We will later rename `rri_dev_developer` to a workstation login named after the project.
