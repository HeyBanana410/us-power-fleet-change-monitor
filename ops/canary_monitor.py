"""Run a beta-tagged smoke test and report its result to Telegram."""
import json
import os
import time
from pathlib import Path
from urllib.parse import quote

import requests

API = "https://api.apify.com/v2"
TERMINAL = {"SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED"}
DEFAULT_INPUT = {"deduplicate_across_runs": False, "max_items": 10}
CHANGE_TYPES = {"new_planned", "new_operating", "modified", "retired"}


def notify(message: str) -> None:
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print(message)
        return
    response = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                             json={"chat_id": chat_id, "text": message}, timeout=15)
    response.raise_for_status()


def api(session, method, path, *, envelope=True, **kwargs):
    response = session.request(method, f"{API}/{path}", timeout=(10, 30), **kwargs)
    response.raise_for_status()
    payload = response.json()
    return payload["data"] if envelope else payload


def run_canary(state=None):
    actor_id, token = os.environ["APIFY_ACTOR_ID"], os.environ["APIFY_TOKEN"]
    input_data = DEFAULT_INPUT | json.loads(os.getenv("CANARY_INPUT_JSON", "{}"))
    input_data["deduplicate_across_runs"] = False
    input_data["max_items"] = max(1, min(10, int(input_data["max_items"])))
    actor_path = "actors/" + quote(actor_id.replace("/", "~"), safe="~")
    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {token}"
        actor = api(session, "GET", actor_path)
        if not actor.get("taggedBuilds", {}).get("beta", {}).get("buildId"):
            raise RuntimeError("Apify Actor has no beta build tag")
        run = api(session, "POST", f"{actor_path}/runs", params={"build": "beta", "timeout": 480}, json=input_data)
        if state is not None:
            state["run_id"] = run["id"]
        deadline = time.monotonic() + 525
        while time.monotonic() < deadline:
            run = api(session, "GET", f"actor-runs/{run['id']}")
            if run["status"] in TERMINAL:
                break
            time.sleep(5)
        if run["status"] != "SUCCEEDED":
            if state is not None:
                state["repairable"] = run["status"] in {"FAILED", "TIMED-OUT"}
                state["summary"] = f"Canary run ended with {run['status']}"
            raise RuntimeError(f"beta run status: {run['status']}")
        items = api(session, "GET", f"datasets/{run['defaultDatasetId']}/items",
                    envelope=False, params={"limit": 10})
        if not isinstance(items, list) or not items or not all(
            isinstance(item, dict) and item.get("generator_uid")
            and item.get("change_type") in CHANGE_TYPES and item.get("source_month")
            and item.get("is_preliminary") is True for item in items
        ):
            raise RuntimeError("Canary dataset is empty or invalid")
        return run["id"], len(items)


def main():
    state = {"repairable": False}
    try:
        run_id, count = run_canary(state)
        message = f"🟢 US Power Fleet Change Monitor beta canary passed ({count} item(s)). Run: {run_id}"
        print(message)
        notify(message)
        Path(".canary-state.json").write_text(json.dumps({**state, "ok": True}, indent=2), encoding="utf-8")
    except Exception as exc:
        state["summary"] = f"{type(exc).__name__}: {exc}"
        Path(".canary-state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        message = f"🔴 US Power Fleet Change Monitor beta canary failed: {type(exc).__name__}: {exc}"
        print(message)
        try:
            notify(message)
        except requests.RequestException as notify_error:
            print(f"Telegram notification failed: {notify_error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
