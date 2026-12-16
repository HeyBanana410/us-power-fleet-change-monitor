# EIA-860M data sources

The Actor uses the U.S. Energy Information Administration's Preliminary Monthly Electric Generator Inventory (Form EIA-860M). The monthly inventory supplements annual Form EIA-860. EIA's survey scope is plants with at least 1 MW of combined nameplate capacity. This plant-level scope is separate from the Actor's generator-level filters. EIA provides a release date, the next scheduled release and archived workbooks. [EIA-860M release page](https://www.eia.gov/electricity/data/eia860m/)

`source_month` denotes the data month. For example, EIA lists November 24, 2026 as the release date for its October 2026 inventory. A report becomes visible to the Actor only after EIA publishes a downloadable workbook. The loader probes the candidate newer file and can fall back to an older pair. [EIA release page and calendar](https://www.eia.gov/electricity/data/eia860m/)

## Workbook coverage

The parser supports `.xls` and `.xlsx`. It requires `Operating` and `Planned` and reads `Retired`, `Operating_PR`, `Planned_PR` and `Retired_PR` when present. It looks for a header containing Plant ID and Generator ID in each supported sheet. Other sheets are outside the comparison scope. In case of duplicate generator IDs, a planned or operating row takes precedence over a retired row.

| Source columns | Normalized values |
| --- | --- |
| Plant ID and Generator ID | `generator_uid` |
| Plant Name and Plant State or State | `plant_name`, `state` |
| Entity, Operator or Utility Name and ID | `entity_name`, `entity_id` |
| Technology and Energy Source Code / Energy Source 1 / Fuel Type / Energy Source | `technology`, `fuel_type` |
| Nameplate Capacity and Net Summer Capacity, with or without MW in the header | `nameplate_capacity_mw`, `net_summer_capacity_mw` |
| Status or Generator Status | `status` |
| Planned Operation or Planned Operating date, month and year | `planned_operation_date` |
| Retirement or Planned Retirement date, month and year | `retirement_date` |
| Inventory tab and source workbook | `inventory_category`, source URLs and source months |

## Attribution

The underlying EIA-860M inventory is public U.S. government data. EIA requests agency and publication-date attribution when reusing its information. Cite the U.S. Energy Information Administration, Form EIA-860M, and the release dates and URLs of both workbooks when publishing derived changes. The repository's [MIT License](../LICENSE) covers the software. [EIA reuse policy](https://www.eia.gov/about/copyrights_reuse.php)
