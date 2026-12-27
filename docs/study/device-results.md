# BrowserStack device log

**27 December 2026 · Supervised compatibility checks** · [Offline report](../../output/fieldbook/lab/device-report.html) · [Hosted lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Procedure](device-lab.md) · [Comparison rows](device-checks.csv)

The HTML report and screenshots are included in the local workspace and the extracted `fieldbook-lab-source.zip` bundle. A plain Git checkout contains the written log, [comparison counts](device-conditions.csv), source and instructions.

One browser can return identical measurements while another browser shares those very same values. These checks measure whether individual groups stayed equal. They cannot estimate how often a search among many enrolled browsers would choose the right one. Neither the >90% correct-return target nor the <0.1% unseen false-link target has been evaluated.

In the tables, `same` and `diff` compare two available values. A `timeout` or `skipped` describes the later visit. An `unpaired` group has no usable comparison. The three cases with missing data never count as agreement.

## Timed observations

The main checks produced **32 accepted visits** across six completed allocations and one interrupted allocation. Two real phones accounted for ten visits. Desktop sessions supplied 22, including the two normal visits from the interrupted Firefox run. The durations below come from the Worker. The separate phone-model checks are excluded.

Each completed allocation supplied two timed comparisons, with the starting mode varied across allocations. The eleven same-tab or later normal controls all saw the prior marker. All twelve timed returns had fresh markers and followed an observed native private-window or tab transition. One Windows Chrome return had no usable measurements. These counts give each completed allocation two rows and give Firefox two operating systems. They do not represent the planned 20% population mix.

| Return | Observed address | Pairs | Four basic groups equal | All five equal | Incomplete basic data |
| --- | --- | ---: | ---: | ---: | ---: |
| Normal → private | Same | 5 | 2 | 2 | 0 |
| Normal → private | Changed | 1 | 1 | 1 | 0 |
| Private → fresh private | Same | 5 | 5 | 3 | 0 |
| Private → fresh private | Changed | 1 | 0 | 0 | 1 |
| **All timed returns** | Both | 12 | 8 | 6 | 1 |

The first timed comparison on each completed allocation gave 4/6 agreements on the four basic groups and 4/6 with drawing. The additional comparisons gave 4/6 and 2/6, respectively. Both sets reuse the same allocations. The [condition file](device-conditions.csv) includes the unobserved address categories. The [recalculation](#reproduce-the-counts) checks the table against the de-identified pair log.

## Real phones

One uninterrupted BrowserStack Live allocation per sequence, accessed through Orca's local browser. All visits ran on a dedicated Cloudflare Worker. Both test phones came from the real-device catalog without SIM cards. Every accepted test visit used a distinct code. No personal login was entered. Session recording and cookie persistence were left off.

| Phone | Normal → private | Private → fresh private |
| --- | --- | --- |
| iPhone 16, iOS 18 Safari | 306 s. Display and drawing changed. The other three groups matched. | 405 s. All four basic groups matched. Drawing changed. |
| Galaxy S25, Android 15 Chrome | 364 s. All five groups matched. | 345 s. All five groups matched. |

- **iPhone.** A decline produced no submission. A normal repeat 49 s after the first submission saw the marker, matched the four basic groups and skipped the drawing as requested. A same-tab private repeat after 86 s saw the marker and all five groups matched. Closing the only private tab brought Safari back to its empty private group. The next visit showed a fresh marker.
- **Galaxy.** The first accepted visit was private. A same-tab control after 68 s saw the marker and all five groups matched. Closing the only Incognito tab returned Chrome to the normal tab list. The fresh private return was followed by a separate normal visit and another Incognito visit. One remote keyboard entry left the form empty. Browser validation prevented submission and D1 confirmed no additional record before the code was entered again.
- **Order matters.** Only the iPhone ran normal-first. Only the Galaxy ran private-first. The other comparison on the same allocation is diagnostic. Repeats share a physical test context and cannot be treated as independent samples. The first Galaxy landing page opened in normal mode without measurement.

[Safari normal](../../output/fieldbook/lab/safari-normal.png) · [Empty private group](../../output/fieldbook/lab/safari-empty-private.png) · [Private window](../../output/fieldbook/lab/safari-private.png) · [After close](../../output/fieldbook/lab/safari-private-closed.png)
[Chrome normal](../../output/fieldbook/lab/android-normal.png) · [Native Incognito](../../output/fieldbook/lab/android-incognito.png) · [Private window](../../output/fieldbook/lab/android-private.png) · [After close](../../output/fieldbook/lab/android-closed.png)

## Desktop browser allocations

The desktop entries use BrowserStack's catalog names. They are remote browser sessions without independently verified physical hardware. The Orca viewport was held at 1440 × 971 throughout each measured desktop sequence.

### Windows 11 · Chrome 159

Six accepted visits. The normal repeat after 39 s and the return to the original normal tab after 748 s had the previous marker, the original address and operator, and all five groups equal.

| From → to | Time | Address | Observation |
| --- | --- | --- | --- |
| Normal → Incognito | 302 s | Changed | Fresh marker. All five groups agreed. Both initial normal visits used the same address, different from this visit. |
| Incognito → newly opened Incognito | 337 s | Changed back | Fresh marker. **All five groups timed out.** Delivery succeeded. The timed return remains unavailable. |
| Same second Incognito tab → repeat | 38 s | Unchanged | Previous marker. All five groups were available again. The preceding visit had no usable comparison. |

The first Incognito visit was the only one of six with a different address. The network operator stayed equal. No deliberate switch was made. The cause of the address change is unknown. The second private window's repeat agreed with the first Incognito visit on all five groups. It is a separate control, never a replacement for the timed-out attempt. The [direct reference checks](device-reference-checks.csv) compare these six submissions in other combinations, including the original normal visit against the second Incognito visit. They add no new visits to the totals.

The three-second collection budget covers fetching the deferred module and reading the groups. A delayed browser or network could exhaust that budget. The intake does not separate those causes. A receipt confirms delivery even if every group is unavailable. In an isolated Chromium regression, delaying the script until after the receipt produced one report with five timeout statuses. Releasing the script did not trigger a late platform read. This reproduces a possible mechanism only. The operator's optional status query was checked against both live records.

[Normal window](../../output/fieldbook/lab/windows-chrome-normal.png) · [Incognito window](../../output/fieldbook/lab/windows-chrome-private.png)

### Windows 11 · Firefox 162

An interrupted allocation supplied two normal visits 28 s apart. The repeat saw the prior marker and matched all five groups. No private visit was submitted on that allocation. The private landing screen shows only that a private window could open.

A new allocation supplied four visits. The normal repeat after 32 s saw the prior marker. The first private visit followed the initial normal visit by 304 s. After closing that private window and verifying the normal toolbar, we opened another private window. The second private visit followed the first by 305 s. Both private visits had fresh markers. All five groups, address and operator stayed equal across the four visits. No comparison spans the two allocations.

[Initial normal window](../../output/fieldbook/lab/windows-firefox-normal.png) · [Interrupted private landing](../../output/fieldbook/lab/windows-firefox-private.png) · [New normal window](../../output/fieldbook/lab/windows-firefox-new-normal.png) · [New private window](../../output/fieldbook/lab/windows-firefox-new-private.png)

### macOS Golden Gate · Safari 27

The first two normal visits 33 s apart agreed on all five groups. The repeat saw the existing marker. The first private visit followed the initial normal visit by 302 s. It had a fresh marker. Display and drawing changed, while the other three groups, address and operator stayed equal. A repeat 49 s later in that same private tab saw the marker and agreed on all five groups. Running the distributed pair query reproduced both private comparisons.

After closing the only private window, the original normal window was visible again. A separate private window supplied the fifth visit 303 s after the first private visit. Its marker was fresh. All four basic groups, address and operator stayed equal between private windows. The drawing changed. The pair query confirmed this result too. The same pattern appeared on the iPhone. These two allocations cannot establish a general rule for Safari.

**Why this matters for exact matching.** Even with no rival enrollments, a rule requiring equal display values would miss both Safari normal-to-private returns. Requiring the drawing as well would miss both fresh private returns on Safari. [WebKit describes changes to screen metrics and canvas readback](https://webkit.org/blog/15697/private-browsing-2-0/) under its privacy protections. The [Safari 26 release notes](https://webkit.org/blog/17333/) also cover restrictions for known scripts. These are plausible explanations. The observations do not identify which field changed or whether the browser classified this lab in any particular way.

The remote keyboard entered a semicolon in place of the colon in the first private URL. BrowserStack showed a connection error before Fieldbook loaded. Entering the hostname and verifying the complete HTTPS address resolved it. The error did not generate a submission.

[Normal window](../../output/fieldbook/lab/mac-safari-normal.png) · [Private window](../../output/fieldbook/lab/mac-safari-private.png) · [Normal window after close](../../output/fieldbook/lab/mac-safari-closed.png) · [New private window](../../output/fieldbook/lab/mac-safari-fresh.png)

### macOS Golden Gate · Firefox 162

BrowserStack's Firefox image warned that the security sandbox was disabled. The site information panel for the lab showed a secure connection and Enhanced Tracking Protection enabled. We left browser settings and prompts untouched. This is a compatibility observation on the supplied image. Treat stock installations separately.

The first accepted visit was private. A repeat in that tab 31 s later showed the existing marker and matched all five groups. Closing that window returned to the original normal new tab. Opening another private window gave a fresh marker 304 s after the first submission. The two private visits agreed on all groups, address and operator. After closing the second private window, we made a separate normal submission.

The third private window followed the normal visit by 304 s and had a fresh marker. Only the hardware group changed. This group bundles the reported touch-point and processor counts. We cannot tell which component changed. A [direct comparison](device-reference-checks.csv) from the first private visit to the normal visit after 346 s showed the same hardware difference. From the first private visit to the third after 650 s, all five groups agreed. These extra comparisons reuse the same visits and do not enter the timed totals. The address and operator stayed equal throughout.

[Normal window](../../output/fieldbook/lab/mac-firefox-normal.png) · [Private window](../../output/fieldbook/lab/mac-firefox-private.png)

## Reading the results

### Reproduce the counts

Use the [primary rows](device-checks.csv) to regenerate the [summary by address](device-conditions.csv). Each row refers to a pair. The gap, operator, address and group columns compare those two visits. The marker is observed on the **later visit only**. For a normal repeat the reference is the first normal visit. For a private repeat the reference is the initial submission in that tab, including a timed-out submission. For a timed return the reference is the original visit in the named starting mode, regardless of any repeat. A comparison in this log is diagnostic even when it satisfies the time and marker checks.

The following check uses only Python's standard library. Run from the repository root. It excludes controls and separate reference checks. If a required group is unavailable it contributes to the incomplete count, and that pair stays in the denominator. A zero in the pairs column means the condition is unmeasured.

```sh
python3 - <<'PY'
import csv
from pathlib import Path

folder = Path("docs/study")
def rows(filename):
    with (folder / filename).open(newline="") as source:
        return list(csv.DictReader(source))

modes = ("normal to private", "private to fresh private")
timed = [r for r in rows("device-checks.csv") if r["comparison"] in modes]
basic = ("environment", "display", "hardware", "region")
def totals(group):
    def matches(fields):
        return sum(all(r[f] == "same" for f in fields) for r in group)
    missing = sum(any(r[f] not in ("same", "diff") for f in basic) for r in group)
    return len(group), matches(basic), matches((*basic, "drawing")), missing

expected = []
for address in ("same", "diff", "unverified"):
    for mode in modes:
        part = [r for r in timed if (r["address"], r["comparison"]) == (address, mode)]
        expected.append((mode, address, *totals(part)))
expected.append(("combined", "all", *totals(timed)))
assert all(300 <= int(r["seconds"]) <= 1800 for r in timed)
assert sum(r[2] for r in expected[:-1]) == len(timed)
assert [list(map(str, r)) for r in expected] == [
    list(r.values()) for r in rows("device-conditions.csv")
]
for row in expected:
    print(*row)
PY
```
