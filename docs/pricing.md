# Pricing

The Store uses pay-per-event pricing with two configured events. The rates below are in USD and come from the public Actor configuration checked on December 17, 2026. [Apify Store](https://apify.com/lingfong/us-power-fleet-change-monitor) · [Apify pricing mechanics](https://docs.apify.com/actors/monetize/pay-per-event)

| Event | What triggers it | Current listed rate |
| --- | --- | --- |
| Actor Start (`apify-actor-start`) | Apify charges at run start, including runs that produce zero rows or fail after starting. At the default 1 GB there is one start event. Higher allocations can incur multiple start units. | $0.00005 per start unit at all listed tiers |
| Generator Change Record (`generator-change`) | The Actor attempts one event after a qualifying change is written to the dataset, subject to the charge ledger when enabled. | $0.015 Free, $0.0135 Bronze, $0.012 Silver, $0.0105 Gold per event |

**A run with zero emitted changes has zero generator-change events. The start fee still applies.** At default memory, a zero-change run costs $0.00005 in the listed events. A run with 10 charged changes at Free tier costs $0.15005. Check your subscription rate, configured memory and the run's actual charged events.

## Delivery and billing history

- With `deduplicate_across_runs: true` and a readable named `dedupStoreName`, the Actor skips fingerprints already in `seen_fingerprints.json`. The fingerprint incorporates the record ID and selected state, including status, capacity, retirement date and `changed_fields`. A new fingerprint can be delivered with a previously seen `record_id`.
- Before writing a row, the Actor saves its fingerprint. If that save fails the row and charge are skipped. A failed dataset write triggers a best-effort fingerprint rollback.
- After a row is written, `charge_states.json` keyed by `record_id` suppresses repeat attempts for previously charged, in-flight or uncertain attempts. The Actor writes a `charging` intent before calling the charging API. If persisting the intent fails, the delivered row is retained without a custom charge attempt.
- A successful SDK call records the state as charged. The implementation does not inspect the returned charged count. An exception leads to a best-effort `charge_unknown` marker, so the actual charged events in Apify are the billing record of reference.
- Without an accessible named store, or with cross-run deduplication disabled, the Actor still attempts to charge each emitted change. Repeating the same release pair can repeat both the rows and the event charges.
- Both histories are bounded at 50,000 entries. Store updates, dataset writes and billing are separate operations. Use one serial schedule per store to reduce cross-run races. Recreating a store or evicting entries can allow past results to reappear or be charged again.
