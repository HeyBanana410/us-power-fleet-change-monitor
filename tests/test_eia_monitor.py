from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
import xlwt
from openpyxl import Workbook

from src import main as actor_main
from src.main import change_fingerprint
from src.client import AsyncRetryClient
from src.delta_engine import compare_snapshots, filter_changes
from src.delta_engine import _capacity_change_pct, _net_capacity_change, _utility_scale
from src.eia_client import RELEASE_URL, Release, load_workbook, select_releases
from src.parser import parse_workbook

HEADER = [
    "Plant ID", "Generator ID", "Plant Name", "Entity Name", "Entity ID", "Plant State",
    "Technology", "Energy Source Code", "Nameplate Capacity (MW)", "Net Summer Capacity (MW)",
    "Status", "Planned Operation Month", "Planned Operation Year", "Retirement Month", "Retirement Year",
]


def unit(generator, capacity, status="OP", month=None, year=None, state="TX", technology="Solar Photovoltaic"):
    return (345, generator, "Example Plant", " Lone Star\nEnergy ", 456, state,
            technology, "SUN", capacity, "1,000", status, month, year, None, None)


def workbook(sheets, extension):
    stream = BytesIO()
    if extension == "xlsx":
        book = Workbook()
        book.remove(book.active)
        for index, (name, rows) in enumerate(sheets.items()):
            sheet = book.create_sheet(name)
            for row in [("EIA-860M Inventory",), *[()] * index, HEADER, *rows, (), ("Footnote: preliminary",)]:
                sheet.append(row)
    else:
        book = xlwt.Workbook()
        for index, (name, rows) in enumerate(sheets.items()):
            sheet = book.add_sheet(name)
            for y, row in enumerate([("EIA-860M Inventory",), *[()] * index, HEADER, *rows, (), ("Footnote",)]):
                for x, value in enumerate(row):
                    if value is not None:
                        sheet.write(y, x, value)
    book.save(stream)
    return stream.getvalue()


@pytest.fixture(params=["xlsx", "xls"])
def releases(request, tmp_path):
    extension = request.param
    directory = tmp_path / "fixtures #1"
    directory.mkdir()
    old = directory / f"december_generator2025.{extension}"
    new = directory / f"january_generator2026.{extension}"
    old.write_bytes(workbook({
        "Operating": [unit("01", 10), unit("retire", 8), unit("missing", 9), unit("same", 2),
                      unit("status-retire", 5)],
        "Planned": [unit("later", 20, "P", 6, 2026), unit("online", 9, "P", 1, 2026)],
        "Retired": [unit("historic", 15, "RE")],
    }, extension))
    retired = unit("retire", 8)[:10] + (None, None, None, 1, 2026)
    new.write_bytes(workbook({
        "Operating": [unit("01", 12.5), unit("new-op", 4, state="CA"), unit("online", 9), unit("same", 2),
                      unit("status-retire", 5, "(RE) Retired")],
        "Planned": [unit("later", 20, "P", 10, 2026), unit("new-plan", 6, "P", 1, 2027, technology="Batteries"),
                    unit("small", 0.5, "P")],
        "Retired": [retired, unit("historic", 15, "RE")],
    }, extension))
    return Release("2025-12", str(old)), Release("2026-01", str(new))


def test_workbook_changes_and_filters(releases):
    previous, current = releases
    old, new = (parse_workbook(Path(r.source).read_bytes(), r) for r in releases)
    assert len(new) == 10
    changes = list(compare_snapshots(old, new, previous, current))
    assert Counter(item["change_type"] for item in changes) == {
        "modified": 3, "new_operating": 1, "new_planned": 2, "retired": 3,
    }
    items = {item["generator_uid"]: item for item in changes}
    revised = items["345:01"]
    assert revised["changed_fields"] == {"nameplate_capacity_mw": {"old": 10.0, "new": 12.5}}
    assert revised["entity_id"] == "456" and revised["entity_name"] == "Lone Star Energy"
    assert revised["net_summer_capacity_mw"] == 1000.0
    assert revised["net_capacity_change_mw"] == 2.5
    assert revised["capacity_change_pct"] == 25.0
    assert revised["is_utility_scale"] is True
    assert revised["is_preliminary"] is True and "EIA-860M" in revised["source_note"]
    assert items["345:later"]["changed_fields"]["planned_operation_date"] == {"old": "2026-06", "new": "2026-10"}
    assert items["345:online"]["changed_fields"]["inventory_category"] == {"old": "planned", "new": "operating"}
    assert items["345:retire"]["retirement_date"] == "2026-01"
    assert items["345:retire"]["net_capacity_change_mw"] == -8.0
    assert items["345:status-retire"]["retirement_reason"] == "reported_retired"
    assert items["345:status-retire"]["verification_status"] == "reported"
    missing = items["345:missing"]
    assert missing["retirement_reason"] == "removed_from_inventory"
    assert missing["verification_status"] == "inferred"
    assert all(item["verification_status"] == "reported" for item in changes
               if item["retirement_reason"] != "removed_from_inventory")
    assert missing["source_url"] == current.source and missing["previous_source_url"] == previous.source
    assert len(list(filter_changes(changes, {}))) == 8
    options = {"states": [" tx "], "technologies": ["Battery"], "operator_filter": "STAR",
               "change_types": ["new_planned"], "min_capacity_mw": 6}
    assert list(filter_changes(changes, options)) == [items["345:new-plan"]]
    assert not list(filter_changes(changes, {**options, "min_capacity_mw": 6.1}))


def test_capacity_derivatives_handle_additions_retirements_and_bad_values():
    assert _net_capacity_change(None, {"nameplate_capacity_mw": 2.5}, "new_operating") == 2.5
    assert _net_capacity_change({"nameplate_capacity_mw": 8}, None, "retired") == -8
    assert _net_capacity_change({"nameplate_capacity_mw": "bad"}, {"nameplate_capacity_mw": 3}, "modified") is None
    assert _utility_scale({"nameplate_capacity_mw": None}, -1) is True
    assert _utility_scale({"nameplate_capacity_mw": "bad"}, None) is False


def test_capacity_change_pct_requires_positive_previous_capacity():
    assert _capacity_change_pct({"nameplate_capacity_mw": 120}, 28) == 23.33
    assert _capacity_change_pct({"nameplate_capacity_mw": 0}, 4) is None
    assert _capacity_change_pct({"nameplate_capacity_mw": None}, 4) is None
    assert _capacity_change_pct(None, 4) is None
    assert _capacity_change_pct({"nameplate_capacity_mw": 10}, None) is None


def test_change_fingerprint_includes_record_id_and_changed_state():
    base = {"record_id": "change-1", "generator_uid": "1:A", "change_type": "modified",
            "status": "OP", "nameplate_capacity_mw": 2.0, "changed_fields": {}}
    assert change_fingerprint(base) != change_fingerprint({**base, "record_id": "change-2"})
    assert change_fingerprint(base) != change_fingerprint({**base, "status": "RE"})


@pytest.mark.asyncio
async def test_release_discovery_offsets_and_remote_override():
    html = """<a href="archive/xls/november_generator2025.xls">old</a>
      <a href="xls/january_generator2026.xlsx?download=1">current</a>
      <a href="archive/xls/december_generator2025.xlsx">previous</a>
      <a href="https://other.test/february_generator2026.xlsx">external</a>
      <a href="xls/codes.xlsx">codes</a>"""

    def respond(request):
        return httpx.Response(200, content=html.encode() if str(request.url) == RELEASE_URL else b"workbook")

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as transport:
        client = AsyncRetryClient(client=transport)
        current, previous = await select_releases(client, {})
        assert (current.month, previous.month) == ("2026-01", "2025-12")
        offset = await select_releases(client, {"target_months_back": 1})
        assert (offset[0].month, offset[1].month) == ("2025-12", "2025-11")
        with pytest.raises(ValueError, match="two releases"):
            await select_releases(client, {"target_months_back": 2})
        explicit, _ = await select_releases(client, {
            "current_source": "https://fixture.test/current.xls", "current_month": "2026-01",
            "previous_source": "https://fixture.test/2025-12.xls",
        })
        assert await load_workbook(client, explicit) == b"workbook"
        with pytest.raises(ValueError, match="official EIA"):
            await load_workbook(client, explicit, at_home=True)


@pytest.mark.asyncio
async def test_actor_bills_each_emitted_record_and_skips_seen_changes(releases, monkeypatch):
    previous, current = releases
    actor = AsyncMock()
    actor.is_at_home = Mock(return_value=False)
    actor.log = Mock()
    actor.get_input.return_value = {"current_source": current.source, "previous_source": previous.source,
                                    "max_items": 1, "dedupStoreName": "test-power-watch"}
    store = actor.open_key_value_store.return_value
    data = {}
    store.get_value.side_effect = data.get
    store.set_value.side_effect = data.__setitem__
    monkeypatch.setattr(actor_main, "Actor", actor)

    await actor_main.main()
    await actor_main.main()
    assert actor.push_data.await_count == actor.charge.await_count == 2
    emitted = [call.args[0] for call in actor.push_data.await_args_list]
    assert emitted[0]["record_id"] != emitted[1]["record_id"]
    assert all(call.kwargs == {"event_name": "generator-change"} for call in actor.charge.await_args_list)
    billing = json.loads(data[actor_main.BILLING_KEY])
    assert billing[emitted[0]["record_id"]]["charged"] is True
    assert billing[emitted[1]["record_id"]]["charged"] is True

    # The billing ledger survives a missing fingerprint index and blocks a repeat charge.
    data[actor_main.DEDUP_KEY] = "[]"
    await actor_main.main()
    assert actor.charge.await_count == 2

    actor.open_key_value_store.reset_mock()
    actor.get_input.return_value["deduplicate_across_runs"] = False
    await actor_main.main()
    actor.open_key_value_store.assert_not_awaited()
    assert actor.push_data.await_args.args[0] == emitted[0]


@pytest.mark.asyncio
async def test_limited_permissions_sets_status_message(releases, monkeypatch):
    previous, current = releases
    actor = AsyncMock()
    actor.is_at_home = Mock(return_value=False)
    actor.log = Mock()
    actor.get_input.return_value = {"current_source": current.source, "previous_source": previous.source,
                                    "max_items": 1, "dedupStoreName": "restricted"}
    actor.open_key_value_store.side_effect = PermissionError("Limited permissions")
    monkeypatch.setattr(actor_main, "Actor", actor)
    await actor_main.main()
    actor.set_status_message.assert_awaited_once()
    assert "Limited permissions" in actor.set_status_message.await_args.args[0]
