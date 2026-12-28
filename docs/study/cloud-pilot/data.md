# How to read the BrowserStack pilot files

[Read the findings](results.md) · [Open the two-page brief](../../../output/pdf/cloud-pilot-decision.pdf) · [Review all 60 bookings](../../../output/fieldbook/lab/cloud-pilot.html)

The completed run covers 60 closed slots and 140 visits. The report and screenshots in the source archive work offline. From a Git checkout, regenerate the report using the commands below. The two iOS 16 captures named `B07-notice3.png` and `B07-notice4.png` show the post-pilot correction in normal and private mode. The visual check added no visit rows.

The [schedule](schedule.csv) was fixed before the new lab sessions. It mirrors the [original roster](../../research/pilot-roster.csv), with the prefix B and the role `standalone` for the 20 private-only workflow checks. Never import these observations as verified field labels.

## One row per accepted visit

[visits.csv](visits.csv) is in collection order. A case has one start and up to two returns named `r1` and `r2`. A standalone visit uses `start`. The unmeasured normal landing page at session launch is outside the counts when the initial submission is private.

| Column | Recorded meaning |
| --- | --- |
| case | Local schedule position. It confers no device or user identity. |
| mode, native | Normal or private and whether the operator saw the native browser UI for that mode. |
| prior_closed | For a return, whether the operator observed the previous private windows or tabs closed or an empty private state before opening a new one. An original normal window can stay open. |
| elapsed_s | Worker seconds from **start** to this return, blank for the start. The timing rule is 300 to 1,800 seconds inclusive. |
| marker | The status on this visit. Fresh means the fixed cookie was absent and could be written and read. Present is unexpected. Unverified is inconclusive. This cannot prove the window closed or the unit was new. |
| address, operator | Observed relation to **start** at the Cloudflare edge. Same, diff or unverified. Blank for the start. No actual network switch was requested. |
| environment through drawing | The five status fields for this visit, including any timeouts or unavailable values. |
| fields ending in _pair | Each of the five groups compared with **start**. Same or diff requires both values. Unpaired means one or both were unavailable. Blank for the start. |

## Setup attempts outside the visit count

[setups.csv](setups.csv) lists configurations abandoned before measurement. Each row identifies the planned slot and the order of its setup attempts. A switch through the Live toolbar does not establish a separate hardware allocation. An ended launch with no accepted visit contributes no comparison. The issued and removed columns count single-use tickets. A zero means no ticket was needed. An ordinary landing page, a corrected address or a rejected keystroke on an otherwise successful launch does not create another row.

If the catalog target changes, [schedule.csv](schedule.csv) retains the original plan and [sessions.csv](sessions.csv) identifies the measured configuration and reason. The planned configuration remains unmeasured. Never count a substitute as a success for a blocked OS release. Review the setup file separately when describing availability. A completed slot can have several unsuccessful setup attempts.

## One row per ended case

[sessions.csv](sessions.csv) records the observed catalog configuration after ending the session and checking cleanup. Desktop is a remote session. Browser names without a version indicate the catalog browser supplied with the phone. A missing session row means the case has no recorded closeout yet. A closeout can include a partial case, with the reason in its note. An accepted visit does not imply a complete reading.

The operator checked consent and group statuses for the specific disposable tickets and used the [comparison query](../../../ops/lab-codes/pair.sql) for each accepted return, always from the original start. The initial marker was read directly with the initial visit's statuses. A scoped ticket removal was checked against ten counts per ticket. Active-table removal and the provider's recovery history are distinct. See [operation and retention](../device-lab.md#remove-every-ticket).

## Counting rules

Count a single visit with five missing groups as one incomplete visit. If the start is incomplete, both return comparisons can be incomplete. A missing visit is absent from the measurements and visible against the schedule. Keep timing, marker, browser, submission and network exceptions visible independently. Use completed sessions as the denominator for operational completion only when explicitly stated. Use all scheduled cases to show coverage.

Agreement on all four basic groups requires four `same` values. Agreement on all five also requires an equal drawing. Missing readings never earn agreement. Count each accepted return once within its original role and order. The first and second returns share an allocation and a reference. They are correlated. An agreement count measures repeatability only. It does not measure discrimination among enrolled browsers or the error on browsers outside the pool.

## Reproduce the offline report

From the repository root, use Python 3.12 or newer. Check the original assignments first, including when using a source archive without Git history. Swapping two return orders can preserve the overall totals. These tests verify the original schedule digest with normalized line endings and check each assignment against its corresponding field slot.

```sh
python3 -m unittest tests.test_cloud_schedule
```

Once those checks pass, validate the logs, print counts and rebuild the [offline report](../../../output/fieldbook/lab/cloud-pilot.html). No live session or credentials are required.

```sh
python3 -m ops.cloud_review --complete && python3 -m ops.cloud_report
```

For machine-readable counts add `--json` to the reviewer. With `--complete` it exits 1 if any scheduled session lacks an end and cleanup record. Invalid input exits 2. A recorded interruption with an explanation still counts as an ended session. Check both the fully logged cases and missing visits before interpreting the results. A review of the saved rows cannot independently confirm hardware identity or database deletion.

To exercise the checks on synthetic logs, run the following from the same folder.

```sh
python3 -m unittest tests.test_cloud_review tests.test_cloud_report tests.test_lab_pairs
```
