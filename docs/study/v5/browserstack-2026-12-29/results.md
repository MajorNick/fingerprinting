# Fieldbook V5 · BrowserStack readiness for the iPhone challenge

29 December 2026 UTC · [Offline briefing](../../../../output/v5-iphone-readiness.html) · [Fixed order and decision rules](protocol.md) · [12 observations](availability.csv) · [Original study packet](../challenge.html)

**Stop before enrollment.** In Orca's local browser I used 12 no-SIM BrowserStack Live bookings to inspect native Safari. The [28-position study](../../v4-schedule.csv) requires independently witnessed matched phones and real cellular returns. No study positions were attempted. Accuracy, false links, wrong returns, unknown results, collisions and IP-change performance remain unmeasured.

## Direct observations

| Safari controls on shared Live bookings | iOS 18 | iOS 26 |
| --- | ---: | ---: |
| Requested and checked | 6/6 | 6/6 |
| Empty Private group confirmed | 6 | 0 |
| Management restriction shown | 0 | 6 |
| Inconclusive, unavailable or substituted | 0 | 0 |

I recorded the model, OS version and Safari from Live’s Device Info. On iOS 18 I opened the tab overview, selected Private and verified the selected empty group and Private Browsing explanation. On iOS 26.6 the New Private Tab menu item was visible in every booking. Selecting it showed **Private Browsing Unavailable** and attributed the setting to an app or device management. A visible private-tab option alone would have falsely passed all six restricted bookings. The iPhone 14 appeared separately on both sides of the split, on 18.0 and 26.6.

These are operator observations of 12 configurations across 11 model names. They cannot certify physical identity, independent phones, identical trios or a causal OS effect. In particular, this restriction is not a finding about unmanaged personal iPhones. [Apple documents the management control](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web). The earlier [V4 release checks](../../v4-safari/results.md) saw the same message on 26.1 and 26.4. Those earlier bookings are excluded from the counts above.

The first booking opened the previously configured V4 consent page. I did not accept consent, enter a code or initiate measurement. The other checks used Safari's tab controls without navigating to a study visit. No registration, ticket issuance, private-page submission, database operation, upgrade, change of protections or network switch was performed. I stopped each session and verified the Live catalog returned with no session toolbar. Temporary interface snapshots were removed. Provider access logs and retention were not audited.

## Why the 28 visits cannot be scored here

Every enrolled phone needs a Wi-Fi return and a cellular return. The four other phones must be independently known to be unseen. The operator also needs to keep all eight enrolled phone/profile assignments through the enrollment review and both returns. No independent inventory, second human witness, private custody volumes or matched sets were established. Sequential bookings cannot supply that evidence.

* The Live dashboard showed No SIM and SIM Pro. On the iPhone 16 Plus the location menu reported that the current plan excludes geolocation. The [shared Live SIM documentation](https://www.browserstack.com/docs/live/device-settings/sim) limits testing to SMS and excludes mobile data.
* BrowserStack’s [simulated IP location](https://www.browserstack.com/docs/live/device-settings/change-location) restarts the device. A simulated location or throttled connection cannot establish transport or uninterrupted continuity.
* The catalog lacked the [Dedicated tab](https://www.browserstack.com/docs/custom-device-lab/live). Even in Custom Device Lab the [Live mobile data feature](https://www.browserstack.com/docs/custom-device-lab/live/use-mobile-data) is documented for Android only. Do not purchase an upgrade on the assumption it supplies these iPhone conditions.

### Schedule impact, conditional on the observed restriction

The following calculation asks what would happen **if the required iOS 26 phones had the same restriction**. It counts requirements in the existing schedule, never failed observations. The cellular limitation applies independently of whether the restriction recurs.

| Required position | Planned | Cellular required | iOS 26 private required | Both requirements | Affected at least once |
| --- | ---: | ---: | ---: | ---: | ---: |
| Enrollments | 8 | 0 | 2 | 0 | 2 |
| Normal → private, same address | 4 | 0 | 2 | 0 | 2 |
| Normal → private, changed address | 4 | 4 | 2 | 2 | 4 |
| Private → fresh private, same address | 4 | 0 | 2 | 0 | 2 |
| Private → fresh private, changed address | 4 | 4 | 2 | 2 | 4 |
| Unseen first visit | 4 | 0 | 2 | 0 | 2 |
| **Total** | **28** | **8** | **12** | **4** | **16** |

Of 28 positions, 24 require Private Browsing. The two constraints would directly affect 8 + 12 − 4 = 16 positions. Four cellular returns also require iOS 26 Private Browsing. The other 12 positions do not form a valid partial study. Two of the four required private enrollments would already be missing. A smaller gallery changes both collision risk and the chance of a wrong match.

## Can dropping display help?

**Separate, retrospective calculation.** I re-counted only the earlier two-candidate panels in which all four visit rows reported iOS 18. The normal-start [observations](../../safari-lookalikes/visits.csv) and [comparisons](../../safari-lookalikes/comparisons.csv) give L01, L04 and L07. The private-start [observations](../../safari-lookalikes/private-starts/visits.csv) and [comparisons](../../safari-lookalikes/private-starts/comparisons.csv) give P03. These are historical flags, independent of today’s availability checks. They remain in the original working materials outside the V5 commits.

| Earlier iOS 18 panel | Groups | Unique correct | Wrong | Tied | No match | Would link to the other if alone |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Normal start | Frozen four | 3/6 | 0 | 0 | 3 | 0/6 |
| Normal start | Without display | 4/6 | 0 | 2 | 0 | 2/6 |
| Private start | Frozen four | 2/2 | 0 | 0 | 0 | 0/2 |
| Private start | Without display | 0/2 | 0 | 2 | 0 | 2/2 |

To reproduce, compare each return with its own and the other start in either time order. Use only complete agreement on environment, display, hardware and region. Repeat the tally leaving out display. Agreement with both is a tie. Neither is a no-match. Both are unknown. The last column is a hypothetical removal of the correct reference from that pair and is **not** an unseen-browser false-link estimate.

L07 gained two unique results because the two phones had different region readings. L04 lost one unique result and both directions tied. One L04 start also had a prior marker. P03 lost both unique results. In P03, the phones differed in model and minor OS version. All comparisons used short gaps of 38–78 seconds, unchanged within-booking addresses and related return directions. They cannot support the 5–30 minute challenge or a test on matched trios. Do not pool this selected subset with the older [full historical analysis](../../../research/2026-12-28-fieldbook-v5-evidence.md).

## Practical changes for the next attempt

1. **Check eligibility before registration.** Use the native Private group on every candidate phone, including normal starts and unseen reserves. Confirm an empty usable group, then close it without visiting the study site. Do not disable policies, relay or privacy protections. Keep a count of ineligible devices. Never replace an enrolled failure.
2. **Move the supervised challenge to controlled phones.** Reserve four matched trios, two on iOS 18 and two on iOS 26. Within each trio verify model, OS release, language, time zone and common starting Wi-Fi. At least the eight returning phones need real cellular service. Maintain custody and record actual network transport and address change separately. Keep the four unseen phones out of enrollment.
3. **Test the logistics first.** Arrange the independent custodian, evaluator and informed consent, with separate approved records, a checked deletion path and the [original 300–1,800 second windows](../../v5.md). Rehearse the eight-start review with blank forms and a synchronized clock. Stop before the first return if a required phone lacks verified continuity or if either arm lacks 4/4 singleton starts against the full gallery.
4. **Keep the exact rule frozen.** The display comparison shows a tradeoff, with no demonstrated safe improvement on matched phones. Keep ties unknown. Stop advancement on a wrong return, any unseen link or incomplete primary measurement. No 60-device pilot or population qualification follows from these availability checks.
