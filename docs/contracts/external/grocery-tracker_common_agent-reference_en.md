# Interface of `common` for agents

What an agent may read and call in the shared objects of `common`, through which group, and what comes back or fails. The interface is read-only: six relations to read and two functions to call, all in schema `public`. The database is the source of truth: a statement here that disagrees with it is a defect of this reference.

## How access works

- Rights belong to two groups, `common_reader` and `common_referencer`. Both are NOLOGIN roles: nobody logs in as a group.
- A login reaches the six relations only through a membership in a group whose rights it inherits. The membership does not allow `SET ROLE` to the group; the rights apply because the membership is inherited, in every session of the login.
- `common_reader` reads every relation of this reference and executes both functions.
- Both functions are also executable through `PUBLIC`. Yet to reach the functions of the schema through this interface, a login takes a membership in `common_reader` or `common_referencer`: each group carries connecting to the database and using schema `public`. Access a login holds from any other source is not part of this interface. The same holds for the role that creates an expression index, or a generated column, with either function, even when it is a separate role that owns the table: it needs access to schema `public` to refer to the function by name, and within this interface it gets that through an inherited membership in `common_reader` or `common_referencer`.
- On the relations, `common_referencer` holds only `REFERENCES` on two key columns, `public.ref_country(country_code)` and `public.dimensions(dimension_code)`; it can also execute both functions through `PUBLIC`. It holds no read right on any relation: a login that also reads needs `common_reader`.
- A consumer view, by default, reads with the rights of the role that owns it. That owner role needs a membership in `common_reader`; without it the view fails when read. A function, by default, runs with the rights of its caller.
- To declare a foreign key to one of the two key columns, give the owner role of the referencing table a membership in `common_referencer` and declare the key as that role. The database checks `REFERENCES` for the role that runs the statement. A foreign key that already exists keeps working, because the database checks it with the rights of the owner of the referenced table.
- No group writes. A read without a membership in `common_reader`, and any insert, update or delete by a consumer, fails with the condition name `insufficient_privilege`.
- For access, turn to the database administrator, who grants membership in a group at their own discretion. Requests for access are not recorded.
- A consumer never changes these objects, their constraints or their rows. When you need a change (a new chain, country, unit or language, other behaviour of a function), turn to the owner of `common` and say what is needed and why; the owner decides. Rely only on what is published now.

## Tables and views

### `public.chains_v1`

Relation: view, the catalog of known retail grocery chains, one row per chain.
Groups: `common_reader` reads. No group may declare a foreign key to the chains catalog.
Returns: `public.chains_v1.chain_id`, a lowercase ASCII slug of up to 32 characters (a letter, then letters, digits or underscores; never `other` or `unreadable`); `public.chains_v1.display_name`, a display name that is neither empty nor made of ASCII spaces only; `public.chains_v1.aliases`, a one-dimensional `text[]` of trade names printed on receipts, without NULL or empty elements and possibly empty; `public.chains_v1.country_code`, two upper-case ASCII letters (ISO 3166-1 alpha-2), checked for this format only, with no foreign key to `public.ref_country`; `public.chains_v1.tax_numbers`, a `text[]` of tax identifiers printed on receipts, the only column that can hold NULL, where NULL and an empty array both mean none; `public.chains_v1.active`, false for a chain withdrawn from active processing. Types: `public.chains_v1.active` is `boolean`, `public.chains_v1.aliases` and `public.chains_v1.tax_numbers` are `text[]`, every other column is `text`. The view has no `ORDER BY`. Reads raise nothing; a login without the membership, and any write, gets `insufficient_privilege`.
Guarantees: `public.chains_v1.chain_id` is never NULL and no two rows share it. A non-empty `public.chains_v1.tax_numbers` is one-dimensional, without NULL elements, without an element that is empty or made only of whitespace (as defined under the rules across entries), and without a comma inside an element. For `HR` every element is exactly 11 digits; the database checks this format only, not the check digit of an OIB. For other countries no further format is required. The table behind the view is not part of this interface.
Rows now (5, each with `public.chains_v1.country_code` `HR`, one tax number and `public.chains_v1.active` true):

| `chain_id` | `display_name` | `aliases` | `tax_numbers` |
|---|---|---|---|
| `dm` | dm | DM, dm | 94124811986 |
| `kaufland` | Kaufland | KAUFLAND, Kaufland | 47432874968 |
| `lidl` | Lidl | LIDL, Lidl | 66089976432 |
| `mueller` | Müller | MÜLLER, Müller, Muller | 84698789700 |
| `spar` | Spar | SPAR, Spar, INTERSPAR | 46108893754 |

### `public.dimensions`

Relation: table, the groups of units that convert into each other (9 rows, for example `mass`, `volume`, `count`).
Groups: `common_reader` reads; `common_referencer` may declare a foreign key to `public.dimensions(dimension_code)`.
Returns: `public.dimensions.dimension_code`, `text`, the primary key. Reads raise nothing; a login without the membership, and any write, gets `insufficient_privilege`. A foreign key to `public.dimensions(dimension_code)` declared by a role without the rights of `common_referencer` fails with `insufficient_privilege`.
Its rows now are the codes listed under `public.dimension_text`. A foreign key to this column may come from any schema of the same database.

### `public.units`

Relation: table, the units of measure, one row per unit with its factor to the base unit of its dimension (12 rows).
Groups: `common_reader` reads.
Returns: `public.units.unit_code`, the primary key, ASCII letters and digits, case-sensitive and stored as written (`kWh`, `l`, `m3`), unique ignoring case; `public.units.dimension_code`, the dimension of the unit, a foreign key to `public.dimensions(dimension_code)`; `public.units.factor_to_base`, an exact `numeric`, finite and greater than zero, with value in base unit = value * factor; `public.units.is_base_unit`, true for the one base unit of its dimension, whose factor is 1; `public.units.base_unit_code`, the base unit of the unit's dimension, which names itself for a base unit; `public.units.base_is_base`, an internal helper of the key between a unit and its base, a stored generated column that is always true. Types: `public.units.factor_to_base` is `numeric`, `public.units.is_base_unit` and `public.units.base_is_base` are `boolean`, every other column is `text`. Reads raise nothing; a login without the membership, and any write, gets `insufficient_privilege`.
In the rows now every dimension has exactly one base unit; the database allows at most one per dimension and requires the base of every unit to be a base unit of the unit's own dimension. A non-base unit may have a factor of 1 (another name for the size of the base): only `public.units.is_base_unit` marks the base. There are no `month` and `year` units, because their length in days is not constant.
Rows now:

| `unit_code` | `dimension_code` | `factor_to_base` | `is_base_unit` | `base_unit_code` |
|---|---|---|---|---|
| `kg` | `mass` | 1 | true | `kg` |
| `g` | `mass` | 0.001 | false | `kg` |
| `l` | `volume` | 1 | true | `l` |
| `ml` | `volume` | 0.001 | false | `l` |
| `m3` | `volume` | 1000 | false | `l` |
| `m` | `length` | 1 | true | `m` |
| `m2` | `area` | 1 | true | `m2` |
| `day` | `time` | 1 | true | `day` |
| `kWh` | `energy` | 1 | true | `kWh` |
| `pc` | `count` | 1 | true | `pc` |
| `set` | `set` | 1 | true | `set` |
| `one` | `none` | 1 | true | `one` |

### `public.dimension_text`

Relation: table, the name of each dimension per language (27 rows: `en`, `ru` and `hr` for every dimension).
Groups: `common_reader` reads.
Returns: `public.dimension_text.dimension_code`, a foreign key to `public.dimensions(dimension_code)`; `public.dimension_text.language_code`, two or three lower-case ASCII letters, with no foreign key; `public.dimension_text.dimension_name`, non-blank (as defined under the rules across entries); the `en` name of a dimension is its code. Every column is `text`. One row per dimension and language. Reads raise nothing; a missing translation is a missing row. A login without the membership, and any write, gets `insufficient_privilege`.
Rows now:

| `dimension_code` | `en` | `ru` | `hr` |
|---|---|---|---|
| `mass` | mass | масса | masa |
| `volume` | volume | объём | volumen |
| `length` | length | длина | duljina |
| `area` | area | площадь | površina |
| `time` | time | время | vrijeme |
| `energy` | energy | энергия | energija |
| `count` | count | количество | količina |
| `set` | set | набор | komplet |
| `none` | none | безразмерная величина | bezdimenzijska veličina |

### `public.unit_text`

Relation: table, the name and symbol of each unit per language (36 rows: `en`, `ru` and `hr` for every unit).
Groups: `common_reader` reads.
Returns: `public.unit_text.unit_code`, a foreign key to `public.units(unit_code)`; `public.unit_text.language_code`, two or three lower-case ASCII letters, with no foreign key; `public.unit_text.unit_name`, non-blank (as defined under the rules across entries); `public.unit_text.unit_symbol`, the short written form (`kg`, `m³`), NULL in the rows now only for the unit `one`; a value that is not NULL is non-blank. Every column is `text`. One row per unit and language. Reads raise nothing; a missing translation is a missing row. A login without the membership, and any write, gets `insufficient_privilege`.
Rows now, each cell as name / symbol (`NULL` means no symbol):

| `unit_code` | `en` | `ru` | `hr` |
|---|---|---|---|
| `kg` | kilogram / kg | килограмм / кг | kilogram / kg |
| `g` | gram / g | грамм / г | gram / g |
| `l` | litre / l | литр / л | litra / l |
| `ml` | millilitre / ml | миллилитр / мл | mililitar / ml |
| `m3` | cubic metre / m³ | кубический метр / м³ | kubni metar / m³ |
| `m` | metre / m | метр / м | metar / m |
| `m2` | square metre / m² | квадратный метр / м² | četvorni metar / m² |
| `day` | day / day | сутки / сут. | dan / dan |
| `kWh` | kilowatt-hour / kWh | киловатт-час / кВт·ч | kilovatsat / kWh |
| `pc` | single countable item / pc | штука / шт. | komad / kom |
| `set` | group of several items sold or counted as one / set | набор / наб. | komplet / kompl. |
| `one` | dimensionless quantity / NULL | безразмерная величина / NULL | bezdimenzijska veličina / NULL |

### `public.ref_country`

Relation: table, the ISO 3166-1 alpha-2 country list (249 rows) with an ISO 4217 currency each.
Groups: `common_reader` reads; `common_referencer` may declare a foreign key to `public.ref_country(country_code)`.
Returns: `public.ref_country.country_code`, the primary key, two upper-case ASCII letters such as `HR`; `public.ref_country.name`, the English short name such as Croatia; `public.ref_country.currency`, three letters such as `EUR`, and `XXX` for a territory without an official currency. Types: `public.ref_country.country_code` is `character varying(2)`, `public.ref_country.name` is `text`, `public.ref_country.currency` is `character varying(3)`. The table has these three columns, all `NOT NULL`, and no activity flag. Its one `CHECK` constraint is the format of `public.ref_country.country_code`; the database does not check the format of `public.ref_country.currency`. Reads raise nothing; a login without the membership, and any write, gets `insufficient_privilege`. A foreign key to `public.ref_country(country_code)` declared by a role without the rights of `common_referencer` fails with `insufficient_privilege`.

## Functions

### `public.sanitize_text(text)`

Call: `public.sanitize_text(text)` returns `text`; the parameter is named `t`; `IMMUTABLE`, `PARALLEL SAFE` and `STRICT`, the same result under any `search_path`, so it fits index expressions and generated columns. A generated column that calls it must be `STORED`: a virtual one, the PostgreSQL 18 default, may not call user-defined functions. The result does not depend on session settings: `standard_conforming_strings` on or off gives the same output. The function has a SQL-standard body, parsed when the function was created, with every called function bound then; it calls only `translate`, `regexp_replace` and `btrim` of `pg_catalog` over listed code points, and depends on no extension, no table and no locale-dependent character class.
Groups: every role through `PUBLIC`, and `common_reader`; within this interface, a login reaches the function through a membership in `common_reader` or `common_referencer`, which carry connecting to the database and using schema `public`, and the role that creates an expression index or a generated column with the function needs the same membership for schema `public`. A login lacking those rights is refused at connecting or at schema `public` with `insufficient_privilege`, and such a creating role likewise at schema `public`. The refusal at schema `public` is for the schema-qualified name: without access to the schema, PostgreSQL skips it in `search_path`, so an unqualified name is not found. The call itself raises nothing of its own.
Returns: the text with 21 invisible characters (such as U+00AD and U+200B) removed, every whitespace and other control character (U+0009, U+00A0, U+3000 and others, 83 in all) turned into one ASCII space, runs of spaces collapsed into one, and both ends trimmed. Case and accents are kept. NULL in gives NULL out; an empty string, or a text made only of such characters, gives an empty string. Applying it twice gives the same result as once. Raises nothing of its own.
Steps, in order: (1) every code point of the invisible set is removed, with no space inserted; (2) every code point of the whitespace set and of the other control set becomes one ASCII space (U+0020); (3) every run of two or more ASCII spaces becomes one; (4) ASCII spaces are trimmed at both ends. Every other character is returned unchanged: the function changes no case and no accent, applies no Unicode normalization (NFC or NFKC) and replaces no look-alike character of another script. The sets:

- invisible (21, removed): U+00AD, U+180E, U+200B-U+200F, U+202A-U+202E, U+2060, U+2062-U+2064, U+2066-U+2069, U+FEFF;
- whitespace (25): U+0009-U+000D, U+0020, U+0085, U+00A0, U+1680, U+2000-U+200A, U+2028, U+2029, U+202F, U+205F, U+3000;
- other control (58): U+0001-U+0008, U+000E-U+001F, U+007F, U+0080-U+009F except U+0085.

### `public.unaccent_grocery_tracker(text)`

Call: `public.unaccent_grocery_tracker(text)` returns `text`; the parameter is named `t`; declared `IMMUTABLE`, `PARALLEL SAFE` and `STRICT`, so index expressions and generated columns accept it. A generated column that calls it must be `STORED`: a virtual one, the PostgreSQL 18 default, may not call user-defined functions. The result does not depend on session settings or `search_path`: `standard_conforming_strings` on or off gives the same output, and a `replace` or `translate` function in another schema cannot change it. The function has a SQL-standard body, parsed when the function was created, with every called function bound then; it calls only `replace` and `translate` of `pg_catalog` over listed characters, and depends on no table and no extension: it works without the `unaccent` extension.
Groups: every role through `PUBLIC`, and `common_reader`; within this interface, a login reaches the function through a membership in `common_reader` or `common_referencer`, which carry connecting to the database and using schema `public`, and the role that creates an expression index or a generated column with the function needs the same membership for schema `public`. A login lacking those rights is refused at connecting or at schema `public` with `insufficient_privilege`, and such a creating role likewise at schema `public`. The refusal at schema `public` is for the schema-qualified name: without access to the schema, PostgreSQL skips it in `search_path`, so an unqualified name is not found. The call itself raises nothing of its own.
Returns: the text folded to unaccented form. The output for every character equals the standard unaccent dictionary of server release 18.6. Exactly 2,661 characters change: 2,218 map to one character, 337 expand to several (`Æ` becomes `AE`, `ß` becomes `ss`) and 106 are removed, such as combining marks. The one-character results include ASCII characters and Greek and Cyrillic letters without accents. Folding is a single pass: an output character is never folded again. NULL in gives NULL out; an empty string gives an empty string. Raises nothing of its own.

## Rules that hold across entries

- Across the four tables `public.dimensions`, `public.units`, `public.dimension_text` and `public.unit_text`: the foreign keys among them use `ON DELETE NO ACTION`, and no function, view or trigger of `common` touches them. The primary key of `public.dimension_text` is `public.dimension_text.dimension_code` with `public.dimension_text.language_code`, and that of `public.unit_text` is `public.unit_text.unit_code` with `public.unit_text.language_code`. In these four tables every column is `NOT NULL` except `public.unit_text.unit_symbol` and `public.units.base_is_base`, which the catalog marks as nullable although it is always true.
- Rights to the six relations come only from an inherited membership in a group, never from `SET ROLE`. Within this interface, a login that only calls the functions still reaches them through a membership in `common_reader` or `common_referencer`. So does the role that creates an expression index or a generated column with either function, for its access to schema `public`. The owner role of a consumer view that reads a relation needs a membership in `common_reader` too.
- No write group exists. Every relation is read-only for every consumer.
- No foreign key may point at the chains catalog. Store `public.chains_v1.chain_id` as plain text and check it against `public.chains_v1` in the application.
- `public.chains_v1` is unordered: add an `ORDER BY` on `public.chains_v1.chain_id` when order matters. Filter on `public.chains_v1.active` being true for active processing; a chain where it is false is withdrawn from active processing.
- Units convert only within one dimension, with the factors of both units. The database neither converts nor checks units: your code compares `public.units.dimension_code` of both units and treats a mismatch as an error, never as zero or NULL. The units `pc`, `set` and `one` each sit alone in their dimension and never convert; a set is not a number of pieces, because the content of a set differs from product to product, so keep pack composition in your own product quantity data. Use `one` for a quantity with no physical measure and no countable item (a fee, a ratio, a service per visit) and `pc` for countable items; `one` is not a fallback for a missing unit.

  ```text
  value_to = value_from * factor_to_base(from unit) / factor_to_base(to unit)
  ```

- There is no fallback between languages: a missing name or symbol is a missing row, never the text of another language.
- Non-blank, for `public.dimension_text.dimension_name`, `public.unit_text.unit_name` and a non-NULL `public.unit_text.unit_symbol`, means that the value holds at least one character the database check does not count as whitespace. The check counts as whitespace what the class `[[:space:]]` matches in this database, such as spaces, tabs and line breaks (U+0009-U+000D, U+0020 and U+3000 among them); it does not count U+00A0 or U+200B, so a value made only of those is accepted. The same class defines whitespace for an element of `public.chains_v1.tax_numbers`.

## Versions

A change of functionality ships as a new version. Old versions may be removed when the owner of `common` decides; no version has a lifetime guarantee.

## Changes

What changed in each version of the published functionality, removals included. Each entry is dated.

### 2026-11-27

The first entry of this list. It records what is published on this date, not when each item was first published. Changes made before this date are not listed.

- Published on this date: the relations `public.chains_v1`, `public.dimensions`, `public.units`, `public.dimension_text`, `public.unit_text` and `public.ref_country`; the functions `public.sanitize_text(text)` and `public.unaccent_grocery_tracker(text)`; the groups `common_reader` and `common_referencer`.
- Removed in this entry: nothing.

### 2026-11-28

A new version of each of the two functions, under the same name and signature. Each body is now a SQL-standard body, whose called functions are bound when the function is created. With `standard_conforming_strings` on, the output is the same as before for every code point; for `public.unaccent_grocery_tracker(text)` this holds only for a caller whose `search_path` resolved the earlier unqualified `replace` and `translate` calls to the `pg_catalog` functions. Owner, privileges and dependent objects were kept, so values and indexes computed under these conditions need no rebuild.

- `public.sanitize_text(text)`: before this entry, a call in a session with `standard_conforming_strings` off failed with the condition name `feature_not_supported`. Now it gives the same output as with the setting on.
- `public.unaccent_grocery_tracker(text)`: before this entry, a session with `standard_conforming_strings` off got different output without an error, and the unqualified `replace` and `translate` calls inside the function were resolved through the caller's `search_path`. Now neither the setting nor `search_path` changes the output. `common` has not checked values that a session with the setting off stored before this date.
- Removed in this entry: nothing.
