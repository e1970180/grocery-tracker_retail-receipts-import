# Request to the owner of `taxonomy`

`retail-receipts-import` is moving to roles named `receipts-import_*` and will rename the login `rri_dev_developer`. On 2026-11-28 the live database `grocery-tracker-dev` showed that this login owns the schema `taxonomy` (5 tables, 6 functions).

Needed from `taxonomy`, on your own schedule:

1. Move ownership of the schema and every object in it to a role of your own.
2. Move any right `taxonomy` relies on to your own roles: `CREATE` and `TEMPORARY` on the database, and the grants on `units`, `dimensions`, `unit_text`, `dimension_text` (ask the owner of `common` where they come from).
3. Point your connection settings away from `rri_dev_developer`.
4. Tell us when this is done.

Until then we leave that ownership and those rights untouched. We will remove the login's membership in our owner role and give it our reader and editor groups; it is already a member of `common_reader`. Tell us if you rely on its membership in `rri_dev_owner`.
