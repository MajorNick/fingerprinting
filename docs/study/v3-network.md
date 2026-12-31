# Safari agreement and supervised network checks

These two offline commands answer different questions. The historical report
measures how often readings agreed within one booking. The supervised review
checks whether the operator has evidence for the scheduled network conditions.
Neither command recognizes a browser, estimates false links or changes a policy.
Recognition stays off.

## Hosted V3 follow-up

[Offline run sheet](../../output/safari-ip-check.html) · [Printable PDF](../../output/pdf/safari-ip-check.pdf) · [V3 operator](../../ops/lab-codes/v3.html) · [V3 results](v3-safari/results.md)

This is a new proposed experiment. All eight original and four exploratory
V3 returns had the same public IP as their respective starts. No controlled
change was observed. The interactive examples use hypothetical flags.

Use an uninterrupted, supervised iPhone with Wi-Fi and cellular service.
Leave Safari protections and Private Relay unchanged. The study measures
the address visible at Cloudflare. [Apple explains how Private Relay can
share an outward address](https://developer.apple.com/icloud/prepare-your-network-for-icloud-private-relay/).
On BrowserStack Live, [IP Location requires a qualifying multi-user plan
and restarts the device](https://www.browserstack.com/docs/live/device-settings/change-location).
[SIM devices lack mobile data](https://www.browserstack.com/docs/live/device-settings/sim).

Follow the [hosted V3 procedure](v3-safari/protocol.md) for consent, issuance,
fresh tabs and deletion. For this separate experiment, change connections
according to the run sheet. Use the **three-ticket V3 comparison query**
from the operator tab. Aim for 360 and 600 seconds from the accepted start.
The generic check below accepts intervals up to 1,800 seconds. The hosted
codes expire together 900 seconds after insertion, including setup time.
Check acceptance, timing and order in D1 before reviewing the flags offline.

### Read the paired results

1. Record both assignments before each booking. An observed switch to cellular
   with `edge=diff` qualifies even with `net=same`. A return to the original
   Wi-Fi with `edge=diff` is a deviation in the control condition. Keep its
   assigned slot. Missing proof stays unverified. A failed visit stays failed.
2. Count scheduled, verified, unverified, deviating and failed attempts by
   starting mode and assigned condition. The four-phone rehearsal schedules
   two attempts per condition. Each phone supplies one paired comparison.
3. For each reading with both returns verified and available, count phones
   agreeing with the start on both connections, only Wi-Fi, only cellular
   or neither. Report missing comparisons separately. Split by starting mode
   and show the order. If differences recur on cellular, repeat with cellular
   as the starting network in a separate, preassigned wave to distinguish
   the network type from the act of switching.
4. These flags measure stability. To evaluate identification, use the
   [independently labelled field pilot](../research/field-protocol.md).
   Include similar, physically distinct iPhones and never-enrolled phones.
   Keep network evidence outside the score. A hosted booking cannot be
   reconstructed into a pool of competing enrollments from the saved flags.

## Reproduce the lab results

Run `python3 -m ops.safari` from the project root. The command validates the
[earlier logs](cloud-pilot/data.md) and [V2 phone logs](v2-mobile/results.md),
then selects Safari using the recorded operating system and browser.
`ops.safari.report()["rows"]` returns the same aggregates.

- Select `step="r1"` and `fresh_only=false` for the six rows in the
  [Safari analysis](../research/2026-12-28-safari-network-check.md).
  `r2` compares the second return with the same original start. Keep it separate.
- `fresh_only=true` limits both steps to bookings with a fresh starting marker.
  It removes one earlier iOS normal start and one V2 iOS normal start. Across
  both V2 starting modes this leaves 1/3, 2/3 and 3/3 first returns agreeing.
  The two filters overlap. Never add their denominators.
- `n` counts every return in the cell. `five` requires all five comparisons to
  be `same`, `four` omits drawing and `three` requires environment, hardware and
  region. `incomplete` counts returns with any unpaired group. They stay in
  `n`. Only observed differences count toward `display_diff` or `drawing_diff`.
- `address` repeats those counts for the observed `same`, `diff` and
  `unverified` relations to the start. An empty cell (`n=0`) is unmeasured.
  All 16 earlier and 4 V2 Safari first returns had the same edge address.
  The repeat checks showed the same pattern. No controlled switch was tested.

## Review a future supervised sequence

Use the [field protocol](../research/field-protocol.md) with consenting
participants on the same study origin reachable from both connections.
The [local display check](v3-display.md) has no edge comparison. Keep that
listener private. Obtain consent for every study visit. Verify the
same physical unit, browser installation and profile independently. Start on
connection A. Assign both return conditions and their order in advance,
reversing the order for half of each start group. Keep browser protections
enabled. Close **all** private contexts and confirm the empty state before
each new private visit.

For an authorized supervised check, compare each return with its own original
start using the [pair comparison](../../ops/lab-codes/pair.sql). Keep only
the comparison flags below. No addresses, settings, credentials, receipts,
device labels or notes belong in this input. Keep controlled study records
outside the project and follow the protocol's deletion and withdrawal rules.

Run this fabricated example from the project root. It uses the alternate
connection first. The edge address changes even though the operator stays the
same. Both scheduled attempts should count as verified.

```sh
python3 -m ops.safari --adjudicate <<'JSON'
{
  "anchors": [{
    "anchor": 1, "platform": "iOS", "start": "private", "order": "changed-first",
    "native": "yes", "prior_closed": "yes", "marker": "fresh",
    "attempts": [
      {
        "step": "r1", "status": "completed", "elapsed_s": 360,
        "native": "yes", "prior_closed": "yes", "marker": "fresh",
        "restart": false, "continuity": "verified", "intervention": "switched",
        "edge": "diff", "net": "same"
      },
      {
        "step": "r2", "status": "completed", "elapsed_s": 720,
        "native": "yes", "prior_closed": "yes", "marker": "fresh",
        "restart": false, "continuity": "verified", "intervention": "original",
        "edge": "same", "net": "same"
      }
    ]
  }]
}
JSON
```

For a complete batch, pipe one JSON object into `python3 -m ops.safari --adjudicate`
or call `ops.safari.adjudicate(data)`. Every field shown is required. The command
rejects extra or duplicate fields, wrong types, duplicate anchors and missing,
repeated or reordered steps. It exits with status 2 and emits no report on invalid input.

| Field | Evidence required |
| --- | --- |
| `anchors`, `anchor` | A nonempty array. Give each original start a unique positive integer local to the batch. Use one entry per start and never renumber a retry. |
| `platform`, `start`, `order` | `iOS` or `macOS`, `normal` or `private`, and `same-first` (A then B) or `changed-first` (B then A). |
| `native`, `prior_closed` | `yes`, `no` or `unverified` for the native mode and prior private teardown. Only a normal start takes `prior_closed="na"`. Every return requires a new native private context. |
| `marker` | `fresh` for a verified absent prior marker and working check, `present` for a stale marker, otherwise `unverified`. |
| `attempts`, `step`, `status` | Exactly two entries in order, `r1` then `r2`. Use `completed` or `failed`. Preserve a failed switch in its assigned position. Record missing evidence explicitly and never substitute a retry. |
| `elapsed_s` | Nonnegative whole seconds since the **original** start or `null` when unknown. Known times must increase. The window includes 300 and 1,800 seconds. |
| `restart`, `continuity` | Boolean `true` or `false` for a restart since the previous visit. Use `verified` only with independent physical and profile continuity from the original start. If uncertain, stop and use `unverified`. |
| `intervention` | `original` for observed use of A, including a supervised return to A. Use `switched` for a confirmed controlled switch to independent B, such as cellular or another hotspot. A button, booking or spontaneous edge change alone gives `unverified`. |
| `edge`, `net` | Observed public address and network operator relations to the original start. Each is `same`, `diff` or `unverified`. Use `unverified` for missing evidence. The optional operator comparison never establishes an address change. |

## Check scheduled coverage

Pipe the same JSON batch into `python3 -m ops.safari --adjudicate --summary`.
To try the example above, add `--summary` just before `<<'JSON'`.
The table combines first and second positions by assigned condition. Each
anchor contributes one scheduled attempt on A and one on B. **N** and **P**
indicate normal and private starts. **S** and **C** indicate planned same and
changed addresses. The fabricated example gives these counts.

```text
Platform Case Verified/scheduled Unverified Deviations Failed Observed changes
iOS      N-S          unmeasured          -          -      -                -
iOS      N-C          unmeasured          -          -      -                -
iOS      P-S                 1/1          0          0      0                0
iOS      P-C                 1/1          0          0      0                1
macOS    N-S          unmeasured          -          -      -                -
macOS    N-C          unmeasured          -          -      -                -
macOS    P-S          unmeasured          -          -      -                -
macOS    P-C          unmeasured          -          -      -                -
```

`unmeasured` means no attempt was scheduled for that cell. If continuity at
the first return were uncertain, both iOS private rows would show `0/1` and
one unverified attempt. The P-C row would still show one observed change.
This table measures protocol coverage only. Recognition accuracy remains unknown.

## Read the JSON review

Omit `--summary` to keep the original JSON output. Each row groups a platform,
start, step and **planned** edge relation.
`address.diff` counts observed changes across all attempts, including
deviations and attempts with uncertain continuity. For **verified changed-address
coverage**, sum `verified` only in rows where `planned` is `diff`. Sum `n` in
those same rows for the scheduled denominator.

`restarts` counts reported restarts. Four exclusive outcomes sum to `n`.

1. `failed` preserves a failed scheduled check, including one stopped before the comparison could complete.
2. `unverified` applies when continuity is uncertain. Once lost, it stays uncertain for later returns in that sequence.
3. `deviation` records a known protocol error such as a present marker, wrong mode, incomplete closure, wrong time, wrong controlled connection or wrong observed address.
4. Any remaining missing proof gives `unverified`. Only complete, consistent evidence gives `verified`.

Under the [field protocol](../research/field-protocol.md#3-reconcile-every-attempt-before-opening-predictions),
a collection failure on an independently verified valid return stays in the
field scoring denominator and counts as unknown.

The program checks the supplied flags. It cannot authenticate an operator's
observations, detect a relabeled retry or establish physical independence.
