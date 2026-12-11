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
    try:
        response = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                                 json={"chat_id": chat_id, "text": message}, timeout=15)
        response.raise_for_status()
    except requests.RequestException as error:
        # The Telegram request URL contains the bot token.
        status = error.response.status_code if error.response is not None else type(error).__name__
        raise RuntimeError(f"Telegram notification failed ({status})") from None


def api(session, method, path, *, envelope=True, **kwargs):
    response = session.request(method, f"{API}/{path}", timeout=(10, 30), **kwargs)
    response.raise_for_status()
    payload = response.json()
    return payload["data"] if envelope else payload


def run_canary(state=None):
    actor_id = os.getenv("APIFY_ACTOR_ID", "").strip()
    token = os.getenv("APIFY_TOKEN", "").strip()
    if not actor_id or not token:
        raise ValueError("APIFY_ACTOR_ID and APIFY_TOKEN are required.")
    overrides = json.loads(os.getenv("CANARY_INPUT_JSON", "{}"))
    if not isinstance(overrides, dict):
        raise ValueError("CANARY_INPUT_JSON must be a JSON object.")
    input_data = DEFAULT_INPUT | overrides
    input_data["deduplicate_across_runs"] = False
    input_data["max_items"] = max(1, min(10, int(input_data["max_items"])))
    actor_path = "actors/" + quote(actor_id.replace("/", "~"), safe="~")
    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {token}"
        actor = api(session, "GET", actor_path)
        if not ((actor.get("taggedBuilds") or {}).get("beta") or {}).get("buildId"):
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
        if not isinstance(items, list):
            raise RuntimeError(f"Canary dataset response must be a JSON array; got {type(items).__name__}")
        if not items:
            raise RuntimeError("Canary dataset returned 0 items")
        if not all(
            isinstance(item, dict) and item.get("generator_uid")
            and item.get("change_type") in CHANGE_TYPES and item.get("source_month")
            and item.get("is_preliminary") is True for item in items
        ):
            invalid = next((index for index, item in enumerate(items) if not (
                isinstance(item, dict) and item.get("generator_uid")
                and item.get("change_type") in CHANGE_TYPES and item.get("source_month")
                and item.get("is_preliminary") is True
            )), None)
            raise RuntimeError(f"Canary dataset returned {len(items)} item(s); item {invalid} failed schema validation")
        return run["id"], len(items)


def main():
    state = {"ok": False, "repairable": False}
    try:
        run_id, count = run_canary(state)
        message = f"🟢 US Power Fleet Change Monitor beta canary passed ({count} item(s)). Run: {run_id}"
        state["ok"] = True
    except Exception as exc:
        state.setdefault("summary", f"{type(exc).__name__}: {exc}")
        message = f"🔴 US Power Fleet Change Monitor beta canary failed: {type(exc).__name__}: {exc}"
    Path(".canary-state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(message)
    try:
        notify(message)
    except RuntimeError as error:
        print(error)
        return 1
    return 0 if state["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
