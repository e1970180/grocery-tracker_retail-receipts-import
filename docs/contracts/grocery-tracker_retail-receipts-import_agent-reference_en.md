# Interface of `retail-receipts-import` for agents

What an agent may read in the published objects of `retail-receipts-import`, through which group, and what comes back or fails. The interface is read-only: four views in schema `resolver_v1`, the stored retail grocery receipts and a feed of their changes. Its consumer is the Resolver. The database is the source of truth: a statement here that disagrees with it is a defect of this reference.

## How access works

- Rights belong to the group `receipts-import_feed_reader`, a NOLOGIN role: nobody logs in as the group. Every role name of this project contains a hyphen, so SQL names it in double quotes.
- The group connects to the database, uses schema `resolver_v1` and reads its four views. It holds no right on schema `retail_receipts_import`, its tables, its sequence or its functions.
- A login reaches the views only through a membership in the group whose rights it inherits. The membership does not allow `SET ROLE` to the group. The database administrator connects a login with one command:

  ```sql
  GRANT "receipts-import_feed_reader" TO <login> WITH INHERIT TRUE, SET FALSE;
  ```

- The views run with the rights of their owner (`security_invoker` is false), so a reader needs no right on the tables behind them.
- A login without the membership is refused at connecting or at the first read with the condition name `insufficient_privilege`. Any insert, update or delete through a view, and any read of a table of `retail_receipts_import`, fails with `insufficient_privilege`.
- On srv22 the roles keep their earlier names until the live database is switched to these groups; until then the Resolver's login `resolver_dev_reader` holds direct grants on the same four views.
- A consumer never changes these objects or their rows. For a change, turn to the owner of `retail-receipts-import` and say what is needed and why; the owner decides. Rely only on what is published now.

## Views

Every column of the four views is `NOT NULL` in the table behind it unless its entry says "may be NULL"; `regular_amount` and `effective_amount` are instead generated there from two `NOT NULL` columns, so they are never NULL either. The views themselves carry no constraint, so the catalog shows every view column as nullable. Money and quantities are `text`, never numbers: money with exactly two decimal places (`"1.50"`, `"-3.20"`), quantities with exactly three (`"1.000"`, `"0.500"`). Identifiers are `uuid`. Timestamps are `text` that no session setting changes. None of the views has an `ORDER BY`. Name the columns you read, never `SELECT *`: a column may be added at the end of a view.

### `resolver_v1.feed`

Relation: view, the log of receipt changes, one row per event.
Group: `receipts-import_feed_reader` reads.
Returns: `seq`, `bigint`, the event's position; `receipt_id`, `uuid`; `event`, `text`, one of `stored`, `deleted`, `corrected`.
Guarantees: `seq` is unique and grows in commit order; it may have gaps. The service is the one writer of `stored` events, and the curation procedures lock the feed against it, so a smaller `seq` is never committed after a larger one. A receipt has at most one `stored` and at most one `deleted` event; `corrected` may occur any number of times. The feed keeps a receipt's events after the receipt is deleted.

### `resolver_v1.receipts`

Relation: view, one row per stored receipt.
Group: `receipts-import_feed_reader` reads.
Returns: `receipt_id`, `uuid`, unique, a UUIDv7 written by the service; `chain_id`, `text`, a lowercase ASCII slug matching `^[a-z][a-z0-9_]{0,31}$`, never `other` or `unreadable`; `store_name`, `text`, as printed, may be NULL because some chains print none; `branch_number`, `text`, as printed, may be NULL; `receipt_number`, `text`, as printed, format not guaranteed, may be NULL; `store_address`, `text`, as printed, format not guaranteed, may be NULL; `currency`, `text`, always `EUR`; `purchased_at`, `text`, UTC as `YYYY-MM-DDTHH:MM:SSZ`, for example `2026-07-15T12:05:00Z`; `purchased_at_local`, `text`, `Europe/Zagreb` wall clock with its offset, for example `2026-07-15T14:05:00+02:00` or `2026-01-15T14:05:00+01:00`; `buyer_name`, `text`, the person who submitted the receipt; `total`, `text`, money.
Guarantees: no two rows share `chain_id` with the same purchase instant. `total` is the value of goods: the sum of the receipt's settlement amounts of every kind, so it exceeds the amount paid when coupons, bonus points or deposit refunds settled part of it, and it is zero or negative when returns outweigh purchases. Not published: the loyalty card number, the intake source, the time of storing, and the amount paid.

### `resolver_v1.receipt_lines`

Relation: view, one row per purchased line of a stored receipt.
Group: `receipts-import_feed_reader` reads.
Returns: `line_id`, `uuid`, unique, a UUIDv7 written by the service; `receipt_id`, `uuid`, the receipt in `resolver_v1.receipts`; `line_no`, `integer`, 1-based within the receipt, unique there and without gaps as stored; `printed_text`, `text`, the item as printed; `quantity`, `text`, a quantity, greater than zero; `unit`, `text`, as printed (`kom`, `kg`), may be NULL; `unit_price`, `text`, money, may be NULL; `printed_amount`, `text`, money; `included_discount`, `text`, money, zero or more, already inside `printed_amount`; `separate_discount`, `text`, money, zero or more, printed as its own discount; `discount_text`, `text`, may be NULL; `regular_amount`, `text`, money, `printed_amount + included_discount`; `effective_amount`, `text`, money, `printed_amount - separate_discount`, zero or more; `item_key`, `uuid`, see [Item key](#item-key).
Guarantees: every line is a purchase. A storno is netted into the line it cancels and return lines are dropped before storing, so the sum of `effective_amount` exceeds the sum of settlements when the receipt had a return.

### `resolver_v1.receipt_settlements`

Relation: view, one row per payment or settlement of a stored receipt.
Group: `receipts-import_feed_reader` reads.
Returns: `receipt_id`, `uuid`; `settlement_no`, `integer`, 1-based within the receipt, unique there and without gaps; `kind`, `text`, one of `card`, `cash`, `bonus_points`, `coupon`, `deposit_refund`; `printed_text`, `text`, as printed; `amount`, `text`, signed money; only `card` and `cash` may be zero or negative (a payout), every other kind is positive, as the service checks before storing.

## Reading rules

- Follow the feed by cursor. A new consumer starts at `0` and polls:

  ```sql
  SELECT seq, receipt_id, event
  FROM resolver_v1.feed
  WHERE seq > :cursor
  ORDER BY seq;
  ```

- `stored`: the receipt, its lines and its settlements are in the views. `deleted`: they are gone from all three. `corrected`: a line's `printed_text` changed, and with it its `item_key`; re-read the receipt's lines. A correction that leaves the text as it was writes no event.
- A `stored` or `deleted` event seen twice may be skipped by (`receipt_id`, `event`); a `corrected` event never is.
- A receipt's `stored` event comes before any `corrected` event of it, and every `corrected` event before its `deleted` event. A receipt missing from `resolver_v1.receipts` for a `stored` event has a `deleted` event later in the feed.

## Item key

`item_key` identifies an item as the receipt prints it: lines with equal `item_key` carry the same printed item of one chain, from whatever receipt, so one link a consumer makes applies to every line with that key. Different chains always give different keys. It identifies printed text, not a catalogue product: the same product printed differently gives different keys. The database computes it on every insert of a line and on every change of `printed_text`; a writer cannot supply its own value. Lines stored before the key existed carry it too.

**Construction.** `item_key = UUIDv5(namespace, name)` (RFC 9562, SHA-1):

- `namespace` is the RFC 9562 `NAMESPACE_URL`, `6ba7b811-9dad-11d1-80b4-00c04fd430c8`.
- `name` is the UTF-8 encoding of `chain_id || ':' || sanitize_text(unaccent_grocery_tracker(printed_text))`:
  1. `public.unaccent_grocery_tracker(text)` of `common` transliterates accented and special characters (`Č` -> `C`, `ß` -> `ss`).
  2. `public.sanitize_text(text)` of `common`, applied to the result of step 1, removes invisible characters, turns whitespace and control characters into spaces, collapses runs of spaces and trims both ends.
  3. The receipt's `chain_id`, one ASCII colon (U+003A), then the result of step 2. A `chain_id` never contains `:`.
- Case is kept: `Žličica` and `ŽLIČICA` give different keys.

The key depends on the two `common` routines as they are now. `common` gives no version of them a guaranteed lifetime; see its reference for agents.

The function `retail_receipts_import.item_key(text, text)` is not granted to the group. Read the stored column, or reproduce the key where the two routines and `uuid-ossp` are installed:

```sql
SELECT public.uuid_generate_v5(
    '6ba7b811-9dad-11d1-80b4-00c04fd430c8'::uuid,
    :chain_id || ':' || public.sanitize_text(public.unaccent_grocery_tracker(:printed_text))
);
```

Python reproduces the UUID from a final name. This project ships no Python port of the two routines; a consumer computing names outside PostgreSQL needs behaviour equal to them and checks it against the final names below.

```python
import uuid

def item_key(chain_id: str, normalized_text: str) -> uuid.UUID:
    """`normalized_text` is sanitize_text(unaccent_grocery_tracker(printed_text))."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"{chain_id}:{normalized_text}")
```

**Test vectors.** Strings are Python string literals; non-ASCII letters are precomposed (NFC), and the hex column gives the exact UTF-8 bytes of the name fed to UUIDv5.

`uuid_generate_v5` itself (RFC 9562 published values, and a UTF-8 check over a raw, not normalized, name):

| Namespace | Name | Name UTF-8 hex | UUID |
| --- | --- | --- | --- |
| DNS | `"www.example.com"` | | `2ed6657d-e927-568b-95e1-2665a8aea6a2` |
| URL | `"http://python.org/"` | | `4c565f0d-3f5a-5890-b41b-20cf47701c5e` |
| URL | `"spar:Čaj zeleni 0,5l ß"` | `737061723ac48c616a207a656c656e6920302c356c20c39f` | `165b574d-f4c8-528e-b1a8-7b8651ade646` |

`item_key`:

| `chain_id` | `printed_text` | Final name | Name UTF-8 hex | `item_key` |
| --- | --- | --- | --- | --- |
| `"spar"` | `"Čaj  zeleni 0,5l ß"` | `"spar:Caj zeleni 0,5l ss"` | `737061723a43616a207a656c656e6920302c356c207373` | `f8b02898-1bae-5aba-82b3-b18527e6c93c` |
| `"kaufland"` | `"MLIJEKO 2,8% 1L"` | `"kaufland:MLIJEKO 2,8% 1L"` | `6b6175666c616e643a4d4c494a454b4f20322c382520314c` | `529c0b4c-0a9e-5c2c-afb4-25f11ea018e8` |
| `"lidl"` | `"  Jogurt​ voćni\t150g "` | `"lidl:Jogurt vocni 150g"` | `6c69646c3a4a6f6775727420766f636e692031353067` | `a9189539-4c4e-57f6-91af-20ae2f1753ee` |
| `"dm"` | `"Žličica"` | `"dm:Zlicica"` | `646d3a5a6c6963696361` | `26f8975f-52f9-5819-9103-a13e8ae3c591` |
| `"dm"` | `"ŽLIČICA"` | `"dm:ZLICICA"` | `646d3a5a4c4943494341` | `7881c082-cb8c-5b31-a584-28942ee26c99` |

**Stability.** The construction is frozen. Consumers may store `item_key` and key their own records by it. A change that alters a key value for any input (namespace, name construction, a new version of either `common` routine that changes its output) ships as a new function `item_key_v2` and a new column, announced in advance, while `item_key` stays as published until consumers have moved. No mapping from old to new keys is provided; a consumer re-links from `printed_text` and `chain_id`, published in the same views.

## Versions

Every change of the published interface gets a dated entry below. A change that breaks a consumer ships under a new name alongside the old one: a new schema `resolver_v2` for a renamed, removed or retyped column, a changed meaning, or a new value of `event`, `kind` or `currency`; a new function `item_key_v2` for a different key. A column added at the end of a view is not breaking.

## Changes

What changed in the published interface, removals included. Each entry is dated.

### 2026-11-29

The first entry of this list. It records what is published on this date; it replaces the semver contract `receipt_feed_v1` 1.2.0, whose content it carries over.

- Published on this date: the views `resolver_v1.feed`, `resolver_v1.receipts`, `resolver_v1.receipt_lines` and `resolver_v1.receipt_settlements`, with the feed event `corrected`; the group `receipts-import_feed_reader`.
- Changed: access is a membership in `receipts-import_feed_reader` instead of grants to the Resolver's login.
- Removed in this entry: `canonical-products` is no longer listed as a consumer.
