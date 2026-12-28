# Run a supervised device check

[Open Fieldbook](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [V3 Safari results](v3-safari/results.md) · [V2 mobile results](v2-mobile/results.md) · [60-slot pilot findings](cloud-pilot/results.md) · [Earlier device log](device-results.md) · [Field protocol](../research/field-protocol.md)

Use controlled test devices only. Keep the operator on a separate trusted computer. The lab compares two specific authorized submissions. It has no enrollment search, user accounts or automated fraud decision. Fieldbook's local rehearsal and the hosted lab have separate data and keys.

## Choose the right code

For [V4 Safari visits](https://fieldbook-q7.nika-tchighladze.workers.dev/v4), use the [single-visit operator page](../../ops/lab-codes/index.html) and the 32-character procedure below. Open `/v4` on the test phone. There are no drawing or display options on this page. Expand **Show visit receipt** only if needed for withdrawal. See the [V4 release checks](v4-safari/results.md) and the separate [supervised challenge](v4.md).

Use the [V3 three-visit procedure](v3-safari/protocol.md) for the hosted display comparison. Open [the V3 operator file](../../ops/lab-codes/v3.html) from disk. Choose **Compare display parts** and use the corresponding 64-character one-use code. Only the three visits in that booking share the display comparison key. Keep the operator tab open until cleanup.

The single-visit procedure below uses a 32-character code. Leave **Compare display parts** unchecked for this path. The drawing is a separate choice in both paths. Codes from the local two-visit tool work only with its own listener.

## Run one visit

1. Open [the operator page](../../ops/lab-codes/index.html) from disk in a trusted browser using `file://`. In a second tab, use Cloudflare's D1 **Console** for **fieldbook-q7-intake**. Do not paste account details into Fieldbook. Disable clipboard sharing and history for this test.
2. Select **New code**. The code lasts 15 minutes from generation, so generate one when the device is ready. Check the operator's clock. Leave this tab open until removal. Use **Copy issue SQL** or **View SQL**. Run the insert once in D1. **Copy check SQL** should show one ticket and nine zeros.
3. On the test phone or desktop, open the exact HTTPS link for the chosen version. Keep recording, cookie persistence and cross-device sharing off. Do not log into any personal services. Confirm native browser and mode on screen. Check the notice. A decline or cancellation before submission ends the attempt without measurements. On versions offering a drawing, choose it separately for each visit.
4. Choose **I agree and continue**. Privately reveal the one-use code on the operator computer and enter it on the test device. Keep codes out of chat, URLs, screenshots and SQL. Verify the selected page first. A remote keyboard can drop characters. If the form rejects the format, correct it before submitting.
5. Submit once. A receipt means delivery. Run **Copy check SQL** in D1 again. The first five columns should each equal one. The last five are availability flags. If the result is uncertain, check D1 before retrying. A completed check alone does not redeem a code. A network error after a check may leave a marker even when the visit failed.
6. If any group is missing, expand **Group statuses (optional)** and run **Copy status SQL**. It reports only the status for each group. A drawing can be skipped by choice. A timeout can affect every group even when the receipt arrived. Keep the first result, count failed collection separately and treat any further attempt as a diagnostic control.
7. Keep one local operator tab and its D1 ticket per visit until every planned comparison involving that visit is recorded. Remove the ticket as soon as those comparisons are complete. Remove unused tickets too. Cancellation takes priority over all comparisons.

**If someone cancels during submission**, assume the visit could have arrived, even without a receipt. Do not use the visit. Immediately revoke the ticket using its removal SQL and verify all ten counts are zero. If a new visit is requested, obtain fresh consent and a new code. An earlier marker might remain on the browser. Check session separation again before testing a fresh return.

## Compare two visits on this allocation

Use the same uninterrupted allocation. Keep the first operator tab. Use a **second** local operator tab for the next code. Reconfirm consent. Use the same drawing choice for a comparison of all groups. The original code only needs to be valid at its own submission.

Before the test, specify which private returns will be timed. Measure 300–1,800 seconds from the first accepted visit in the starting mode. A repeat in the same tab never resets this clock. Check both the transition and the elapsed time. For example, a 748-second normal repeat remains a control. Record an off-schedule attempt separately, even when a later attempt succeeds.

- For a repeat control, use **Start another visit** in the same tab. Expect the marker to be present.
- For a fresh private return close all private tabs and windows, verify the empty state, then open a new native private context. A reload or a hidden window is insufficient. Keep the original normal session separate. Expect a fresh marker.
- For a private-first test, make the first accepted visit in a private context. Never count several contexts or bookings as independent people or verified physical units.

Copy [pair.sql](../../ops/lab-codes/pair.sql) into a private temporary editor. Replace `FIRST_DIGEST` and `SECOND_DIGEST` with the respective **64-character digests** from the two issue statements. Keep the single quotes. Only use two known test tickets from this run. Execute the read-only statement in the same D1 Console. Save only the result and your non-identifying observations. The SQL returns no rows for a missing submission, a twice-selected visit, reversed timestamps or missing consent.

| Output | Interpretation |
| --- | --- |
| elapsed_s | Seconds between accepted visits at the Worker |
| marker | Present means the second visit could see the marker. Fresh means the marker was absent and a new value could be written and read. Unverified means the cookie check was inconclusive. None of these can establish a first attempt, teardown or device identity. |
| edge, net | Comparison of keyed address and operator tags. Unverified means evidence is missing. An equal operator does not imply an equal address. |
| environment, display, hardware, region, drawing | Same, different or unpaired. Unavailable readings and optional drawings without two opt-ins never count as a match. |

The pair query reports only the later visit's marker. Log native closure separately. A marker is checked after collection, so a timed-out visit or an attempt with uncertain delivery can still leave one. Record an unexpected marker as a deviation. When the marker is unverified, record the missing evidence. Never infer the earlier visit's marker or report verified separation from these columns alone.

To fill the [comparison log](device-checks.csv), use `edge` for address, `net` for operator and `canvas` for drawing. The pair query labels any missing comparison `unpaired`. Use the later ticket's status SQL to record a specific cause such as `timeout` or `skipped` only when confirmed. If the later value was available and the earlier value was missing, keep `unpaired`. A failed read remains in the total, even if a later control succeeds.

No status proves the device label. A pair can agree even when many unrelated phones share its values. Never use an IP address, the cookie marker, a receipt or a ticket as a prediction input. Follow the [independent label process](labels.md) for any future field study.

## Check similar phones separately

For a small lookalike check, select two different catalog models in one family with the same listed OS and browser. Record the selected models before opening any results. Use an allocation per model. In each, submit one normal visit and one standalone private visit with separate consent and the same drawing choice. End the session before moving to the next phone. Do not infer the physical unit from an allocation.

Keep the first phone's two operator tabs and D1 tickets when you end its BrowserStack session. Use two more local operator tabs for the second phone. Use the pair query to compare the first model's normal visit with the second model's normal and private visits. Also compare the two private visits. Retain differences, missing readings and agreement. A tie across models shows that the tested evidence cannot always distinguish catalog labels. A difference on one pair cannot establish uniqueness. Keep these comparisons outside the timed returns and any estimate of errors on new browsers. Record unavailable combinations without substituting another OS after seeing the results. Remove all four tickets once the checks are recorded.

If remote typing changes punctuation in the URL, enter only the hostname, then open the address field again and verify the complete HTTPS origin before continuing. If a browser offers an insecure connection, go back and enter the full HTTPS address slowly. Verify the connection in the browser's site information panel. Stop if the warning persists. Never type a ticket into an address field.

## Remove every ticket

In **each** operator tab, run **Copy removal SQL**, then **Copy check SQL**. Require ten zeros. The digest-specific delete cascades to the submission, evidence, quality and consent. After verification choose **Clear local ticket** and clear copied data. Close private contexts, end the BrowserStack session and dispose of the temporary editor content.

Removal is manual. Do it immediately after testing and within 48 hours. Code expiration only prevents new submissions. If a local tab is lost, use the corresponding digest from your own issue statement in the console history. For a receipt-only request, confirm it belongs to this lab and use the private D1 console. Replace the placeholder with the exact 32 lowercase hex characters of the receipt. Check that it resolves to exactly one row before running the second statement. Repeat the first to confirm zero. Never delete by a prefix, model, network or guessed time.

```sql
SELECT COUNT(*) AS found FROM redemptions WHERE receipt = 'FULL_RECEIPT';
DELETE FROM tickets WHERE digest IN (
  SELECT digest FROM redemptions WHERE receipt = 'FULL_RECEIPT'
);
```

Every query in the dashboard may remain in console history. Keep it private. D1 Free can retain [recovery history for seven days](https://developers.cloudflare.com/d1/platform/limits/). A restored database must remain offline until old deletions have been reconciled. Stop issuing codes if cleanup fails.

## What runs where

Cloudflare receives normal requests including the address and browser headers, even if a visitor declines. The public landing page loads same-origin assets. The standard client checks the ticket before importing measurement code or attempting a session marker. The visit body contains comparison tokens and availability, the ticket, choices and marker status. The Worker rekeys available groups and writes keyed address and operator tags when available. A ticket check does not prove a human saw a screen. The lab assumes supervised visits.

The operator page works from a local file only. It generates SQL and never contacts D1. The hosted module serves the lab page and its assets, a read-only ticket check and an atomic receipt endpoint. Its runtime bindings are the dedicated D1 database `DB` and an encrypted 32-byte secret encoded as 64 lowercase hexadecimal characters under `STUDY_KEY`. Keep the key stable during a comparison, out of source and separate from any field wave. The public endpoint does not serve operator pages.

### Rebuild locally

Use the project's locked Node 24 dependencies. These commands generate local artifacts only.

```sh
node ops/build-lab.mjs
node ops/bundle-lab.mjs fieldbook-q7.nika-tchighladze.workers.dev > dist-lab/worker.mjs
node_modules/.bin/tsc --noEmit
node_modules/.bin/vitest run test/lab-client.test.ts test/lab-worker.test.ts test/lab-codes.test.ts
```

For a separate new deployment, build for that exact host, initialize an empty dedicated D1 database using [0001.sql](../../worker/migrations/0001.sql) once, and set the two runtime bindings on a new Worker. Recheck the local helper's database label. Disable Worker logging and previews before issuing any codes. Use the single bundled module, never the local rehearsal configuration. Test the canonical HTTPS address, decline, expiration, replay, receipt and removal first. Leave the public page without valid tickets between sessions.
