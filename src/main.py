"""Apify entry point for the EIA-860M monthly change monitor."""
import asyncio

from apify import Actor

from .client import AsyncRetryClient
from .dedup import Deduplicator
from .delta_engine import compare_snapshots, filter_changes
from .eia_client import load_workbook, select_releases
from .parser import parse_workbook

DEDUP_STORE = "us-power-fleet-change-monitor-dedup"


async def main():
    async with Actor:
        options = await Actor.get_input() or {}
        max_items = max(1, min(int(options.get("max_items", 50)), 1000))
        async with AsyncRetryClient(timeout=60) as client:
            current, previous = await select_releases(client, options)
            current_bytes, previous_bytes = await asyncio.gather(
                load_workbook(client, current, at_home=Actor.is_at_home()),
                load_workbook(client, previous, at_home=Actor.is_at_home()),
            )
        current_records = await asyncio.to_thread(parse_workbook, current_bytes, current)
        previous_records = await asyncio.to_thread(parse_workbook, previous_bytes, previous)

        enabled = options.get("deduplicate_across_runs", True)
        store = await Actor.open_key_value_store(name=DEDUP_STORE) if enabled else None
        dedup = Deduplicator(store, enabled=enabled)
        changes = compare_snapshots(previous_records, current_records, previous, current)
        pushed = 0
        for item in filter_changes(changes, options):
            if await dedup.contains(item["record_id"]):
                continue
            await Actor.push_data(item)
            await Actor.charge(event_name="generator-change")
            await dedup.remember(item["record_id"])
            pushed += 1
            if pushed >= max_items:
                break
        Actor.log.info("Emitted %s changes for %s vs %s", pushed, current.month, previous.month)
