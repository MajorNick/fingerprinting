# Fieldbook V4 deployment

28 December 2026 · [Live Safari visit](https://fieldbook-q7.nika-tchighladze.workers.dev/v4) · [Release checks](results.md) · [Supervised challenge](../v4.md)

Cloudflare reported version `0a9f60ba` ready at **100%** on `fieldbook-q7`. The release source is in commit `8e8ff97`. The previous V3 version is `e6bb4173`. The Worker uses the existing host, D1 schema, bindings and study key. The D1 console showed zero active tickets, submissions, observations, quality records, consents and both kinds of network tag before this run.

## What changed

The V4 page collects one consented visit. The operator uses the [local single-visit tool](../../../ops/lab-codes/index.html) to issue a new 32-character code for every attempt. The page checks the code before loading the measurement module. It uses the existing standard intake with drawing skipped and no display breakdown. The code is visually masked on Safari and the receipt is collapsed by default. Decline and cancel end a visit before measurement.

The V3 page at the site root still offers its optional measurements. The two pages share an intake. Operators must keep their studies separate and bind each ticket to the correct visit. Nothing on the public page assigns a device identity. The roster, operator tool, enrollment checks, comparison logic and reports stay offline.

## Verification

- Built the module twice and compared the bytes. The exact deployment artifact was 50,964 bytes with SHA-256 `7dd153efcaa7afe7b8343331efd7c0540ceb49bc133ed695f9ac984a5b07946f`. The Cloudflare editor content matched before deployment.
- Checked the served bytes in Orca. The routes `/`, `/v4`, `/v4/` and the three referenced assets returned 200 and matched the local builds. Each used `no-store` and restricted connections to the page origin. The routes `/operator`, `/v4/report` and `/v4/audit` returned 404. The Orca decline check loaded the entry page, entry script and styles only. A separate check with the default Python HTTP client returned 403, so this verification applies to the browsers tested.
- The deployment passed the type check, 139 unit and Worker tests, 86 Chromium browser tests and 377 Python tests. The browser suite covers decline, cancellation, incorrect code, successful single submission and clearing the collapsed receipt. The [real Safari results](results.md) are reported separately.
- With the offline results page included, the final suites passed 139 unit and Worker tests, 87 Chromium tests and 381 Python tests. Run the browser and Python suites sequentially. When they ran concurrently, two cleanup checks in one Python test failed. That test counts newly created rehearsal directories across all processes. The browser suite also creates them. The isolated check and full Python rerun passed, and no rehearsal directories remained.

| Served asset | SHA-256 |
| --- | --- |
| `/v4` and `/v4/` | `296fb0d5972b1d4311b8e46a81de9f968b0337717a8ea53e558e92b16e47ed1c` |
| `index-D_UzBdT8.js` | `5d505fb1676a78296ca2963682a9ff42d36cbb0fef535915a56f9e7495226133` |
| `index-BiStHjFN.css` | `68f039a6fd053481cb128e878497f303e496bce74480f49a7c312742d0074d54` |
| `measure-BnFMKF9e.js` | `6f511162d49c92773c6077cab9c2609ca6aa063ef89b0bdb926a1db1ad269550` |

Follow the [rebuild procedure](../device-lab.md#rebuild-locally) with the exact deployment host. If a rollback is needed, stop testing, finish scoped cleanup and restore the prior Worker version. Restoring Worker code does not remove D1 data.
