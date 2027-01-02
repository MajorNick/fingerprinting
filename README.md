# Private browser recognition before login

## Start here

**Working on this project?** Follow the [feedback loop](AGENTS.md) and check the [lessons from earlier work](docs/feedback.md). Run `./check` for a quick baseline or `./check --full` for the full local suite.

**V6 · Shared lab bookings** · [Assisted Android results and replication](docs/study/v6/results.md) · [Offline Android diagnostics](docs/study/v6/android-diagnostics.md) · [BrowserStack procedure and blank schedules](docs/study/v6/README.md) · [Historical replay](output/v6.html#history) · [Synthetic rehearsal](output/v6.html#synthetic) · [Local readiness review](docs/study/v6/readiness.md)

Adding Android major raised correct private returns from 4/15 to 11/15 in the first assisted study and from 8/14 to 12/14 in the replication. **The replication was inconclusive.** One return missed its window, leaving 47 of 48 required visits. Both Safari panels remain unrun. Recognition stays offline. Run `python3 -m ops.v6 walkthrough` for a disposable booking.

**V4 Safari challenge** · [Open the offline rehearsal](output/v4.html) · [Operator guide](docs/study/v4.md) · [28-visit schedule](docs/study/v4-schedule.csv) · [Printable sheet](output/pdf/v4-run-sheet.pdf)

Run `./start-study --v4` for a synthetic rehearsal. V4 checks whether eight enrollments can be distinguished before evaluating private returns and four unseen phones. Enrollment and scoring stay offline.

**V4 deployed** · [Open the Safari visit](https://fieldbook-q7.nika-tchighladze.workers.dev/v4) · [Real-device results](output/v4-safari.html) · [Findings](docs/study/v4-safari/results.md) · [Release verification](docs/study/v4-safari/release.md) · [Test protocol](docs/study/v4-safari/protocol.md)

On a supervised test phone, open `/v4` and use a new 32-character code from the [local operator page](ops/lab-codes/index.html) for each visit. The V4 page skips drawing and the optional display breakdown. The original lab at `/` retains the V3 options.

**Safari on similar iPhones** · [Explore the pairs](output/safari-lookalikes.html) · [Findings](docs/study/safari-lookalikes/results.md) · [Normal starts](docs/study/safari-lookalikes/protocol.md) · [Private starts](docs/study/safari-lookalikes/private-starts/protocol.md)

**V3 deployed** · [Open the device lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Explore real Safari returns](output/v3-safari.html) · [Results](docs/study/v3-safari/results.md) · [Release checks](docs/study/v3-safari/release.md) · [Supervised Safari procedure](docs/study/v3-safari/protocol.md) · [Operator file](ops/lab-codes/v3.html)

For supervised phones, choose **Compare display parts** and use the 64-character one-use code from the operator on each visit. This compares reported dimensions and color depth separately within one booking. The optional drawing has a separate choice. Keep recognition off.

**Proposed Safari network check** · [Interactive run sheet](output/safari-ip-check.html) · [Print one page](output/pdf/safari-ip-check.pdf) · [How to interpret a switch](docs/study/v3-network.md#hosted-v3-follow-up)

**V3 local study** · [Explore Safari returns and simulated lookalikes](output/v3.html) · [V3 guide](docs/study/v3.md) · [Display check](docs/study/v3-display.md) · [IP change checks](docs/study/v3-network.md)

Run `./start-study --display` for a consented two-visit display check, or `python3 -m study.v3 --summary` to compare eight rules on fabricated examples. The three groups that repeated on every recorded Safari return also made two simulated lookalikes indistinguishable. All 40 Safari returns in the original and V2 studies kept their starting public IP. The four return targets and the new-browser error limit remain unverified.

**V2 deployment history** · [Open the lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Explore the eight phone bookings](output/v2-mobile.html) · [Results and caveats](docs/study/v2-mobile/results.md) · [Run the local checks](docs/study/v2.md) · [Research and priorities](docs/research/2026-12-28-upgrade-priorities.md)

The V2 mobile checks delivered 120 readings across 24 visits. Four basic groups agreed on 7/8 first returns. Including the drawing reduced this to 6/8. All 16 return addresses matched the respective starting address. One starting marker was already present. The [interactive report](output/v2-mobile.html) includes a fresh-start filter. The checks cannot establish identification accuracy or the false-link rate.

The hosted V2 collector preserves groups completed before the deadline. It still requires a fresh code and consent for each visit. Recognition stays off. Use `./start-study --diagnostics` for a supervised, two-visit component check on this computer. Run `python3 -m study.comparison --summary` for a synthetic comparison of six offline policies. The [pilot explorer](output/v2-agreement.html) uses the earlier BrowserStack agreement counts.

**BrowserStack pilot complete** · [Two-page decision brief](output/pdf/cloud-pilot-decision.pdf) · [Findings and next steps](docs/study/cloud-pilot/results.md) · [Explore all 60 bookings](output/fieldbook/lab/cloud-pilot.html) · [Rebuild the report](docs/study/cloud-pilot/data.md#reproduce-the-offline-report)

**Keep recognition offline.** The pilot recorded 140 supervised visits. Four groups agreed on 29/40 first private returns (72.5%). Including the drawing reduced that to 21/40 (52.5%). Eight returns had an edge address different from the start, all on Windows. The bookings cannot establish identification accuracy or the false-link rate. The [next step](docs/study/cloud-pilot/results.md#what-to-improve-next) is independent labeling on physical devices with controlled network changes.

**Hosted device lab** · [Open Fieldbook](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [Run a supervised test](docs/study/device-lab.md) · [BrowserStack observations](docs/study/device-results.md)

The public page is for supervised test devices. A fresh one-use code and consent are required before measurements start. Open the [local code tool](ops/lab-codes/index.html) as a file on the operator computer. Only the operator uses the Cloudflare console. Delete tickets after testing, within 48 hours. No participant recruitment or identity decisions run on this site.

**Earlier checks, separate from the pilot.** Across 40 accepted visits, we made [12 timed comparisons](docs/study/device-results.md#timed-observations). Four basic groups stayed equal in 8 of 12 returns. Including the drawing reduced that to 6 of 12. In a [separate check](docs/study/device-results.md#separate-comparison-of-similar-phones), a Galaxy S24 and S26 agreed on all five groups even between private windows on different phones. The exact rule would return **unknown** with both enrolled.

**On this machine**, run `./start-study` from the project folder. Open the printed **Operator** link and use the **Participant** link in a separate clean test profile on the same computer. Keep both links private. Try the [two short walkthroughs](docs/study/pilot.md) or follow the [local rehearsal guide](docs/study/local-rehearsal.md).

The rehearsal holds one-use codes, consented test observations, receipts and operator checks in temporary local storage. It uploads nothing and makes no recognition decisions. A receipt confirms delivery. An operator must independently verify the physical device, browser profile, native mode and private-session teardown. Loopback cannot verify a change of public address.

**To erase**, use **Withdraw slot** for one slot or press **Ctrl+C** in the terminal to stop both pages and clear the temporary stores. Close test profiles and clear copied codes. After a hard kill, follow the [crash procedure](docs/study/local-rehearsal.md#limits). If an open-file checker such as `lsof` is missing or ownership is uncertain, leave unverified folders untouched and seek operator help.

**For a separate offline check**, run `python3 -m study.cli rehearse --config configs/pilot.json`. It needs no account, uses only fabricated observations and prints exploratory counts. An [authorized field pilot](docs/study/labels.md) needs a separate private wave and independent labels. No real accuracy has been measured.

**Fresh checkout** requires Linux with tmpfs at `/dev/shm`, Python 3.12+, Node 24 with npm, and Chromium for browser checks. Run `npm ci` once, then `./start-study`. With npm 12 the optional esbuild or workerd scripts may be blocked. On this Linux x64 host the platform binaries supported a clean install, build, tests, local Worker and dry run. Keep global script policy intact.

## Study question

Can the system choose the **right** previous browser more than 90% of the time in each private-return condition while linking fewer than 0.1% of new browsers to anyone in the pool? A stable identifier shared by two phones can give the wrong answer on every return from one of them.

[Four-page brief](output/pdf/private-browser-study.pdf) · [Evidence review](docs/research/2026-12-27-evidence.md) · [Approved design](docs/superpowers/specs/2026-12-27-browser-recognition-design.md) · [Engineering plan](docs/superpowers/plans/2026-12-27-browser-recognition.md)

## What is known

In a check of one million rows from the [public Firefox study](https://fingerprinting.study/download.html), **4,481 of 500,000** held-out rows matched exactly one enrollment in pools of 1,000. In pools of 10,000 the count rose to **18,224**. These are collisions of one modeled value. The data lacks verified device identities, private-session pairs and IP-change labels. It cannot establish performance for the proposed app.

The [aggregate table](docs/research/collision-counts.csv) and [reproduction notes](docs/research/reproduction.md) cover all four sizes, operating-system subsets and the statistical calculations. Only aggregate counts are included. The field materials are blank. Hosted compatibility checks stay separate from the verified field cohort. No Fingerprint Pro trial data was used.

The [operator sheet](docs/research/field-protocol.md) and [60-slot roster](docs/research/pilot-roster.csv) describe the proposed pilot. Discovery would need independent fitting, tuning and blind cohorts. Record each method and population on a separate [exploration grid](docs/research/study-grid.csv). Keep untested points unmeasured and serving disabled.

## Using the workbook

Make a fresh copy of the [qualification workbook](outputs/browser-study-20261227/qualification.xlsx) for **one** prespecified pool size, time and locked method. Its five one-sided tests use a 1% error budget each. Claims across several sizes, times or separate platforms need their own adjustment. The workbook cannot verify independence or how a visit was collected.

- On **Decision**, set the pool and interval. Set **Verified?** to Yes only after checking consent, independent device and household labels, equal planned and eligible counts across groups within each condition, timing, private context, network evidence and sealed predictions against the field protocol.
- On **Counts**, fill the yellow cells for each platform. Enter explicit zeros. Eligible includes verified collection failures. Unknown is calculated as eligible less correct and wrong. A wrong return is a link to another browser. Any link on a never-enrolled visit is wrong.
- In **Unresolved**, enter attempted trials lacking required proof outside the eligible count. Record declines and pre-visit no-shows only as permitted recruitment totals. The conservative calculation counts each unresolved attempt as an error. Track systematic losses separately and withhold a claim if a browser group is selectively lost.
- Return to **Decision**. “Meets bounds” clears the numerical screen only. Any other status needs investigation or more evidence from a new study. Never continue adding trials to a fixed sample after seeing its result.

**Numerical check for a disposable copy.** Select 1,000 and 7 days. In each return condition enter 100 eligible per group, with 94 correct in one group and 93 in each of the other four. Enter 921 eligible new browsers per group. Set all wrong and unresolved counts to zero. With verified conditions the screen shows “Meets bounds”. Reducing a 94 to 93 in one condition changes the result to “Inconclusive”. These figures are artificial. They illustrate the difference between clearing a point target and clearing its confidence bound.
