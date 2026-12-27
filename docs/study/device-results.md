# BrowserStack device log

**27 December 2026 · Supervised compatibility checks** · [Offline report](../../output/fieldbook/lab/device-report.html) · [Hosted lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Procedure](device-lab.md) · [Comparison rows](device-checks.csv)

The HTML report and screenshots are included in the local workspace and the extracted `fieldbook-lab-source.zip` bundle. A plain Git checkout contains the written log, [comparison counts](device-conditions.csv), source and instructions.

One browser can return identical measurements while another browser shares those very same values. These checks measure whether individual groups stayed equal. They cannot estimate how often a search among many enrolled browsers would choose the right one. Neither the >90% correct-return target nor the <0.1% unseen false-link target has been evaluated.

In the tables, `same` and `diff` compare two available values. A `timeout` or `skipped` describes the later visit. An `unpaired` group has no usable comparison. The three cases with missing data never count as agreement.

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

The remote keyboard entered a semicolon in place of the colon in the first private URL. BrowserStack showed a connection error before Fieldbook loaded. Entering the hostname and verifying the complete HTTPS address resolved it. The error did not generate a submission.

[Normal window](../../output/fieldbook/lab/mac-safari-normal.png) · [Private window](../../output/fieldbook/lab/mac-safari-private.png) · [Normal window after close](../../output/fieldbook/lab/mac-safari-closed.png) · [New private window](../../output/fieldbook/lab/mac-safari-fresh.png)
