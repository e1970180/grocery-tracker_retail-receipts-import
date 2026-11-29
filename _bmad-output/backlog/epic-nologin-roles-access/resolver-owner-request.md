# Notice to the owner of the Resolver

On 2026-11-29 the live database `grocery-tracker-dev` was switched to the `receipts-import_*` roles.

- Your login `resolver_dev_reader` keeps its name and its password. It now reads `resolver_v1` only through the group `receipts-import_feed_reader`, with inherit and no set. Its direct grants on `resolver_v1` and on the database are gone. It still connects and still reads `resolver_v1.feed`, `receipts`, `receipt_lines` and `receipt_settlements`. Two receipts stored after the switch appeared in `resolver_v1.feed` as `stored` events (seq 58 and 59).
- The feed is now described in `docs/contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md`, which replaces `receipt_feed_v1.md`. Vendor the new reference in place of the old one.

Nothing needs to change on your side unless you relied on a direct grant. Tell us if any read stopped working.
