# US Power Fleet Monthly Delta Monitor

This is **not a static power plant directory**. It is a monthly delta engine built on official U.S. **EIA-860M generator inventory** releases, designed for **power traders, grid analysts, and energy storage developers**. It compares successive reports and produces an auditable event feed for planned and operating additions, revisions, and retirements.

EIA-860M is a monthly source. Its release timing is controlled by EIA; daily or weekly scheduled checks can catch a newly posted monthly report promptly, but produce no new source data between releases.

## Monthly Delta Engine

The **Monthly Delta Engine** compares the latest two available preliminary EIA-860M inventories and emits matching generator changes, with traceable month and workbook references. `is_preliminary` is an attribute of the source data: EIA may revise reported values in a later release.

| Change type | What it means |
| --- | --- |
| `new_planned` | A generator appears in the planned inventory, with no matching generator in the earlier snapshot. For example, a newly listed planned solar unit. |
| `new_operating` | A generator appears in the operating inventory and was absent earlier. A planned unit moving to operating is `modified`, because the generator was already known. |
| `modified` | A known generator changes a tracked field, such as capacity, status, or planned operation date. `changed_fields` records old and new values. |
| `retired` | One output label covers two cases. `retirement_reason: reported_retired` means EIA explicitly reports retirement; `removed_from_inventory` means the generator disappeared from the newer inventory and retirement is inferred. |

## Quick start

Open your deployed Actor in Apify Console, paste the input below, and run it. The **Overview** table puts the change, plant, operator, state, and capacity first. Use the run's dataset API for the complete JSON records, including both workbook links.

```json
{
  "states": ["TX", "CA"],
  "technologies": ["Solar", "Battery"],
  "change_types": ["new_planned", "new_operating", "modified", "retired"],
  "min_capacity_mw": 10,
  "target_months_back": 0,
  "dedupStoreName": "my-power-watch",
  "max_items": 100
}
```

To track a specific operator, add `operator_filter` with part of its EIA name. For a broad retirement watch, omit `technologies` to include all generation types.

## Input parameters

All inputs are optional. Filters across different parameters are combined with AND. Lists match any of their entries.

| Parameter | Type | Default | How to use it |
| --- | --- | --- | --- |
| `states` | Array of strings | All states and territories | Match state or territory codes, such as `["TX", "CA"]`. Case is ignored. |
| `technologies` | Array of strings | All technologies | Match keywords in EIA technology names, such as `["Solar", "Battery", "Natural Gas"]`. Case is ignored. |
| `operator_filter` | String | All operators | Match a substring of the EIA entity name. Case is ignored. |
| `change_types` | Array of strings | All four change types | Choose any of `new_planned`, `new_operating`, `modified`, and `retired`. An empty list includes all four. |
| `min_capacity_mw` | Number | `1.0` | Minimum nameplate capacity in MW, inclusive. For removals, the filter uses the last reported capacity. Records with unknown nameplate capacity are excluded. |
| `target_months_back` | Integer | `0` | Shift the release pair back by this many published releases. `0` compares the latest and previous releases. `1` compares the second and third newest releases. |
| `deduplicate_across_runs` | Boolean | `true` | Legacy switch. Set to `false` to bypass named-store deduplication when a store name is supplied. |
| `dedupStoreName` | String | `""` | Optional named Key-Value Store, e.g. `my-power-watch`. Leave blank for the usual sample-producing run. When set, later runs emit only new generators or changes in core status/capacity. Limited permissions fall back to emitting all matching results. |
| `max_items` | Integer | `50` | Limit the number of rows emitted per run. Accepted range is 1 to 1,000. |
| `current_source` | String | Auto-discovered | Override the newer workbook. Supply `previous_source` as well. Cloud runs accept official EIA-860M workbook URLs. Local runs also accept file paths and custom HTTP(S) URLs. |
| `previous_source` | String | Auto-discovered | Override the older workbook. Supply `current_source` as well. The explicit pair takes precedence over the release offset. |
| `current_month` | String | Inferred | Data month in `YYYY-MM` for the newer override. Supply this when the filename has no recognizable month. |
| `previous_month` | String | Inferred | Data month in `YYYY-MM` for the older override. It must precede the newer month. |

When `dedupStoreName` is set, the Actor keeps up to 50,000 recent record-state fingerprints in that named store. Blank means no persistent fingerprint store, so scheduled sample and Canary runs remain independently observable. Use `record_id` to make downstream writes safe to retry. For a long-running watch, set `max_items` above your expected volume.

## Output fields

Each dataset row describes one generator change. For a removal, generator attributes come from the last observed record and `source_month` still identifies the newer release where the generator is missing.

| Field | Type | Description |
| --- | --- | --- |
| `change_type` | String | One of the four change types listed above. |
| `verification_status` | String | `reported` for a new unit, changed fields, or retirement shown in the EIA-860M workbook; `inferred` when comparison of monthly inventories identifies `removed_from_inventory`. The Actor compares adjacent available monthly releases; the source inventory is published monthly. |
| `plant_name` | String or null | Power plant name reported by EIA. |
| `entity_name` | String or null | Operator or reporting entity name. |
| `state` | String or null | State or territory code. |
| `technology` | String or null | EIA generation technology label. |
| `nameplate_capacity_mw` | Number or null | Reported generator nameplate capacity in MW. |
| `status` | String | Status from the workbook, or the inventory category if the status is blank. |
| `planned_operation_date` | String or null | Planned operation date at the precision supplied by the workbook, commonly `YYYY-MM`. |
| `retirement_date` | String or null | Reported retirement or planned retirement date, when available. |
| `changed_fields` | Object | Changed field names mapped to `{"old": ..., "new": ...}`, for example `{"nameplate_capacity_mw": {"old": 80, "new": 100}}`. May be empty when only one release contains the unit. |
| `source_month` | String | Newer EIA inventory month in `YYYY-MM`. |
| `is_preliminary` | Boolean | Always `true`: EIA-860M monthly inventory data are preliminary and may be revised in a later release. |
| `generator_uid` | String | EIA plant ID and generator ID joined by a colon, such as `3459:1`. |
| `record_id` | String | Stable identifier for the source month, generator, and change type. Use it as the key for downstream upserts. |
| `entity_id` | String or null | EIA reporting entity ID. |
| `fuel_type` | String or null | Reported fuel or energy source code, such as `NG`. |
| `net_summer_capacity_mw` | Number or null | Reported net summer capacity in MW. |
| `inventory_category` | String | Workbook category, such as `operating`, `planned`, or `retired`. For removals, this is the last observed category. |
| `retirement_reason` | String or null | `reported_retired` for a reported retirement or `removed_from_inventory` for a disappearance. |
| `source_url` | String | Newer workbook URL or local path. |
| `previous_source_month` | String | Older EIA inventory month in `YYYY-MM`. |
| `previous_source_url` | String | Older workbook URL or local path. |
| `source_note` | String | EIA attribution and preliminary data notice. |
| `net_capacity_change_mw` | Number or null | Month-over-month change in EIA-reported installed or planned nameplate capacity; additions are positive and retirements are negative. This is a report-derived capacity delta, not measured physical interconnection or actual grid output. |
| `capacity_change_pct` | Number or null | `net_capacity_change_mw` divided by the previous report's nameplate capacity, multiplied by 100 and rounded to two decimals. Null for a new unit or when the previous capacity is missing, zero, or negative. |
| `is_utility_scale` | Boolean | Custom industry-analysis threshold: true when the unit nameplate capacity or absolute capacity delta is at least 1 MW. This is not an EIA classification. |

## Automation & Energy Intelligence Workflow

| Team | Monthly watch | Action |
| --- | --- | --- |
| Electrical equipment suppliers | Watch Texas and California for newly planned solar and battery projects or higher nameplate capacities. | Route qualifying projects to the territory sales team for equipment and interconnection planning. |
| EPC firms | Filter by operator and review changes to `planned_operation_date` and `nameplate_capacity_mw`. | Flag schedule shifts and capacity increases for bid and resource planning. |
| Energy research teams | Compare new operating units and reported retirements across target states. | Track capacity moving into or out of service. Review inventory removals separately and retain both workbook references. |

### Schedule with n8n or Make

1. Use **Schedule Trigger** in n8n or scenario scheduling in Make. Run around the expected EIA publication date, or check weekly and group results by `source_month`. EIA posts its next expected release date on the [release page](https://www.eia.gov/electricity/data/eia860m/).
2. Use an HTTP request step to POST your watchlist JSON to `https://api.apify.com/v2/actors/{actorId}/runs`. Store the Apify token in the platform's credential store and send it in the `Authorization: Bearer` header. Save the returned `data.id`. [Apify Run Actor API](https://docs.apify.com/api/v2/actors-runs-post)
3. Poll `GET /v2/actor-runs/{runId}` with waits between requests. When `data.status` is `SUCCEEDED`, fetch `GET /v2/datasets/{defaultDatasetId}/items?format=json` with the dataset ID from the completed run. For failures, notify the workflow owner and retain the run ID. [Apify API](https://docs.apify.com/api/v2)
4. Split the JSON array into rows, upsert by `record_id`, and route rows by `change_type` or by keys in `changed_fields`. Send a digest grouped by operator and month. A successful empty dataset is valid when no changes match or all matching changes were already emitted.

### Call from Python with ApifyClient

Install `apify-client>=2.5,<3` in your automation environment to use the dictionary response interface shown below. Set `APIFY_TOKEN` and `APIFY_ACTOR_ID` to your token and deployed Actor ID. Schedule this script monthly with your job scheduler. [Apify Python client guide](https://docs.apify.com/academy/getting-started/apify-client)

```python
import json
import os

from apify_client import ApifyClient

client = ApifyClient(os.environ["APIFY_TOKEN"])
watch = {
    "states": ["TX", "CA"],
    "change_types": ["new_operating", "modified", "retired"],
    "min_capacity_mw": 10,
    "target_months_back": 0,
    "deduplicate_across_runs": True,
    "max_items": 250,
}
if operator := os.getenv("POWER_FLEET_OPERATOR"):
    watch["operator_filter"] = operator

run = client.actor(os.environ["APIFY_ACTOR_ID"]).call(run_input=watch)
if not run or run["status"] != "SUCCEEDED":
    raise RuntimeError(f"Fleet monitor run did not succeed: {run}")

for row in client.dataset(run["defaultDatasetId"]).iterate_items():
    changes = row["changed_fields"]
    if row["change_type"] == "modified" and not (
        {"nameplate_capacity_mw", "planned_operation_date"} & changes.keys()
    ):
        continue
    print(json.dumps(row))  # Send these rows to your reporting or alerting step.
```

## Development and deployment

Use Python 3.12. Install the project dependencies with `python -m pip install -r requirements.txt`, run `python -m pytest -q`, and start the Actor locally with `python -m src`. For offline runs, put local workbook paths in `current_source` and `previous_source` in the local Apify input record.

Configure the `generator-change` pay-per-event price in Apify Console. Only emitted generator-change rows incur a single-record event charge; an unchanged monthly report with zero detected changes does not trigger that event fee. Each run may still incur an `Actor start` base charge if one is configured for the Actor. With `dedupStoreName` available, the Actor persists a `charge_states.json` ledger keyed by `record_id`, checks `charged: true` before each charge, persists a `charging` intent first, and immediately persists `charged: true` after `Actor.charge()` succeeds. This is an internal Actor ledger and protects retries even when a downstream consumer does not deduplicate. An uncertain in-flight or failed charge is not attempted again. Apify dataset, Key-Value Store, and billing operations do not share an atomic transaction, so an interruption can leave an event uncharged or its billing result uncertain; without named-store access, persistent billing idempotency is unavailable. The $5 monthly free usage credit is typically enough for long-running monitoring when most checks return no changes; actual cost depends on the configured event rate and any configured run-start charge. The repository's [GitHub Actions workflow](.github/workflows/autonomous_ops.yml) builds the beta version on pushes to `main` and checks it every six hours when `APIFY_ACTOR_ID` and `APIFY_TOKEN` are configured. Telegram notifications use `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. The existing repair job uses `GEMINI_API_KEY`.

## Data source, attribution, and disclaimer

Data sourced from U.S. Energy Information Administration (EIA) Form EIA-860M. The monthly inventories and capacity figures are preliminary estimates subject to revision. The Actor and its derived change classifications are not endorsed by EIA. [Official EIA-860M release page](https://www.eia.gov/electricity/data/eia860m/)

When republishing an extract, credit EIA and include the publication dates of the releases used. Carry `source_month`, `previous_source_month`, and both workbook references into reports so readers can trace the comparison. The inventory month and the publication date are separate. [EIA Copyrights and Reuse](https://www.eia.gov/about/copyrights_reuse.php)

## Monthly Before / After Example

Illustrative same-generator example, using the comparison rules implemented by the Actor. Before (2026-10): `58231:GEN-A` is operating at 120 MW (`status: OP`). After (2026-11): the same generator is operating at 148 MW. The resulting `modified` event marks the capacity change as `reported` because the new value is in the EIA report. The plant details below are anonymized; use the linked source workbooks in a real run to verify an event.

```json
{
  "record_id": "b741e5a9d23d7a0e5a4c0a6e9b73c22f0d6a11b8e3f427c98a2f607115c4d99a",
  "generator_uid": "58231:GEN-A",
  "change_type": "modified",
  "verification_status": "reported",
  "plant_name": "Example Solar Center",
  "entity_name": "Example Energy LLC",
  "entity_id": "80421",
  "state": "TX",
  "technology": "Solar Photovoltaic",
  "fuel_type": "SUN",
  "nameplate_capacity_mw": 148.0,
  "net_summer_capacity_mw": 132.0,
  "status": "OP",
  "planned_operation_date": null,
  "retirement_date": null,
  "retirement_reason": null,
  "inventory_category": "operating",
  "changed_fields": {"nameplate_capacity_mw": {"old": 120.0, "new": 148.0}},
  "source_month": "2026-11",
  "source_url": "https://www.eia.gov/electricity/data/eia860m/xls/example.xlsx",
  "previous_source_month": "2026-10",
  "previous_source_url": "https://www.eia.gov/electricity/data/eia860m/xls/previous.xlsx",
  "is_preliminary": true,
  "source_note": "EIA-860M monthly inventory; preliminary data subject to revision.",
  "net_capacity_change_mw": 28.0,
  "capacity_change_pct": 23.33,
  "is_utility_scale": true
}
```

## No-code scheduled monitoring

EIA releases EIA-860M monthly. Schedule a daily or weekly check around the expected release window to detect a newly posted month promptly; if there is no new report, comparison returns zero changes (or no rows after filters/deduplication) and no event fee.

1. Create a daily or weekly run in **Apify Schedule** around the release period you want to monitor.
2. Set a custom `dedupStoreName`, such as `my-power-watch`, in the task input. The Actor then emits only new generators or core status/capacity changes on later runs.
3. Add an Apify `ACTOR.RUN.SUCCEEDED` webhook and send its run ID to Slack, Feishu, or a Make/n8n webhook workflow. Fetch the run's Dataset items and route the new rows to your alert channel.

## MCP & AI Agent Integration

Install this Actor as a remote MCP server in Claude Code:

```bash
claude mcp add --transport http us-power-fleet-change-monitor "https://mcp.apify.com?tools=lingfong/us-power-fleet-change-monitor"
```

For other MCP clients, add this remote server configuration:

```json
{
  "mcpServers": {
    "us-power-fleet-change-monitor": {
      "type": "http",
      "url": "https://mcp.apify.com?tools=lingfong/us-power-fleet-change-monitor"
    }
  }
}
```

This Actor runs in `Limited permissions` mode. External AI agents can call it directly without an Apify account using prepaid credentials through Apify AGI (x402 USDC, MPP, or Skyfire); usage is billed automatically per event.
