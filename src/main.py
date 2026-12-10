"""Example Actor: fetch public JSONPlaceholder records and emit normalized items."""
from urllib.parse import urlparse

from apify import Actor

from .client import AsyncRetryClient
from .dedup import Deduplicator
from .normalizer import normalize_record

DEFAULT_URL = "https://jsonplaceholder.typicode.com/posts"
ALLOWED_HOSTS = {"jsonplaceholder.typicode.com"}


async def main():
    async with Actor:
        actor_input = await Actor.get_input() or {}
        max_items = max(1, min(int(actor_input.get("max_items", 10)), 1000))
        enabled = bool(actor_input.get("deduplicate_across_runs", True))
        source_url = actor_input.get("source_url", DEFAULT_URL)
        parsed = urlparse(source_url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise ValueError("source_url must use the approved public JSONPlaceholder host")
        store = await Actor.open_key_value_store("us-power-fleet-change-monitor-dedup")
        dedup = Deduplicator(store, enabled=enabled)
        async with AsyncRetryClient() as client:
            records = await client.get_json(source_url)
        if not isinstance(records, list):
            raise ValueError("source endpoint must return a JSON array")
        pushed = 0
        for raw in records:
            if pushed >= max_items:
                break
            item = normalize_record(raw, source_url)
            if await dedup.seen_or_remember(item["record_id"]):
                continue
            await Actor.push_data(item)
            await Actor.charge(event_name="generator-change")
            pushed += 1
        Actor.log.info("Emitted %s records", pushed)
