# Private browser recognition before login

**Research and implementation plan · 27 December 2026**

**Run a 60-device pilot before funding a live service.** The open question is whether the system can choose the **right** previous browser more than 90% of the time in each private-return condition while linking fewer than 0.1% of new browsers to anyone in the pool. A stable identifier shared by two phones can give the wrong answer on every return from one of them.

[Four-page brief](output/pdf/private-browser-study.pdf) · [Evidence review](docs/research/2026-12-27-evidence.md) · [Approved design](docs/superpowers/specs/2026-12-27-browser-recognition-design.md) · [Engineering plan](docs/superpowers/plans/2026-12-27-browser-recognition.md)

## What is known

In a check of one million rows from the [public Firefox study](https://fingerprinting.study/download.html), **4,481 of 500,000** held-out rows matched exactly one enrollment in pools of 1,000. In pools of 10,000 the count rose to **18,224**. These are collisions of one modeled value. The data lacks verified device identities, private-session pairs and IP-change labels. It cannot establish performance for the proposed app.

The [aggregate table](docs/research/collision-counts.csv) and [reproduction notes](docs/research/reproduction.md) cover all four sizes, operating-system subsets and the statistical calculations. Only aggregate counts are included. The field materials are blank. There has been no deployment, trial use or live-device study.

## How to run the study

1. **Rehearse locally.** Follow tasks 1–6 of the [plan](docs/superpowers/plans/2026-12-27-browser-recognition.md). Test decisions, consent, separation of answers from measurements, withdrawal and deletion before collecting any participant data.
2. **Check the setup.** Follow the [operator sheet](docs/research/field-protocol.md) with a copy of the [60-slot pilot roster](docs/research/pilot-roster.csv) on controlled storage. There are 40 enrollments, 80 returns and 20 never-enrolled visits. This is a rehearsal. Keep deliberately chosen lookalikes in their own panel.
3. **Compare offline.** Give exact and interpretable weighted matching the same visits. Use separate fitting, tuning and blind cohorts. Fill one [80-row exploration grid](docs/research/study-grid.csv) per method and population. Each size and time has four return conditions and a separate new-browser check. Mark infeasible tests unmeasured.
4. **Confirm one decision.** Lock the method, pool size, elapsed time, participants, attempts and sample sizes before evaluating blind results. Use the [qualification workbook](outputs/browser-study-20261227/qualification.xlsx) for the balanced five-group population. Keep service disabled unless all requirements pass and a shadow study is separately approved.

## Using the workbook

Make a fresh copy for **one** prespecified pool size, time and locked method. Its five one-sided tests use a 1% error budget each. Claims across several sizes, times or separate platforms need their own adjustment. The workbook cannot verify independence or how a visit was collected.

- On **Decision**, set the pool and interval. Set **Verified?** to Yes only after checking consent, independent device and household labels, equal planned and eligible counts across groups within each condition, timing, private context, network evidence and sealed predictions against the field protocol.
- On **Counts**, fill the yellow cells for each platform. Enter explicit zeros. Eligible includes verified collection failures. Unknown is calculated as eligible less correct and wrong. A wrong return is a link to another browser. Any link on a never-enrolled visit is wrong.
- In **Unresolved**, enter attempted trials lacking required proof outside the eligible count. Record declines and pre-visit no-shows only as permitted recruitment totals. The conservative calculation counts each unresolved attempt as an error. Track systematic losses separately and withhold a claim if a browser group is selectively lost.
- Return to **Decision**. “Meets bounds” clears the numerical screen only. Any other status needs investigation or more evidence from a new study. Never continue adding trials to a fixed sample after seeing its result.

**Numerical check for a disposable copy.** Select 1,000 and 7 days. In each return condition enter 100 eligible per group, with 94 correct in one group and 93 in each of the other four. Enter 921 eligible new browsers per group. Set all wrong and unresolved counts to zero. With verified conditions the screen shows “Meets bounds”. Reducing a 94 to 93 in one condition changes the result to “Inconclusive”. These figures are artificial. They illustrate the difference between clearing a point target and clearing its confidence bound.
