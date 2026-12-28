# Safari V3 release check

28 December 2026 · [Six planned allocations](schedule.csv) · [Device lab](https://fieldbook-q7.nika-tchighladze.workers.dev/) · [V2 baseline](../v2-mobile/results.md)

## Question and scope

When Safari's display group differs, did the reported screen dimensions change, did the color depth change, or were the components unavailable? Reuse the two readings already used for display. Keep the browser's privacy settings unchanged. Repeat both V2 iPhone configurations and include a more recent iOS version. For each, start one allocation in normal Safari and one in private Safari. Keep these checks separate from all earlier sessions, the field study and the offline models. No visitor lookup or shared device labels.

Use sequential BrowserStack Live bookings on real iPhones through Orca. Confirm the model, OS and native browser before entering a code. If the chosen device is unavailable, document the reason before measurement and prefer a substitute on the same OS. If setup fails before submission, log the attempt separately. Retain every submitted result, including failures, delays and unexpected markers. Never replace a submitted failure. An allocation indicates continuity only while the session is uninterrupted. Another booking can reuse the same phone.

## Operator procedure

Follow [the supervised test rules](../device-lab.md) including withdrawal, approved HTTPS origin, no recording, no clipboard sharing, no personal accounts and no browser setting changes. In this wave, use the [V3 operator page](../../../ops/lab-codes/v3.html) from disk on the trusted computer. Keep that tab open through removal. Never send a code to chat, a URL or the SQL console. The local two-visit diagnostic uses incompatible codes.

1. Confirm the lab tables are empty. When the start page is ready, prepare one booking. Run the issue SQL once in the Cloudflare D1 console for `fieldbook-q7-intake`. Run the comparison SQL and verify all three issued flags and no accepted visits. All three tickets expire together 15 minutes after insertion. For this hosted check, every elapsed interval must therefore be under 900 seconds. Allow for setup time before the start.
2. Confirm the starting mode. For every private visit close all private tabs, observe the empty state, then open a fresh native private context. Check the full HTTPS origin, notice and choices. Obtain consent on each visit, separately select **Compare display parts** and **Include a canvas drawing**, agree and enter that step's code in the form. A decline or cancellation stops the test. Remove the booking immediately if withdrawal is requested.
3. Confirm acceptance in D1. Check the marker at start and after each return. A previously present or unverified marker is a deviation. Report fresh starts separately when needed. The marker alone cannot verify a fresh private context. Never use a marker, operator label or edge tag as an input to recognition.
4. Compare each fresh private return with the **original start** at 300–1,800 seconds by the Worker's clock. The second return must follow the first. Require `in_window`, a confirmed uninterrupted session and verified native closure for a scheduled comparison. Keep exceptions visible. Record R1 as primary and R2 as a repeat. Never add these denominators together as independent cases.
5. Preserve only fixed flags and elapsed time. Record uninterrupted allocation separately in the session log. Confirm the accepted visit counts with the active tables. End the Live session and run the scoped removal SQL even for short or unused bookings. Verify all three issued and accepted flags and all five active table counts are zero, including address and operator tag counts. Clear the operator page. Stop before the next booking if cleanup is uncertain. Active deletion does not erase D1 recovery history.

## Evidence

Only the three tickets generated together can be compared for display parts. Each has a fresh random first half and shares a random second half within that booking. The phone derives a one-use ticket and separate keyed comparisons for the sorted width and height pair and for color depth. The full code and key stay out of the requests. The Worker rekeys each reading by group. No new table, operator route or participant enrollment. Do not send the extended observations to the five-group export.

The check returns delivery flags, elapsed seconds, current age, timing, marker, observed address and operator relations, and seven reading columns. Step 0 shows availability. The two comparison rows show same, diff, a missing status or unpaired. Missing comparisons count against complete agreement. Compare all five original groups, four without drawing, and three without display or drawing. Show the component split separately. Count the three device pairs by starting mode and order. Agreement within a booking does not estimate identification accuracy or errors among unfamiliar browsers.

Leave the network unchanged. Classify the edge address and network operator as same, different or unverified against the start. A spontaneous difference cannot establish a controlled handoff. Never substitute a different device or a later booking as proof of a changed address for this phone. A condition with no observations is unmeasured.

## Managed-device contingency

Recorded after S03 and before S06. The real iPhone 17 on iOS 26.5 accepted its normal start. When the operator selected New Private Tab, Safari displayed **Private Browsing Unavailable** and attributed the restriction to an app or device management. Both planned returns remain missing. Apple documents the [Safari private browsing restriction](https://support.apple.com/guide/deployment/review-device-management-restrictions-dep739685973/web). This observation applies to the allocated device. No general restriction on all iPhones or all iOS 26 installations can be inferred.

Try the planned iPhone 17 private start in S06. If it is also unavailable before visiting the study, check one other catalog model on iOS 26, preferring iPhone 17 Pro. Keep settings intact. When both are restricted, retain S06 with no study visits and no tickets. Never substitute a normal visit for a private one. Record the availability checks separately from delivered comparisons.

If iOS 26 cannot be tested in both modes, add two separate exploratory bookings on the same public iPhone 15 configuration with iOS 17. Test normal first (E01), then private (E02). Follow the same 300-second minimum, verification, failure and deletion procedures. The additional checks fill the intervening OS version between iOS 16 and iOS 18. Keep the original six-case denominator and the two exploratory cases separate. Do not infer an OS effect from different models.
