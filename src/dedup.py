"""Named Key-Value Store deduplication with a bounded FIFO key index."""
import json

MAX_KEYS = 50_000
INDEX_KEY = "__dedup_index__"


class Deduplicator:
    def __init__(self, store, enabled: bool = True, limit: int = MAX_KEYS):
        self.store, self.enabled, self.limit = store, enabled, limit

    async def seen_or_remember(self, record_id: str) -> bool:
        if not self.enabled:
            return False
        key = f"item:{record_id}"
        if await self.store.get_value(key) is not None:
            return True
        await self.store.set_value(key, True)
        raw = await self.store.get_value(INDEX_KEY)
        index = json.loads(raw) if raw else []
        index.append(record_id)
        while len(index) > self.limit:
            oldest = index.pop(0)
            await self.store.delete_value(f"item:{oldest}")
        await self.store.set_value(INDEX_KEY, json.dumps(index))
        return False
