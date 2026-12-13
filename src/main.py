"""Apify entry point for the EIA-860M monthly change monitor."""
import asyncio

from apify import Actor

from .client import AsyncRetryClient
from .dedup import Deduplicator
from .delta_engine import compare_snapshots, filter_changes
from .eia_client import load_workbook, select_releases
from .parser import parse_workbook

import hashlib
import json

DEDUP_KEY = "seen_fingerprints.json"
MAX_FINGERPRINTS = 50_000


def change_fingerprint(item: dict) -> str:
    """Fingerprint a change ID together with the state that can make it new."""
    state = [
        item.get("record_id"), item.get("generator_uid"), item.get("change_type"),
        item.get("status"), item.get("nameplate_capacity_mw"),
        item.get("net_summer_capacity_mw"), item.get("retirement_date"),
        item.get("changed_fields", {}),
    ]
    return hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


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

        store = None
        fingerprints = set()
        store_name = str(options.get("dedupStoreName") or "").strip()
        if not options.get("deduplicate_across_runs", True):
            store_name = ""
        if store_name:
            try:
                store = await Actor.open_key_value_store(name=store_name)
                raw = await store.get_value(DEDUP_KEY)
                if isinstance(raw, str):
                    raw = json.loads(raw)
                if isinstance(raw, list):
                    fingerprints.update(v for v in raw if isinstance(v, str))
            except Exception as exc:
                Actor.log.warning("Named dedup store unavailable; emitting all changes: %s", exc)
                await Actor.set_status_message(f"Cross-run deduplication unavailable; emitting all changes. Reason: {exc}")
                store = None
        changes = compare_snapshots(previous_records, current_records, previous, current)
        pushed = 0
        for item in filter_changes(changes, options):
            fingerprint = change_fingerprint(item)
            if store is not None and fingerprint in fingerprints:
                continue
            await Actor.push_data(item)
            await Actor.charge(event_name="generator-change")
            if store is not None:
                try:
                    fingerprints.add(fingerprint)
                    fingerprints = set(list(fingerprints)[-MAX_FINGERPRINTS:])
                    await store.set_value(DEDUP_KEY, json.dumps(list(fingerprints)))
                except Exception as exc:
                    Actor.log.warning("Could not update named dedup store; continuing: %s", exc)
                    await Actor.set_status_message(f"Cross-run deduplication history save failed. Reason: {exc}")
                    store = None
            pushed += 1
            if pushed >= max_items:
                break
        Actor.log.info("Emitted %s changes for %s vs %s", pushed, current.month, previous.month)
