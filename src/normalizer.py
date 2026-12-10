"""Normalize a JSONPlaceholder item into the public dataset contract."""
from datetime import datetime, timezone


def normalize_record(item: dict, source_url: str) -> dict:
    record_id = str(item.get("id", "")).strip()
    title = " ".join(str(item.get("title", "")).split())
    body = " ".join(str(item.get("body", "")).split())
    if not record_id or not title:
        raise ValueError("source record requires an id and title")
    return {"record_id": record_id, "title": title, "body": body,
            "source_url": f"{source_url.rstrip('/')}/{record_id}",
            "fetched_at": datetime.now(timezone.utc).isoformat()}
