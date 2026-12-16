# Actor input schema

All fields are optional. Send `{}` to select the newest available pair with the default filters. The [JSON schema](../.actor/input_schema.json) defines the Console form.

| Field | JSON type | Effective default | Behavior and limits |
| --- | --- | --- | --- |
| `target_months_back` | integer | `0` | Offset in the release list, ordered newest first. `0` starts with the first two links and `1` with the second and third. Requires two listed releases from that offset. If the candidate newer file fails the download probe, the Actor tries an older pair. Ignored in manual mode. |
| `states` | array of strings | `[]` | Exact state or territory codes, such as `TX`, `CA` or `PR`. Case insensitive. Surrounding whitespace and empty entries are ignored. |
| `technologies` | array of strings | `[]` | Match any case-insensitive substring of the technology label. The filter treats `batteries` and `battery` equivalently. |
| `operator_filter` | string | `""` | Case-insensitive substring in the normalized entity name. Surrounding whitespace is trimmed. |
| `change_types` | array of strings | `[]` | `new_planned`, `new_operating`, `modified`, or `retired`. `retired` includes inventory removals. An empty list selects all four types. |
| `min_capacity_mw` | number | `1.0` | Inclusive minimum nameplate capacity in MW. The schema allows `0` or greater. Uses the newer row where present and the older row for an inferred removal. Unknown nameplate capacities are excluded even at zero. |
| `max_items` | integer | `50` | Maximum records successfully written per run. The schema accepts `1` through `1000`, and the runtime clamps to that range. Deduplication skips do not use the limit. Results follow lexicographic `generator_uid` order. |
| `deduplicate_across_runs` | boolean | `true` | `false` disables the named store for both delivery deduplication and billing state. `true` still requires a non-empty, accessible `dedupStoreName`. |
| `dedupStoreName` | string | `""` | Optional name of an Apify key-value store. Surrounding whitespace is trimmed. Reuse the same readable and writable store for a scheduled monitor. |
| `current_source` | string | omitted | Newer workbook URL or local file path. Must be paired with `previous_source`. |
| `previous_source` | string | omitted | Older workbook URL or local file path. Must be paired with `current_source`. |
| `current_month` | string | omitted | Newer observation month in `YYYY-MM`. Defaults to the month inferred from the newer filename in manual mode. Required if the month cannot be inferred. |
| `previous_month` | string | omitted | Older observation month in `YYYY-MM`. Defaults to the month inferred from the older filename in manual mode. Must precede `current_month`. |

Empty filter lists impose no restriction. Across different filters, a record must satisfy all active filters. `min_capacity_mw` controls eligibility independently of the fixed `is_utility_scale` output flag.

On Apify, manual URLs must use HTTPS on `eia.gov` or `www.eia.gov` under `/electricity/data/eia860m/` and use a recognized monthly `.xls` or `.xlsx` workbook filename. Local runs can use local files. Providing any source or month activates manual mode and requires both sources.

The two workbooks are loaded on every run. The named store contains delivery and billing history. With limited permissions, a previous store created by this Actor can be reused, but entering the name of unrelated storage grants no extra scope. If opening or reading the store fails, the Actor logs the fallback and emits matching rows without persistent deduplication. [Apify Actor permissions](https://docs.apify.com/actors/development/permissions)
