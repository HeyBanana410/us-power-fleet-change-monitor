# Actor output schema

The default dataset contains one record per emitted generator change. Apify's `results` output points to the dataset's `/items` endpoint. The [dataset schema](../.actor/dataset_schema.json) permits nulls for compatibility. The current implementation populates the fields below.

| Field | Runtime JSON type | Meaning |
| --- | --- | --- |
| `record_id` | string | SHA-256 hex digest of the newer source month, change type and generator UID joined by pipes. A revised record for the same month, type and UID keeps its ID. |
| `generator_uid` | string | EIA plant ID and generator ID joined by a colon. |
| `change_type` | string | `new_planned`, `new_operating`, `modified` or `retired`. |
| `verification_status` | string | `inferred` for disappearance from the workbook, `reported` for other emitted events based on rows in the newer workbook. |
| `plant_name` | string or null | EIA plant name. |
| `entity_name` | string or null | Reporting entity, with operator or utility name aliases. |
| `entity_id` | string or null | Reporting entity, operator or utility identifier. |
| `state` | string or null | Uppercased state or territory code. |
| `technology` | string or null | EIA technology label. |
| `fuel_type` | string or null | Energy source or fuel field from the workbook, usually an EIA code. |
| `nameplate_capacity_mw` | number | Unit nameplate capacity in MW. Rows with missing or invalid capacity fail the output filter. |
| `net_summer_capacity_mw` | number or null | Net summer capacity in MW, when reported. |
| `status` | string | Source status field or the inventory category if blank. |
| `planned_operation_date` | string or null | Planned operation date as `YYYY-MM-DD`, `YYYY-MM` or `YYYY` according to source precision. |
| `retirement_date` | string or null | Retirement or planned retirement date with the same precision rules. Absence alone supplies no retirement date. |
| `retirement_reason` | string or null | `reported_retired` for an explicit retirement, `removed_from_inventory` for a disappearance, and null for other changes. |
| `inventory_category` | string | Workbook sheet category `operating`, `planned` or `retired`. For a removal, it retains the older category. |
| `changed_fields` | object | Changed tracked fields paired as `{"old": value, "new": value}` when both rows exist. Empty for an addition or disappearance. Nested values can be null. |
| `source_month` | string | Observation month of the newer workbook, in `YYYY-MM`. |
| `source_url` | string | Newer workbook location. |
| `previous_source_month` | string | Observation month of the older workbook, in `YYYY-MM`. |
| `previous_source_url` | string | Older workbook location. |
| `is_preliminary` | boolean | Always `true` for EIA-860M. |
| `source_note` | string | EIA attribution and warning that the monthly inventory is preliminary. |
| `net_capacity_change_mw` | number or null | Nameplate change in MW. Additions use the newer capacity, retirements negate the newer capacity or the older capacity for a disappearance, and modifications subtract older from newer when both values exist. Null if the calculation lacks usable capacity. |
| `capacity_change_pct` | number or null | `net_capacity_change_mw / prior nameplate MW × 100`, rounded to two decimals. Null for additions, missing deltas, or missing or non-positive prior capacity. |
| `is_utility_scale` | boolean | Actor-defined flag. True when the absolute row nameplate MW or absolute nameplate delta is at least 1 MW. |

Most row values come from the newer workbook. An inferred removal carries the older row's values while the source fields identify both workbooks used for comparison. Blank, invalid or unavailable optional metadata is null. Workbook identity fields and source metadata remain populated.

The comparison tracks plant and entity details, state, technology, fuel, nameplate and summer capacity, status, planned operation and retirement dates, and inventory category. `reported` describes evidence in the preliminary inventory. It does not establish the underlying physical event or independently verify capacity.
