# Demonstration. Run once per EIA release from your scheduler and avoid overlap.
# Use the same named store on every run. The Actor's limited permissions allow
# reuse of storage it created. Typing the name of unrelated storage alone does
# not grant access. With no readable store, matching events can recur and incur
# new charges. Apify's Actor Start charge also applies to runs with zero changes.

import os

from apify_client import ApifyClient


def main() -> None:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token or token == "YOUR_APIFY_TOKEN":
        raise SystemExit("Set APIFY_TOKEN to your own Apify API token (placeholder: YOUR_APIFY_TOKEN).")

    client = ApifyClient(token)
    run_input = {
        "target_months_back": 0,
        "states": ["TX"],
        "min_capacity_mw": 10,
        "max_items": 50,
        "deduplicate_across_runs": True,
        "dedupStoreName": "eia860m-texas-monitor",
    }
    run = client.actor("lingfong/us-power-fleet-change-monitor").call(run_input=run_input)
    if run is None:
        raise SystemExit("Apify did not return run information.")
    print(f"run_id: {run['id']}")
    print(f"status: {run['status']}")
    if run["status"] != "SUCCEEDED":
        raise SystemExit("Check the run log in Apify Console.")
    print(f"dataset_id: {run['defaultDatasetId']}")


if __name__ == "__main__":
    main()
