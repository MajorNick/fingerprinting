# Android 15 · Separate cookie-only control

30 December 2026 UTC · [Original method and stopping rule](protocol.md) · [Independent order for this run](android15.csv)

**Reason for a separate run.** BrowserStack Live on the Google Pixel 10 explicitly marked DevTools unavailable for Android 16 Chrome. The [original Android 16 schedule](schedule.csv) is held before any cookie measurement. No Android 15 result can fill a missing Android 16 row. Setup checks found the standard DevTools control enabled for both the Google Pixel 9 and Samsung Galaxy S25 on Android 15. The Pixel 9 console connected to Fieldbook. The setup bookings ended without any control reads or writes.

Use the identical method, new constant and stopping rule from the original protocol. Change only the release and the two catalog models. Both models were in the previous [Android panel](../android-collisions/visits.csv). One had a pre-existing study marker and the other had a fresh start. This control uses a different cookie name to avoid mistaking that earlier state for an effect of the new test. Use the static stylesheet as a document, never the submission form. Verify its exact HTTPS URL and content type in each console action. The preflight asset matched the local build and returned no Set-Cookie header.

Use one initial seed and up to four consecutive boundaries, returning to the catalog through Stop Session each time. On an unexpected marker, stop without reseeding. An inconclusive control also stops the run. Count all unattempted positions explicitly. These are configuration transitions within one Live tab. This provides no independent physical-device labels or population estimate.
