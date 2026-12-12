# US Power Fleet Change Monitor | EIA-860M Scraper

Track US power plant generator additions, capacity changes, and retirements as EIA publishes new monthly data. This EIA-860M scraper delivers a monthly change feed through the Apify API for equipment suppliers, EPC firms, utilities, and energy research teams.

Use it alongside a US power plant generator inventory API when you need a focused list of changes to investigate. It works as a utility fleet retirement & capacity tracker for conventional generation and as a solar & BESS pipeline monitor for utility-scale solar and battery energy storage projects.

## Monthly Delta Engine

A static inventory answers which generators are listed. The **Monthly Delta Engine** tells you what changed between two releases. It automatically compares the latest two preliminary EIA-860M inventories and emits only matching changes, with one record per generator change. Each record traces back to both official data months and workbooks when using the official source.

| Change type | What it means |
| --- | --- |
| `new_planned` | A generator appears in the planned inventory and was absent from the previous snapshot. |
| `new_operating` | A generator appears in the operating inventory and was absent from the previous snapshot. An existing planned unit that moves into the operating inventory is a `modified` record. |
| `modified` | A known generator changed a tracked field such as nameplate capacity, status, or planned operation date. `changed_fields` shows the old and new values side by side. |
| `retired` | EIA reports a retirement, or a generator drops out of the operating or planned inventory. Check `retirement_reason` before treating a removal as a confirmed retirement. |

## Quick start

Open your deployed Actor in Apify Console, paste the input below, and run it. The **Overview** table puts the change, plant, operator, state, and capacity first. Use the run's dataset API for the complete JSON records, including both workbook links.

```json
{
  "states": ["TX", "CA"],
  "technologies": ["Solar", "Battery"],
  "change_types": ["new_planned", "new_operating", "modified", "retired"],
  "min_capacity_mw": 10,
  "target_months_back": 0,
  "deduplicate_across_runs": true,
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
| `deduplicate_across_runs` | Boolean | `true` | Skip changes already emitted for the same month, generator, and change type. Set to `false` to replay a month or run overlapping watchlists separately. |
| `max_items` | Integer | `50` | Limit the number of rows emitted per run. Accepted range is 1 to 1,000. |
| `current_source` | String | Auto-discovered | Override the newer workbook. Supply `previous_source` as well. Cloud runs accept official EIA-860M workbook URLs. Local runs also accept file paths and custom HTTP(S) URLs. |
| `previous_source` | String | Auto-discovered | Override the older workbook. Supply `current_source` as well. The explicit pair takes precedence over the release offset. |
| `current_month` | String | Inferred | Data month in `YYYY-MM` for the newer override. Supply this when the filename has no recognizable month. |
| `previous_month` | String | Inferred | Data month in `YYYY-MM` for the older override. It must precede the newer month. |

The Actor remembers up to 50,000 emitted changes in a shared named store. Run overlapping watchlists in sequence if you rely on the Actor's deduplication. Use `record_id` to make downstream writes safe to retry. For a long-running watch, set `max_items` above your expected volume or read the same release pair in consecutive runs with deduplication enabled.

## Output fields

Each dataset row describes one generator change. For a removal, generator attributes come from the last observed record and `source_month` still identifies the newer release where the generator is missing.

| Field | Type | Description |
| --- | --- | --- |
| `change_type` | String | One of the four change types listed above. |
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
| `is_preliminary` | Boolean | Always `true` for this monthly feed. |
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

Install `apify-client>=1,<2` in your automation environment to use the dictionary response interface shown below. Set `APIFY_TOKEN` and `APIFY_ACTOR_ID` to your token and deployed Actor ID. Schedule this script monthly with your job scheduler. [Apify Python client guide](https://docs.apify.com/academy/getting-started/apify-client)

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

Configure the `generator-change` pay-per-event price in Apify Console for commercial use. The Actor calls this event once per emitted row. The repository's [GitHub Actions workflow](.github/workflows/autonomous_ops.yml) builds the beta version on pushes to `main` and checks it every six hours when `APIFY_ACTOR_ID` and `APIFY_TOKEN` are configured. Telegram notifications use `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. The existing repair job uses `GEMINI_API_KEY`.

## Data source, attribution, and disclaimer

Data sourced from U.S. Energy Information Administration (EIA) Form EIA-860M. The monthly inventories and capacity figures are preliminary estimates subject to revision. The Actor and its derived change classifications are not endorsed by EIA. [Official EIA-860M release page](https://www.eia.gov/electricity/data/eia860m/)

When republishing an extract, credit EIA and include the publication dates of the releases used. Carry `source_month`, `previous_source_month`, and both workbook references into reports so readers can trace the comparison. The inventory month and the publication date are separate. [EIA Copyrights and Reuse](https://www.eia.gov/about/copyrights_reuse.php)

## MCP & AI Agent Integration

Connect this Actor to Claude Code with the Apify remote MCP server:

```sh
claude mcp add --transport http us-power-fleet-change-monitor "https://mcp.apify.com?tools=lingfong/us-power-fleet-change-monitor"
```

For other MCP-compatible AI clients, add this remote server configuration:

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

This Actor runs in **Limited permissions** mode. External AI agents can call it directly without an Apify account by presenting prepaid credentials through Apify AGI, including x402 USDC, MPP, or Skyfire. Calls are billed automatically per event.
