# US Power Fleet Change Monitor

Production ready starter repository for an Apify Python Actor. It includes lifecycle handling, a retrying async HTTP client, bounded cross-run deduplication, per-event charging, a public JSON example source, CI canary operations, and a constrained AI repair path.

## 3-minute new project checklist

1. Create an Actor in the Apify Console and note its Actor ID.
2. Configure GitHub Actions secrets: `APIFY_ACTOR_ID`, `APIFY_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `GEMINI_API_KEY`. Set optional variable `GEMINI_MODEL` if needed.
   Before `APIFY_ACTOR_ID` and `APIFY_TOKEN` are configured, workflows run the `pytest` suite only and automatically skip cloud canary operations.
3. Clone this repository and run `python scripts/bootstrap.py --slug my-new-actor --title "My New Actor" --event matched-item`.
4. Connect the Actor to this GitHub repository in Apify, run `pytest`, then push to `main`. The workflow tests the repository, deploys its source and tags the successful Apify build as `beta`, runs a beta smoke test, and reports via Telegram. A scheduled canary runs every six hours.

## Template features

- `.actor/` defines the input contract and dataset output table.
- `src/main.py` demonstrates the Apify SDK lifecycle and fetches public JSONPlaceholder records.
- `src/client.py` retries transient HTTP and JSON failures with bounded exponential backoff.
- `src/dedup.py` tracks IDs in a named Key-Value Store and evicts the oldest IDs above 50,000. `deduplicate_across_runs: false` bypasses reads and writes.
- Each emitted item is billed with `Actor.charge(event_name="generator-change")`. Configure that event and its price in Apify Console before commercial use.
- `ops/canary_monitor.py` reads `APIFY_ACTOR_ID`, `APIFY_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `CANARY_INPUT_JSON`. It forces cross-run deduplication off for reproducible smoke tests.
- `ops/ai_fixer.py` fetches the failed run log, requests a constrained Gemini patch, runs pytest, and only then pushes an `autofix/*` branch.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
python scripts/bootstrap.py --slug my-new-actor --title "My New Actor" --event matched-item
```

The example accepts `max_items` (default 10), `deduplicate_across_runs` (default true), and `source_url` (restricted to the public JSONPlaceholder host). The store name is derived from the Actor slug.

## GitHub automation

`.github/workflows/autonomous_ops.yml` runs on pushes to `main`, manually, and every six hours. A main push runs unit tests, uploads and builds the source with the Apify CLI using the `beta` build tag, then runs the canary. Scheduled and manual runs check the current beta build. Failed, repairable Actor runs can trigger a Gemini proposal; the patch must compile and pass the test suite before it is committed and pushed to an `autofix/<run>-<attempt>` branch.

Set repository Actions permissions to allow workflow write access for `GITHUB_TOKEN` if you want the repair job to push its branch. Review autofix branches before merging or deploying them.
