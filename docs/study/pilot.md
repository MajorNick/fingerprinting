# Pilot rehearsal

**27 December 2026.** The local app rehearses consent and review. The offline
example tests counting. Neither measures recognition accuracy. The separate
[hosted lab](device-lab.md) has [BrowserStack results](device-results.md).
Those observations do not fill any pilot position.

## Two local walkthroughs

Run `./start-study` on the prepared computer. Open **Operator** separately
from the disposable **Participant** test profile. The [roster](../research/pilot-roster.csv)
shows planned scenarios. Reusing this browser cannot establish a device count.

1. **Original and return.** On P01 select **Reveal code**. Open Participant in
   normal mode, choose whether to include canvas, then **I agree and continue**,
   enter the code and **Submit visit**. In Operator select **Sync visits**.
   Compare the full receipt and verify device, installation, profile and mode
   before **Save checklist**. Choose **Return 1**. Close all private contexts,
   open a new native private window on that browser and repeat consent with a
   new code 5–30 minutes after the original. Sync and review. An early return
   is a deviation. Even with a fresh marker, loopback cannot verify the address.
2. **First visit.** Select P09. Rehearse one fresh private visit with a new
   code, then sync. There is no enrollment or address comparison. Check
   newness only if absence from every pool is independently known. If reusing
   the first device, choose **Record an exception** and **Device already in a pool**.

Respect declines and record missing proof. To erase a slot, confirm
**Withdraw slot** and check **All counts**. **Ctrl+C** clears the temporary
stores. See [startup and recovery](local-rehearsal.md).

## Offline example

```sh
python3 -m study.cli rehearse --config configs/pilot.json
```

The synthetic JSON covers **60 slots, 40 anchors, 80 returns and 20 unseen
visits**, or 140 planned visits. Each browser group supplies four normal
anchors, four private anchors and four unseen units. Desktop Firefox is
planned half Windows, half macOS, odd extra on Windows. Frozen labels lack
that OS breakdown.

Read `cases` for attempts and exceptions. N/P is the normal/private original,
S/C the scheduled same/changed public address and U a never-enrolled visit.
Under `exact`, compare both canvas settings. Two ambiguous artificial anchors
produce four tied decisions. Unavailable groups can outnumber visits. The
separate weighted tie uses artificial twins and hand-written weights.
Nothing is trained on the pilot. The larger study grid remains unmeasured.

Even a hypothetical 20/20 correct in a cell has a one-sided lower bound of
`0.01^(1/20)` ≈ 79.43% when five checks share 5% equally. For 0/20 false links
on U the upper bound is `1 − 0.01^(1/20)` ≈ 20.57%. These illustrative limits
cannot establish the >90% and <0.1% targets.

## Before any field visit

Require authorization and consent per visit. Follow the [field protocol](../research/field-protocol.md)
and [private wave guide](labels.md). Finish **all enrollments before any
scored query**, including U. Plan enough parallel operators for both returns
within 5–30 minutes of each original or leave that pool and time unmeasured.
Give deliberately selected lookalikes a separate pool.

The initial read-only check confirmed a BrowserStack Live subscription.
The [device log](device-results.md) covers subsequent sessions. Verify
entitlements, recording, deletion and private UI on each new allocation.
Stay present. By default, [Live prompts after five idle minutes](https://www.browserstack.com/support/faq/live/test-session/what-if-i-leave-the-browserstack-live-testing-session-idle)
and may end one minute later without a response. A restarted booking cannot
establish physical continuity. Trial outputs cannot supply labels.

## Intake capacity

Local Miniflare reported **13 writes per complete visit** for the current
schema. Issuance used 2, acceptance 6 and purge 5. This supersedes the
[illustrative eight](../research/2026-12-27-evidence.md#cloudflare-free).
Budget about 1,820 writes for 140 visits and 98,865 for 7,605 over their
lifecycles. At [D1 Free pricing](https://developers.cloudflare.com/d1/platform/pricing/)
with 20% headroom and no other usage, 80,000 ÷ 13 allows at most 6,153 visits
if every operation lands on one day.

The initial Workers and D1 quota panels suggested room for the small pilot at
that estimated rate. The hosted lab also performs a read-only ticket check.
Verify deployed writes, CPU, quotas and edge behavior before any field pilot.
Capacity for a larger wave remains unverified.
