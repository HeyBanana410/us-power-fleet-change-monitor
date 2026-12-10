from contextlib import nullcontext
import json
from unittest.mock import Mock

import pytest
import requests

from ops import canary_monitor


@pytest.fixture
def canary_session(monkeypatch):
    monkeypatch.setenv("APIFY_ACTOR_ID", "owner/monitor")
    monkeypatch.setenv("APIFY_TOKEN", "test-token")
    monkeypatch.delenv("CANARY_INPUT_JSON", raising=False)
    session = Mock(headers={})
    response = session.request.return_value
    monkeypatch.setattr(canary_monitor.requests, "Session", lambda: nullcontext(session))
    return session, response


def test_canary_uses_beta_and_validates_raw_dataset_array(canary_session, monkeypatch):
    session, response = canary_session
    monkeypatch.setattr(canary_monitor.time, "sleep", Mock())
    response.json.side_effect = [
        {"data": {"taggedBuilds": {"beta": {"buildId": "build"}}}},
        {"data": {"id": "run"}},
        {"data": {"status": "RUNNING", "id": "run"}},
        {"data": {"status": "SUCCEEDED", "id": "run", "defaultDatasetId": "dataset"}},
        [{"generator_uid": "1:G1", "change_type": "modified",
          "source_month": "2026-10", "is_preliminary": True}] * 10,
    ]

    assert canary_monitor.run_canary() == ("run", 10)
    assert session.headers["Authorization"] == "Bearer test-token"
    launch = session.request.call_args_list[1]
    assert launch.args == ("POST", f"{canary_monitor.API}/actors/owner~monitor/runs")
    assert launch.kwargs["params"]["build"] == "beta"
    assert launch.kwargs["json"] == {"max_items": 10, "deduplicate_across_runs": False}
    assert session.request.call_args.args == ("GET", f"{canary_monitor.API}/datasets/dataset/items")


@pytest.mark.parametrize("status, expected_exit, repairable", [
    ("SUCCEEDED", 0, False),
    ("FAILED", 1, True),
    ("ABORTED", 1, False),
])
def test_canary_entry_point_reports_run_and_writes_state(
    canary_session, monkeypatch, tmp_path, status, expected_exit, repairable
):
    session, response = canary_session
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-bot")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test-chat")
    monkeypatch.setenv("CANARY_INPUT_JSON", '{"deduplicate_across_runs": true, "max_items": 500}')
    send = Mock()
    monkeypatch.setattr(canary_monitor.requests, "post", send)
    response.json.side_effect = [
        {"data": {"taggedBuilds": {"beta": {"buildId": "build"}}}},
        {"data": {"id": "run"}},
        {"data": {"status": status, "id": "run", "defaultDatasetId": "dataset"}},
        [{"generator_uid": "1:G1", "change_type": "modified",
          "source_month": "2026-10", "is_preliminary": True}],
    ]

    assert canary_monitor.main() == expected_exit
    state = json.loads((tmp_path / ".canary-state.json").read_text(encoding="utf-8"))
    assert (state["ok"], state["repairable"], state["run_id"]) == (expected_exit == 0, repairable, "run")
    assert session.request.call_args_list[1].kwargs["json"] == canary_monitor.DEFAULT_INPUT
    send.assert_called_once()
    assert send.call_args.args == ("https://api.telegram.org/bottest-bot/sendMessage",)
    assert send.call_args.kwargs["json"]["chat_id"] == "test-chat"
    assert ("passed" if expected_exit == 0 else status) in send.call_args.kwargs["json"]["text"]


@pytest.mark.parametrize("variable, value, message", [
    ("APIFY_TOKEN", "", "APIFY_ACTOR_ID and APIFY_TOKEN"),
    ("CANARY_INPUT_JSON", "null", "must be a JSON object"),
])
def test_canary_rejects_invalid_configuration_before_network(canary_session, monkeypatch, variable, value, message):
    session, _ = canary_session
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValueError, match=message):
        canary_monitor.run_canary()
    session.request.assert_not_called()


def test_missing_beta_tag_is_reported_without_starting_run(canary_session):
    session, response = canary_session
    response.json.return_value = {"data": {"taggedBuilds": None}}
    with pytest.raises(RuntimeError, match="no beta build tag"):
        canary_monitor.run_canary()
    session.request.assert_called_once()


def test_telegram_failure_preserves_smoke_result_and_redacts_token(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-bot")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test-chat")
    monkeypatch.setattr(canary_monitor, "run_canary", Mock(return_value=("run", 1)))
    response = requests.Response()
    response.status_code = 403
    response.url = "https://api.telegram.org/bottest-bot/sendMessage"
    send = Mock(return_value=response)
    monkeypatch.setattr(canary_monitor.requests, "post", send)

    assert canary_monitor.main() == 1
    assert json.loads((tmp_path / ".canary-state.json").read_text(encoding="utf-8")) == {
        "ok": True, "repairable": False,
    }
    output = capsys.readouterr().out
    assert "Telegram notification failed (403)" in output
    assert "test-bot" not in output
    send.assert_called_once()
