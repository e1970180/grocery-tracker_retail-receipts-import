# Contract versions

| Contract | Role of this project | Version | Status | Definition |
| --- | --- | --- | --- | --- |
| `common` reference for agents | Consumer (`grocery-tracker/common` provides; reached through `common_reader`) | Changes entry 2026-11-28 (dated, no semver) | Vendored | [contracts/external/grocery-tracker_common_agent-reference_en.md](contracts/external/grocery-tracker_common_agent-reference_en.md) |
| `retail-receipts-import` reference for agents | Provider (feed read by the Resolver through `receipts-import_feed_reader`) | Changes entry 2026-11-29 (dated, no semver) | Archived 2026-12-07, removed from the repository | removed |
| `chains_v1` | Consumer (own consumer contract) | 1.2.0 | Retired 2026-11-28, superseded by the `common` reference | removed |
| `receipt_feed_v1` | Provider (feed read by the Resolver) | 1.2.0 | Retired 2026-11-29, superseded by the `retail-receipts-import` reference | removed |
