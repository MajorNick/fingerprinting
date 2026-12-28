# Real Safari checks for Fieldbook V4

28 December 2026 · [Live visit](https://fieldbook-q7.nika-tchighladze.workers.dev/v4) · [Offline results](../../../output/v4-safari.html) · [Visit flags](visits.csv) · [Protocol](protocol.md) · [Deployment](release.md)

**Both iPhone models on iOS 18.6 showed the same pattern.** After a normal start, the display reading changed on each fresh private return. After a private start, the four readings agreed on each return. The check measured consistency within each booking. It cannot establish whether V4 would identify the correct phone among similar candidates.

## Four planned BrowserStack bookings

The iPhone 16 completed both paths. The two iOS 26 bookings could not open a private tab. This leaves one completed planned booking for each starting mode.

| Booking | Safari device | Start | First private return | Repeat from the same start |
| --- | --- | --- | --- | --- |
| A | iPhone 16 · iOS 18.6 | Normal | 334 s · display differed | 402 s · display differed |
| B | iPhone 16 · iOS 18.6 | Private | 336 s · all four agreed | 399 s · all four agreed |
| C | iPhone 17 · iOS 26.4 | Normal planned | Blocked | Blocked |
| D | iPhone 17 Pro · iOS 26.1 | Private planned | Blocked | Blocked |

The Worker accepted 6 of 12 planned submissions. One of two observed first returns agreed on all four groups. Repeats reproduced both results. They share the same starting visits and do not increase the number of independent bookings.

Both iOS 26 devices displayed **Private Browsing Unavailable** when the operator selected a new private tab. Safari attributed it to an app or device management. [Apple documents this restriction](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web). This observation is specific to the two allocations. No policy or setting was changed. Under the predeclared protocol neither booking received a code. In a separate normal-mode UI check on each phone, declining the visit produced the expected confirmation and left every active intake count at zero.

## Additional iPhone 16 Pro bookings

The two managed-device restrictions triggered the follow-up pair specified in the [protocol](protocol.md). They are reported separately so the original coverage stays visible.

| Booking | Safari device | Start | First private return | Repeat from the same start |
| --- | --- | --- | --- | --- |
| E | iPhone 16 Pro · iOS 18.6 | Normal | 714 s · display differed | 782 s · display differed |
| F | iPhone 16 Pro · iOS 18.6 | Private | 332 s · all four agreed | 399 s · all four agreed |

Both additional bookings completed all three visits. As in the planned set, one of the two first returns agreed on all four groups. Both repeats reproduced the first result.

Cloudflare's dashboard temporarily stopped responding during ticket preparation for E. The booking stayed open. After the dashboard recovered, the operator verified the accepted start and confirmed that the pending ticket had not been created. The operator issued it once successfully, verified it was unused and completed both returns within the original time window. No accepted visit was repeated to resolve the interruption.

## Network evidence

All eight returns had the same observed public address and network operator as their own starts. Every accepted visit had a fresh marker. The operator checked Safari's empty Private group before each private visit. No private tab was carried from one attempt to the next.

The BrowserStack Live menu reported that IP location was unavailable on the current plan. The operator left the network unchanged. [BrowserStack's location documentation](https://www.browserstack.com/docs/live/device-settings/change-location) describes a device restart when changing the simulated IP location. [Its SIM documentation](https://www.browserstack.com/docs/live/device-settings/sim) rules out mobile data in Live. Neither would verify a continuous Wi-Fi to cellular transition for this protocol.

## What these results mean

An exact comparison of the four groups cannot agree with the original visit when the display differs. The [previous V3 run](../v3-safari/results.md) also saw a display difference for normal starts on iPhone 16 with iOS 18.6. V3 separately measured reported dimensions and color depth. V4 cannot tell us which display component changed.

A repeated reading on the same phone says nothing about whether another phone has identical readings. The approved [12-phone challenge](../v4.md) requires independent inventory, a fixed pool of eight enrolled phones before any query, witnessed network changes and four genuinely unseen phones. These compatibility checks supply none of those population labels.

No cross-booking identification was attempted. Recognition accuracy, the false-link rate on unseen browsers and the changed-address conditions remain unmeasured. Keep recognition off.

## Read the evidence

Each booking in [visits.csv](visits.csv) has three scheduled positions. The start records availability. Each later row compares the new private visit with that booking's start using the [paired comparison](../../../ops/lab-codes/pair.sql). Timings are server acceptance gaps in seconds. The marker is the session-cookie check. The address and operator columns contain relations only. A blocked row has a planned mode and empty observation fields. Empty values never count as agreement.

Across the planned and additional checks, Cloudflare accepted 12 submissions with 48 available group readings. Each included the standard consent, skipped drawing and omitted display parts. The operator used the [one-use ticket procedure](../device-lab.md#run-one-visit), verified receipt and consent counts, checked the [release flags](protocol.md#check-the-release-flags) and removed only the tickets issued for the current booking.

All six BrowserStack sessions ended. All twelve issued tickets had zero remaining rows on their scoped checks. The final D1 check also returned zero tickets, redemptions, evidence, quality, consents, address tags and operator tags. Local one-use pages were cleared and closed. The dashboard can retain query history and Cloudflare can retain recovery copies after active rows are removed.

To reproduce the standalone offline page, run the following from the project root.

```sh
python3 -m ops.v4_safari > output/v4-safari.html
python3 -m unittest tests.test_v4_safari
```

The renderer checks the fixed release log and stops if a field or schedule changes unexpectedly. It is separate from the V4 study coordinator. Preserve deviations in the source log and review them before updating the renderer.
