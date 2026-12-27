# Private-return study operator sheet

**Purpose.** Test whether the same browser on the same physical unit can be recognized before login when private storage starts empty. Conduct only with informed volunteers or controlled lab devices on the study origin. This is a proposed protocol. The separate [hosted device lab](../study/device-lab.md) supports compatibility checks. Field enrollment has not begun.

[Blank pilot roster](pilot-roster.csv) · [Blank exploration grid](study-grid.csv) · [Definitions and model](../superpowers/specs/2026-12-27-browser-recognition-design.md) · [Sources and sample sizes](2026-12-27-evidence.md)

## Before recruitment

- [ ] Assign a coordinator to manage consent, physical-unit labels, withdrawals and keys. Assign a separate evaluator to score sealed predictions. Set the target browser versions, study dates, actual operator contact, storage locations and deletion date before showing the consent screen.
- [ ] Write down the chosen pool, checkpoint, method version, participant criteria, split seed, sample size, error budget, planned primary attempts and treatment of failures. A discovery run should be labeled exploratory on every report.
- [ ] Verify a private study hostname and one-use ticket flow. Initial page delivery should have no measurement requests, ad scripts, outside analytics, user-specific query strings or persistent identity state. Test decline, withdrawal, expiration and deletion with dummy records. Audit logging and any platform recordings.
- [ ] Keep the completed roster and receipt mapping on controlled storage outside the project folder. Keep labels out of the browser, URL, scoring file and any vendor dashboard. The sample slot numbers in the template are for scheduling only. They are never tokens or answers to supply to the app.
- [ ] Randomly assign distinct verified units to the roster slots within each platform. Keep the same physical device and browser profile throughout that unit's run. Prevent devices or households from crossing fit, tuning, blind or challenge partitions. A human inventory check or supervised tester can establish sameness without collecting hardware serial numbers.

**Suggested plain-language invitation.** “This voluntary study measures whether our site can recognize your browser when you return in private mode or change networks. After you agree, we compare a small set of browser, display, hardware and regional settings. We check whether the public network address changed. We use a temporary test cookie to check session separation. The optional drawing comparison is separate. You can decline or withdraw. Your choice will not affect your account.” Add the actual operator, recipients, retention, withdrawal process and participant rights before use. Reconfirm consent on each visit. No participation is required to use unrelated services.

## 1. Check cloud compatibility

Use one uninterrupted BrowserStack Live allocation per sequence. Select a device on which the native private UI is visible. Confirm that cookie persistence and cross-device state sharing are off. Avoid simultaneous shared-state tabs. Use a test-only allocation or a local device if this would disturb another user's configuration. Do not delete saved cloud cookies. Never sign in to personal services on a shared phone.

1. Check the browser version, actual private window or tab, basic navigation, HTTPS reachability and test marker behavior. Record an unavailable private UI as unsupported on this rig.
2. Try normal → private and a separate private → closed → fresh private sequence under unchanged network conditions. Confirm teardown manually. A reload is only a control.
3. If IP Location is included, record any restart and allocation uncertainty. The [Live guide](https://www.browserstack.com/docs/live/device-settings/change-location) documents a device restart and loss of Local testing. A location label or GPS change does not demonstrate a new edge address.
4. Record compatibility results separately. Treat a reallocated phone, a restarted session with unverified continuity, or two bookings of the same model as unresolved. Do not use cloud bookings to fill an independent device quota without independent physical proof.

## 2. Run the 60-unit pilot

Use the [roster](pilot-roster.csv) at 5–30 minutes. Each of the five groups supplies four normal anchors, four private anchors and four never-seen units. For each anchor arm, two units try the original connection first and two try the alternative first. The assignments sum to 40 enrollments, 20 returns per case across four cases, and 20 first visits. Total 140 planned visits, excluding optional controls. The pilot can expose a bad experiment or an impossible observation budget. It cannot establish the target rates.

| Visit | Operator action | Evidence to record separately from matching |
|---|---|---|
| Normal anchor | Enroll once in the normal browser on connection A. | Same physical unit, browser and profile confirmed, receipt, time, marker write and read. |
| Private anchor | Start from no open private contexts, open a new private context on A and enroll once. Close all private contexts afterward. | No previous normal enrollment, receipt, end-of-session confirmation, network tag available. |
| Same-IP return | From a fully closed private state open a new native private session on A. Use a fresh ticket. Close it after the receipt. | Actual edge-address equality, prior marker absent, time window, current version, receipt or failure. |
| Changed-IP return | Switch the same hardware to B, for example cellular or a separate hotspot for a laptop. Start another fresh private session. | Actual edge-address difference, connection type, optional operator change, prior marker absent and time window. |
| U first visit | On a previously unused physical unit, open a fresh private session with a single new ticket. Never enroll the unit. | Independent absence from all pools, actual platform, receipt or failure. No change label. |

**Timing check.** Start the pilot with coordinated enrollment. For example, enroll all 40 references in minutes 0–5, run the first private returns in minutes 10–15 and the other network condition in minutes 20–25. Schedule the 20 new visits after minute 5. Always check actual timestamps and leave time to close every private context. When working with fewer operators, use smaller pilot pools, label their true sizes and keep their scores separate. No query can search an enrollment created later.

**Teardown matters.** On Chrome close **every** Incognito window or tab. On Firefox close every private window. On Safari close private tabs, then open a standalone new private tab. Minimized, hidden or locked tabs can still be open. In each completed visit check that a constant session marker can be written and read after consent. Before the next fresh visit writes anything, the previous marker must be absent. If the check cannot run, record why and independently verify teardown. Never relax a browser protection to complete the test. [Chrome](https://support.google.com/chrome/answer/95464?hl=en) · [Firefox](https://support.mozilla.org/en-US/kb/private-browsing-use-firefox-without-history) · [WebKit](https://webkit.org/tracking-prevention/)

## 3. Reconcile every attempt before opening predictions

The coordinator records one of the following outcomes in each appropriate roster status field. Keep details in a controlled event ledger. Use no names, IP addresses, URLs with tickets or raw browser readings in notes.

| Status | Treatment |
|---|---|
| `valid` | Independent unit, timing, mode and required address relation verified. Include the first designated attempt. |
| `collection_failed` | Valid attempt, no usable measurement or decision. Include as unknown. A failed anchor remains an empty reference. |
| `unverified` | Identity, teardown or network proof missing. Do not declare success. Report in coverage and conservative bounds. |
| `deviation` | Unexpected marker, wrong time, wrong actual IP condition or duplicate. Keep an audit row. Never choose a better retry. |
| `no_show` | No visit happened. Count for recruitment. Replace only from a list declared before results. |
| `withdrawn` | Stop use, remove linked records and invalidate affected derived artifacts. Report aggregate attrition only. |

Freeze the valid manifest and record its checksum before scoring. A different actual address than planned is a deviation in the primary analysis. Keep an exploratory breakdown by actual address, never substitute attempts silently. Unresolved attempted U visits count as false links in the conservative analysis. Lost scheduled returns count as misses there. If missingness reverses a pass, breaks the platform quotas or is systematically related to a browser, withhold the balanced claim.

## 4. Expand only after the pilot works

- Audit mislabels, third-party network requests, unexpected cookie persistence, duplicate tickets and missingness. Fix protocol bugs first and repeat the pilot on a new wave. Check the fraction of exact ties and the number of distinguishable enrollment records. If distinct values divided by enrolled units cannot clear the target with perfect repeats, stop that value-only method at that size.
- Give a deliberate lookalike panel its **own** pool and queries. Include two different same-model iPhones with matching OS and locale on one Wi-Fi, two similar Android phones, two centrally managed desktops, shared hotspots and an unrelated browser on the same device. Test the regular pool separately. A correct abstention is better than linking a lookalike. Report wrong-return and U errors separately.
- Collect fresh U devices at each primary time window, balanced like the enrollments. Never reuse a U device as independent evidence at another time. A given U visit may be replayed against multiple nested pools for analysis. Shared queries do not increase the number of independent units. Revisit anchors at 24 ± 4 hours, 7 ± 1 days and 30 ± 3 days, always comparing to the original anchor. Track genuine updates and relay changes rather than editing browser values.
- For the entry-level discovery wave use 100 fitting anchors plus a separate tuning pool of 100 anchors and 100 U at the immediate checkpoint. Expand only where additional evidence can change the decision. Seal qualification devices and their labels. A 100/100 discovery cannot validate a 1-in-1,000 error target.
- A 30-day result requires elapsed time. Never replace a month with a modified clock. Keep the keys and retention windows consistent with the [design](../superpowers/specs/2026-12-27-browser-recognition-design.md).

## 5. What to hand back

Fill a separate copy of [the grid](study-grid.csv) per frozen model and population. For a prespecified single-size, single-time confirmation, also use a fresh [qualification workbook](../../outputs/browser-study-20261227/qualification.xlsx) and the [entry instructions](../../README.md#using-the-workbook). Preserve counts for every case. For a genuine return, correct + wrong + unknown = eligible. For U, correct links = 0 and wrong + unknown = eligible. The estimate is correct / eligible for returns and wrong / eligible for U. Record a one-sided lower bound for returns and an upper bound for U. Use proportions from 0 to 1. Leave a zero-denominator estimate empty. Mark each line `unmeasured`, `exploratory`, `inconclusive`, `fail` or `pass` according to the design. Keep diagnostic controls separate.

Show coverage, worst case, every platform, wrong returns, new false links, precision at plausible traffic shares, and missingness. Remove the intake records after verified export. Destroy temporary joins, comparison keys and row-level local files on schedule, verify a withdrawal, and retain only the aggregate report. A passing result permits a review for shadow testing only.
