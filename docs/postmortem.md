# Video generation outage

**Fictional incident exercise · EDXSO DevSecOps assignment**

## Summary and impact

A Friday frontend release shipped an API base URL of `http://localhost:8000/api`. In a customer's browser, that address refers to the customer's computer. Sign-ups continued, but the Generate Video workflow failed. Credits were still deducted even though the failed attempts produced no video. Support received the first report at 12:40 IST, and the previous frontend version was restored at 14:10 IST.

The exercise records 312 failed generations. Those attempts are a reconciliation population rather than a count of distinct customers. A single customer may retry more than once. The exercise gives no affected credit amount or unique-account count, so those figures require ledger evidence. The known customer-facing failure window from 10:20 to the 14:10 rollback lasted three hours and fifty minutes. The release preceded the first known failure by fifteen minutes. Historical credit refunds remained outstanding at the end of the scenario.

The response restored service by reverting the frontend. The refund problem remained separate because restoring routing could not reverse deductions already made. Operations should assign separate owners for service restoration, the ledger correction, and customer communications so each can proceed independently.

## Timeline

All times are IST on the fictional incident day.

| Time | Observation |
| --- | --- |
| 10:05 | The new frontend was deployed manually. |
| 10:20 | Generation clicks began failing while sign-ups continued and credits were deducted. |
| 12:40 | The first customer complaint was received via WhatsApp. |
| 13:30 | A developer identified a production frontend request to `http://localhost:8000/api`. |
| 14:10 | The prior frontend was restored manually. The exercise records 312 failed generations and outstanding credit reconciliation. |

## Cause and detection gap

The direct cause was the deployed frontend configuration resolving generation requests against loopback. Production smoke checks did not exercise the built frontend's generation route from a customer-like vantage point. Sign-up success therefore offered a misleading signal about a separate workflow. Direct API checks alone would also miss requests that never reach the server. Manual deployment allowed the wrong setting to reach users and made rollback depend on time spent finding the previous release.

The billing path was a second contributing condition. The scenario reports deductions despite generation failure. It does not establish exactly which service or transaction made each deduction, so the reconciliation should verify the ledger instead of assuming a single code path. The replacement flow reserves funds at acceptance and settles only after a successful job result. A reconciler releases holds on terminal failures or abandoned jobs. Request IDs and job IDs provide a way to join operational events to ledger rows.

The earliest documented detection was a customer report two hours and twenty minutes after the first known failures. The new synthetic check reads the configuration served by the edge, verifies that the frontend API base is same-origin, and confirms the readiness and generation routes. With a 15-second scrape and evaluation interval and a one-minute hold, the configured target is under two minutes. In the local drill, an isolated frontend carrying the same loopback error caused the rule to fire in 79.7 seconds. A notification receiver and delivery test are required for a hosted environment.

## Credit reconciliation and customer response

Preserve deployment metadata, edge and API logs, generation events, and the ledger before correcting balances. Start with the 10:05–14:10 IST window and expand it if matching failures appear on either side. Normalize timestamps to UTC for joins and retain the incident timezone for reporting. Use request and job IDs to correlate events. Where legacy records lack identifiers, match on account, timestamp, and known cost, then route ambiguous rows to manual review.

In a read-only reconciliation report, classify each candidate as successfully delivered, failed with a deduction, failed without a deduction, reserved only, or ambiguous. Reconcile against successful jobs and previous refunds so repeated clicks do not produce duplicate adjustments. Validate amounts and the expected number of adjustments against ledger totals. The 312 reported failures are a check on the incident analysis, rather than authorization to issue 312 refunds automatically.

Use one reviewed compensating ledger entry for each verified erroneous charge. A deterministic incident identifier and original transaction identifier should form a unique refund key, allowing the repair to be safely resumed. Process bounded batches within transactions and capture the before balance, adjustment, and after balance in the incident audit. Release ordinary outstanding reservations using existing job recovery rules. Escalate partial or ambiguous records for manual decisions instead of guessing refund amounts.

Tell affected users the verified impact, whether a refund was posted or remains under review, and the time of the next update. Share account-specific details only in authenticated channels. Confirm credits and test a new successful generation before closing the incident.

## Corrective actions

| Priority | Action | Owner | Completion check |
| --- | --- | --- | --- |
| P0 | Restore same-origin generation routing and check the published frontend configuration after release | Frontend owner | Production-like browser and probe can reach generation |
| P0 | Identify impact, dry-run the refund ledger, and reconcile erroneous charges | Billing owner with independent reviewer | Refund totals reconcile and reruns produce zero duplicate entries |
| P0 | Introduce reservation, success-only charging, and expiry recovery | API and worker owners | Success, duplicate delivery, exhausted retries, and abandoned-job tests pass |
| P1 | Gate releases on deployed generation smoke checks and an alert delivery check | Release owner | A broken frontend base blocks promotion and alerts the on-call owner |
| P1 | Publish immutable release identifiers and rehearse rollback | Platform owner | Last good frontend and API versions can be restored from the runbook |
| P1 | Track request IDs and job IDs across the edge, API, worker, and ledger | Observability owner | A failed journey can be followed from submission to settlement |
| P2 | Set a customer-response cadence and document refund exceptions | Support owner | Incident update templates identify owners, status, and next update time |

Target follow-up is a successful staging rollout, an alert drill, and a rollback rehearsal before the next production promotion. The team should review the alert timing and credit reconciliation together so the workflow protects both service availability and customer balances.
