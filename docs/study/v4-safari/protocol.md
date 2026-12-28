# Safari checks for the V4 release

28 December 2026 · [Participant page](https://fieldbook-q7.nika-tchighladze.workers.dev/v4) · [Device procedure](../device-lab.md) · [Full V4 study](../v4.md)

## Scope

Use BrowserStack Live in Orca on dedicated test bookings. Confirm that native Safari can complete the V4 visit, that the optional measurements stay off and that a new private context can send a second submission. Check whether each of the four standard groups agrees with its own start. Only compare visits inside one uninterrupted booking. Do not infer physical identity between bookings.

This release exercise is separate from the 12-phone challenge. It has no frozen pool, independently verified trios, confirmed cellular changes or held-out phones. Keep the challenge unstarted and the matcher offline. Do not import these bookings into its panel.

## Plan before the first submission

| Booking | Target iPhone | Target iOS | Start | Planned returns |
| --- | --- | --- | --- | --- |
| A | 16 | 18 | Normal | Two fresh private |
| B | 16 | 18 | Private | Two fresh private |
| C | 17 | 26 | Normal | Two fresh private |
| D | 17 Pro | 26 | Private | Two fresh private |

For C and D, check private availability first given the [previous management restriction](../v3-safari/protocol.md). If unavailable, keep the blocked booking with zero submissions and test the V4 decline path in normal mode. Do not change policy. If either is blocked, add a separate exploratory pair of bookings on iPhone 16 Pro with iOS 18, E starting normal and F starting private. Keep missing planned visits visible. Do not replace an unfavorable result.

1. Check the model, OS, browser and mode on the device. Keep recording, cookie persistence and sharing off. Keep the connection and privacy settings unchanged.
2. Before every private visit, close all private tabs, inspect the empty group and open a new private tab. Keep the normal group separate. Use the exact HTTPS page above. Use the single-visit operator procedure with a separate consent and 32-character code for each submission. Never include a code in a URL.
3. Verify delivery and consent at intake. Check availability, drawing skipped, display split absent and the marker on each visit. Wait for 300–1,800 seconds from the accepted start for **each** private return. Require strictly increasing server times. Keep missing, off-window, unavailable and failed results.
4. Use [pair.sql](../../../ops/lab-codes/pair.sql) to compare each return with the start. Retain only the time gap and categorical results. The address and network operator are quality checks. A change alone cannot prove a cellular handoff. An unobserved condition remains unmeasured.
5. Close private tabs, end the booking and revoke only its tickets, including any unused ones. Confirm zero active rows for them and clear their local operator pages before the next booking. Do not retain receipts, tickets, raw readings, addresses, keyed tags or session identifiers in the results.

## Check the release flags

After verifying the receipt count with the local operator tool, use the following read-only query in the private D1 console. Replace the placeholder with the **digest** in that visit's issue statement. Never paste the one-use code or a receipt. Check that the standard consent and absent display split each report 1 and that drawing reports `skipped`. Use age only for scheduling. Record the final gap from the pair query.

```sql
SELECT unixepoch() - q.received_at AS age_s, q.freshness AS marker,
       q.address_tag IS NOT NULL AS address_ok,
       q.operator_tag IS NOT NULL AS net_ok,
       (c.revision = 'study-v1' AND c.canvas = 0) AS standard_only,
       json_type(e.observation, '$.displayParts') IS NULL AS no_split,
       json_extract(e.observation, '$.groups[4].status') AS drawing
FROM redemptions r JOIN quality q USING (receipt)
JOIN evidence e USING (receipt) JOIN consents c USING (receipt)
WHERE r.digest = 'VISIT_DIGEST';
```
