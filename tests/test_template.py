import asyncio
import json
from pathlib import Path

import pytest

from scripts import bootstrap
from src.dedup import Deduplicator, INDEX_KEY
from src.normalizer import normalize_record


class MemoryStore:
    def __init__(self):
        self.data = {}

    async def get_value(self, key):
        return self.data.get(key)

    async def set_value(self, key, value):
        if value is None:
            self.data.pop(key, None)
        else:
            self.data[key] = value

    async def delete_value(self, key):
        self.data.pop(key, None)


def test_dedup_fifo_evicts_oldest_at_limit():
    store = MemoryStore()
    dedup = Deduplicator(store, limit=2)
    assert asyncio.run(dedup.seen_or_remember("a")) is False
    asyncio.run(dedup.seen_or_remember("b"))
    asyncio.run(dedup.seen_or_remember("c"))
    assert "item:a" not in store.data
    assert json.loads(store.data[INDEX_KEY]) == ["b", "c"]


def test_dedup_disabled_does_not_touch_store():
    store = MemoryStore()
    assert asyncio.run(Deduplicator(store, enabled=False).seen_or_remember("x")) is False
    assert store.data == {}


def test_normalize_record_collapses_whitespace():
    item = normalize_record({"id": 12, "title": "  hello\n world ", "body": " a  b "}, "https://example.test/posts")
    assert item["record_id"] == "12"
    assert item["title"] == "hello world"
    assert item["body"] == "a b"
    assert item["source_url"].endswith("/12")
    assert item["fetched_at"].endswith("+00:00")


def test_charge_event_skeleton_is_present():
    source = (Path(__file__).parents[1] / "src" / "main.py").read_text(encoding="utf-8")
    assert 'Actor.charge(event_name="generator-change")' in source


def test_bootstrap_replaces_placeholders_and_removes_template_file(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, "ROOT", tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text('US Power Fleet Change Monitor generator-change us-power-fleet-change-monitor-dedup', encoding="utf-8")
    (tmp_path / "README.md").write_text("us-power-fleet-change-monitor", encoding="utf-8")
    (tmp_path / "TEMPLATE.md").write_text("remove me", encoding="utf-8")
    bootstrap.bootstrap("my-new-actor", "My New Actor", "matched-item")
    assert (tmp_path / "src" / "main.py").read_text(encoding="utf-8") == "My New Actor matched-item my-new-actor-dedup"
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "my-new-actor"
    assert not (tmp_path / "TEMPLATE.md").exists()


def test_bootstrap_rejects_non_kebab_slug():
    with pytest.raises(ValueError):
        bootstrap.bootstrap("My Actor", "My Actor", "matched-item")
