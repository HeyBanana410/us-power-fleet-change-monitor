"""Named Key-Value Store deduplication with a bounded FIFO key index."""
import json

MAX_KEYS = 50_000
INDEX_KEY = "__dedup_index__"


class Deduplicator:
    def __init__(self, store, enabled: bool = True, limit: int = MAX_KEYS):
        self.store, self.enabled, self.limit = store, enabled, limit

    async def seen_or_remember(self, record_id: str) -> bool:
        if await self.contains(record_id):
            return True
        await self.remember(record_id)
        return False

    async def contains(self, record_id: str) -> bool:
        return self.enabled and await self.store.get_value(f"item-{record_id}") is not None

    async def remember(self, record_id: str) -> None:
        if not self.enabled:
            return
        raw = await self.store.get_value(INDEX_KEY)
        index = json.loads(raw) if raw else []
        if record_id not in index:
            index.append(record_id)
        cutoff = max(0, len(index) - self.limit)
        evicted, index = index[:cutoff], index[cutoff:]
        await self.store.set_value(f"item-{record_id}", True)
        await self.store.set_value(INDEX_KEY, json.dumps(index))
        for oldest in evicted:
            await self.store.set_value(f"item-{oldest}", None)
