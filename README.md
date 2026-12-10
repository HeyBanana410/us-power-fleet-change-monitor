# US Power Fleet Change Monitor

This Apify Actor compares monthly generator inventories from the [EIA-860M release page](https://www.eia.gov/electricity/data/eia860m/). Each record identifies an addition, revision, or retirement by EIA plant and generator ID. EIA describes the monthly inventories and capacity estimates as preliminary and subject to revision.

## 3-minute new project checklist

1. Create an Actor in the Apify Console and note its Actor ID.
2. Configure GitHub Actions secrets: `APIFY_ACTOR_ID`, `APIFY_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `GEMINI_API_KEY`. Set optional variable `GEMINI_MODEL` if needed.
   Before `APIFY_ACTOR_ID` and `APIFY_TOKEN` are configured, workflows run the `pytest` suite only and automatically skip cloud canary operations.
3. Clone this repository and install the dependencies below.
4. Connect the Actor to this GitHub repository in Apify, run `pytest`, then push to `main`. The workflow tests the repository, deploys its source and tags the successful Apify build as `beta`, runs a beta smoke test, and reports via Telegram. A scheduled canary runs every six hours.

## Inputs and outputs

- The default input compares the latest release with the previous release. Set `target_months_back` to 1 to compare the second and third newest releases.
- Filter by `states`, `technologies`, `operator_filter`, `change_types` or `min_capacity_mw`. The defaults include all change types at or above 1 MW, with at most 50 output records.
- Set `current_source` and `previous_source` to override discovery. Apify cloud accepts official EIA-860M workbook URLs. Local runs also accept local paths and custom HTTP(S) URLs. Set `current_month` and `previous_month` as `YYYY-MM` when the filename does not identify the data month.
- `modified` includes the changed fields and each old and new value. A planned generator that appears under Operating in the next release remains the same generator and is reported as `modified`. For `retired` changes, `retirement_reason` distinguishes an EIA retirement entry or status from removal from the inventory. Removal records retain the last observed unit fields.
- The Named Key-Value Store remembers up to 50,000 emitted month, generator, and change type combinations. Set `deduplicate_across_runs` to false to emit the same changes again. Serialize runs if strict cross-run deduplication is required, since the store check and update are separate operations.
- Each emitted item is billed with `Actor.charge(event_name="generator-change")`. Configure that event and its price in Apify Console before commercial use.
- `ops/canary_monitor.py` reads `APIFY_ACTOR_ID`, `APIFY_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `CANARY_INPUT_JSON`. It forces cross-run deduplication off for reproducible smoke tests.
- `ops/ai_fixer.py` fetches the failed run log, requests a constrained Gemini patch, runs pytest, and only then pushes an `autofix/*` branch.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
python -m src
```

For an offline run, supply the Actor input via the local Apify storage input record, for example:

```json
{
  "current_source": "fixtures/2026-10.xlsx",
  "previous_source": "fixtures/2026-09.xls",
  "deduplicate_across_runs": false
}
```

## GitHub automation

`.github/workflows/autonomous_ops.yml` runs on pushes to `main`, manually, and every six hours. A main push runs unit tests, uploads and builds the source with the Apify CLI using the `beta` build tag, then runs the canary. Scheduled and manual runs check the current beta build. Failed, repairable Actor runs can trigger a Gemini proposal; the patch must compile and pass the test suite before it is committed and pushed to an `autofix/<run>-<attempt>` branch.

Set repository Actions permissions to allow workflow write access for `GITHUB_TOKEN` if you want the repair job to push its branch. Review autofix branches before merging or deploying them.
