from contextlib import nullcontext
from unittest.mock import Mock

from ops import canary_monitor


def test_canary_uses_beta_and_validates_raw_dataset_array(monkeypatch):
    monkeypatch.setenv("APIFY_ACTOR_ID", "owner/monitor")
    monkeypatch.setenv("APIFY_TOKEN", "test-token")
    monkeypatch.delenv("CANARY_INPUT_JSON", raising=False)
    payloads = [
        {"data": {"taggedBuilds": {"beta": {"buildId": "build"}}}},
        {"data": {"id": "run"}},
        {"data": {"status": "SUCCEEDED", "id": "run", "defaultDatasetId": "dataset"}},
        [{"generator_uid": "1:G1", "change_type": "modified",
          "source_month": "2026-10", "is_preliminary": True}] * 10,
    ]
    session_factory = Mock()
    session = Mock(headers={})
    response = Mock()
    response.json.side_effect = payloads
    session.request.return_value = response
    session_factory.return_value = nullcontext(session)
    monkeypatch.setattr(canary_monitor.requests, "Session", session_factory)

    assert canary_monitor.run_canary() == ("run", 10)
    launch = session.request.call_args_list[1]
    assert launch.kwargs["params"]["build"] == "beta"
    assert launch.kwargs["json"] == {"max_items": 10, "deduplicate_across_runs": False}
