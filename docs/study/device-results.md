# BrowserStack device log

**27 December 2026 · Supervised compatibility checks** · [Offline report](../../output/fieldbook/lab/device-report.html) · [Hosted lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Procedure](device-lab.md) · [Comparison rows](device-checks.csv)

The HTML report and screenshots are included in the local workspace and the extracted `fieldbook-lab-source.zip` bundle. A plain Git checkout contains the written log, [comparison counts](device-conditions.csv), source and instructions.

**40 accepted visits.** Six phone allocations supplied 18 visits and desktop sessions supplied 22. The count excludes dummy API tests, rejected form entries and declines. The 12 timed comparisons and the [separate phone comparison](#separate-comparison-of-similar-phones) answer different questions. All BrowserStack sessions ended. We verified zero remaining tickets, receipts, observations, quality records, consent records, address tags and operator tags in active D1. The hosted site stays online with its measurement endpoint gated by a one-use code.

One browser can return identical measurements while another browser shares those very same values. These checks measure whether individual groups stayed equal. They cannot estimate how often a search among many enrolled browsers would choose the right one. Neither the >90% correct-return target nor the <0.1% unseen false-link target has been evaluated.

In the tables, `same` and `diff` compare two available values. A `timeout` or `skipped` describes the later visit. An `unpaired` group has no usable comparison. None of these three missing-data statuses counts as agreement.

## Timed observations

The main checks produced **32 accepted visits** across six completed allocations and one interrupted allocation. Two real phones accounted for ten visits. Desktop sessions supplied 22, including the two normal visits from the interrupted Firefox run. The elapsed times come from the Worker. The separate phone-model checks are excluded.

Each completed allocation supplied two timed comparisons, with the starting mode varied across allocations. The eleven same-tab or later normal controls all saw the prior marker. All twelve timed returns had fresh markers and followed an observed native private-window or tab transition. One Windows Chrome return had no usable measurements. These counts give each completed allocation two rows and give Firefox two operating systems. They do not represent the planned 20% population mix.

| Return | Observed address | Pairs | Four basic groups equal | All five equal | Incomplete basic data |
| --- | --- | ---: | ---: | ---: | ---: |
| Normal → private | Same | 5 | 2 | 2 | 0 |
| Normal → private | Changed | 1 | 1 | 1 | 0 |
| Private → fresh private | Same | 5 | 5 | 3 | 0 |
| Private → fresh private | Changed | 1 | 0 | 0 | 1 |
| **All timed returns** | Both | 12 | 8 | 6 | 1 |

The first timed comparison on each completed allocation gave 4/6 agreements on the four basic groups and 4/6 with drawing. The additional comparisons gave 4/6 and 2/6, respectively. Both sets reuse the same allocations. The [condition file](device-conditions.csv) includes the unobserved address categories. The [recalculation](#reproduce-the-counts) checks the table against the de-identified pair log.

## Timed real-phone checks

Each main phone sequence used one uninterrupted BrowserStack Live allocation, accessed through Orca's local browser. All visits ran on a dedicated Cloudflare Worker. Both test phones came from the real-device catalog without SIM cards. Every accepted test visit used a distinct code. No personal login was entered. Session recording and cookie persistence were left off.

| Phone | Normal → private | Private → fresh private |
| --- | --- | --- |
| iPhone 16, iOS 18 Safari | 306 s. Display and drawing changed. The other three groups matched. | 405 s. All four basic groups matched. Drawing changed. |
| Galaxy S25, Android 15 Chrome | 364 s. All five groups matched. | 345 s. All five groups matched. |

- **iPhone.** A decline produced no submission. A normal repeat 49 s after the first submission saw the marker, matched the four basic groups and skipped the drawing as requested. A same-tab private repeat after 86 s saw the marker and all five groups matched. Closing the only private tab brought Safari back to its empty private group. The next visit showed a fresh marker.
- **Galaxy.** The first accepted visit was private. A same-tab control after 68 s saw the marker and all five groups matched. Closing the only Incognito tab returned Chrome to the normal tab list. The fresh private return was followed by a separate normal visit and another Incognito visit. One remote keyboard entry left the form empty. Browser validation prevented submission and D1 confirmed no additional record before the code was entered again.
- **Order matters.** Among the two timed phone runs, the iPhone began in normal mode and the Galaxy began in private mode. The other comparison on the same allocation is diagnostic. Repeats share a physical test context and cannot be treated as independent samples. The first Galaxy landing page opened in normal mode without measurement.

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

The first Incognito visit was the only one of six with a different address. The network operator stayed equal. No deliberate switch was made. The cause of the address change is unknown. The second private window's repeat agreed with the first Incognito visit on all five groups. It is a separate control, never a replacement for the timed-out attempt. Four [direct Chrome reference checks](device-reference-checks.csv) compare these six submissions in other combinations, including the original normal visit against the second Incognito visit. They add no new visits to the totals.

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

## Separate comparison of similar phones

**The S24 and S26 agreed on every measurement.** A browser returning with those same values would tie between the two catalog entries. The exact rule would say **unknown** with both in the pool. A score that sees only these five group values, including how common they are, also has equal evidence for both. If only one were enrolled, the other could appear to be a unique match. These are implications of the observed equality pattern. No live matcher ran.

The [model comparison rows](device-model-checks.csv) come from **eight additional visits**. We selected different models with the same listed operating system and browser before viewing results for that family. In BrowserStack's no-SIM real-device catalog, the iPhone 15 and 16 had no identical listed OS option. The Galaxy S24 and S25 also had no common OS. We selected the standard iPhone 13 and 14 with iOS 18 Safari, and the standard Galaxy S24 and S26 with Android 16 Chrome.

Each model had one allocation, one normal visit and one visit in a new native private context. Drawing was enabled on all eight. We compared earlier-model normal with later-model normal, earlier normal with later private, and the two private visits. Both private contexts were independently opened on the respective allocations. Each family's five rows reuse four visits, including two within-allocation checks. We imposed no minimum time here. None enters the timed table, even when its gap exceeds five minutes.

| From earlier to later model | Normal → normal | Normal → private | Private → private |
| --- | --- | --- | --- |
| iPhone 13 → 14 | Region differed, 188 s | Region and drawing differed, 257 s | Region and drawing differed, 156 s |
| Galaxy S24 → S26 | All five equal, 298 s | All five equal, 409 s | All five equal, 226 s |

Both the address and network operator differed between the two models in each family. They stayed equal inside each allocation. The region group combines reported languages and time zone. The iPhone pair therefore leaves open the more difficult case of phones sharing regional settings and a network. No public IP or operator was a matching input.

**Unexpected marker.** The first accepted normal S26 visit reported an existing copy of the fixed marker. Cookie persistence in BrowserStack was off. We confirmed the marker through a separate readback. Its cause is unknown. We retained the row as a diagnostic deviation. We cannot call it a verified first visit. All four private visits had fresh markers. The S24 normal → S26 private and S24 private → S26 private comparisons do not use the S26 normal record. Both still agreed on all five groups. Cloud bookings do not establish independent physical device or household labels.

Within each iPhone allocation only the drawing changed between normal and private, after 101 s on the 13 and 69 s on the 14. The display stayed equal on both phones. It had changed in the timed iPhone 16 check. Within each Galaxy all five matched, after 183 s on the S24 and 111 s on the S26. The S24 keyboard initially produced an invalid entry. The browser rejected it, D1 showed no submission and the unused ticket was revoked. A new code with slower entry worked. Chrome also offered an insecure fallback during navigation. We went back, entered the HTTPS address explicitly and verified the connection before continuing. No browser protections were relaxed.

[iPhone 13 normal](../../output/fieldbook/lab/look-iphone13-normal.png) · [Private](../../output/fieldbook/lab/look-iphone13-private.png) · [iPhone 14 normal](../../output/fieldbook/lab/look-iphone14-normal.png) · [Private](../../output/fieldbook/lab/look-iphone14-private.png)

[Galaxy S24 normal](../../output/fieldbook/lab/look-s24-normal.png) · [Incognito](../../output/fieldbook/lab/look-s24-private.png) · [Galaxy S26 normal](../../output/fieldbook/lab/look-s26-normal.png) · [Incognito](../../output/fieldbook/lab/look-s26-private.png)

## What the check can establish

Times measure seconds between the Worker's acceptances of specific visits. Each comparison uses its named reference regardless of later controls. Environment is the platform and browser vendor. Display covers the reported screen dimensions and color depth. Hardware covers reported touch and processor counts. Region covers languages and time zone. The optional fifth group compares a small drawing. The operator read group statuses and equality, elapsed times, marker status and network comparisons. No raw IP address or measurement was exported.

A fresh marker means the previous constant cookie was absent and the context could write and read the test value. A marker is independent of measurement equality. It supplies no user identity. Window closure was observed through the native UI. Allocation history alone cannot establish a physical device or household label.

The Live plan blocked manual IP Location on both phone and desktop. [BrowserStack's guide](https://www.browserstack.com/docs/live/device-settings/change-location) describes the multi-user requirement and the device restart for a simulated IP change. No plan, default location or network settings were changed. A GPS change cannot verify an IP change. For that condition use the same supervised physical device on two actual connections such as Wi-Fi and cellular, then require different edge address tags. A new allocation cannot establish that condition.

There was no enrollment search, independent unseen cohort, fitted classifier or 1/7/30-day follow-up. No Fingerprint Pro trial was needed. A controlled pilot still needs independent device, browser profile and household labels, verified unseen units, consent on every visit and a blinded comparison. The [field protocol](../research/field-protocol.md) describes the separation.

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

## Deployment and cleanup

- Tested [Fieldbook](https://fieldbook-q7.nika-tchighladze.workers.dev/) on Worker `fieldbook-q7` with dedicated D1 database `fieldbook-q7-intake`. Dashboard version prefix `e681db0a`, hosted source revision `2d78a69`. Worker logs, traces, issues and preview URLs were disabled. The production secret was encrypted. The bundle contains a blank pilot schedule. It excludes live credentials, visit codes, receipts and personal rosters.
- Four live public assets matched the local build byte for byte. They returned HTTP 200 with no-store, noindex, same-origin connection policy and no Set-Cookie header. A plain Python urllib request was rejected at the edge. Standard curl and the tested browsers reached the Worker.
- Authorized dummy checks returned 403 for an expired code, 204 for an unused code, 403 for a declined submission, 201 with a receipt for a valid submission, 403 when checking that code again and 409 on replay. Targeted cleanup left all five tables empty. The offline ticket tool passed issue, check, removal and zero-count readback against live D1.
- A small-screen Chromium check used mock responses to verify consent, rejection, the pending check, receipt, timeout and reset. The BrowserStack sessions used the real Worker and D1. The local regression run covered 159 Python tests, 71 JavaScript and Worker tests, 21 Chromium scenarios and TypeScript checks.
- The Python run includes [one in-memory query test](../../tests/test_lab_pairs.py) that exercises 1,152 artificial combinations of drawing status, value equality, session markers and address comparisons. Run `python3 -m unittest tests.test_lab_pairs -v` from the repository root. This checks the query and cleanup only. It supplies zero observations to the study.
- The [operator tool](../../ops/lab-codes/index.html) creates 15-minute codes. During timed batches the operator used disposable lab codes with a one-hour issue window, held separately from the repository. The validity window affects submission only. Test codes were never reused as labels or decision inputs.
- Test record deletion applies to the active tables. [Cloudflare D1 Free](https://developers.cloudflare.com/d1/platform/limits/) can retain recovery history for up to seven days. Ticket expiration only prevents future submission. See the [cleanup instructions](device-lab.md#remove-every-ticket).
