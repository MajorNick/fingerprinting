# Private pilot labels and removal

**Authorized, supervised field pilots only.** The temporary dashboard cannot
create a field wave. These commands run on an operator-controlled copy.
The [hosted device lab](device-lab.md) has a separate database and key. Keep
its compatibility visits out of field waves and enrollment counts.

## Establish ground truth

Assign a coordinator, blinded analyst and independent evaluator. Review the
[protocol](../research/field-protocol.md), contact and withdrawal details,
consent, retention and access controls. Verify a separate study host, Worker
and D1 queue, scoped secrets, logging and recording off, and requests confined
to the study origin. Test decline, receipt joins, authenticated transfer,
withdrawal and deletion on dummy data. **Stop intake on any failed check.**

Independently assign physical units to the [roster](../research/pilot-roster.csv).
A fictional inventory fragment looks like
`"P01": {"device_id":"demoD","profile_id":"demoP","household_id":"demoH"}`.
Supply one private JSON object with keys P01 through P60 and exactly those
three anonymous fields per slot. Use 1–64 ASCII letters, digits, hyphens or
underscores. Devices and profiles must be distinct. Preserve shared household
aliases and keep households together across later study splits. A receipt,
prediction, login or cloud session cannot establish identity.

## Operate one wave

Set `FIELDBOOK_HOME` to an absolute operator-owned 0700 directory on encrypted
storage outside the project. Set `FIELDBOOK_WAVE` to a new anonymous name.
Creation reads the inventory on private stdin. The flag attests to encryption.

```sh
python3 -m ops.roster --wave "$FIELDBOOK_WAVE" --create --encrypted-storage
```

1. Keep one authoritative `control.sqlite` with the original schedule,
   mappings and comparison key, separate from `intake.sqlite`. Each wave keeps
   its blank assignments even if the roster CSV changes. Protect the sibling
   `.NAME.retention.sqlite` guard independently of restored snapshots. Its
   closures and withdrawals must stay current.
2. Use `FieldStudy` from `ops.field` in one `with FieldStudy(name) as field`
   session. Privately hand off one code from `field.reveal(visit_id)` per
   visit. Suffix `-0` marks an anchor or sole unseen visit, `-1` and `-2`
   the returns. **All tickets expire 48 hours after wave provisioning.**
   Revealing a code does not extend its lifetime. Keep codes out of URLs and
   logs. Obtain fresh consent.
   A separately approved, authenticated transfer must populate the existing
   Worker-format copy while preserving its identity.
3. Use `field.sync()` or close the session and run the verification command
   below. It checks joins and committed readback before clearing intake.
   Compare the whole receipt and inspect the received visit in `field.snapshot()`.
   For `field.review(visit_id, checks)`, pass a dictionary with exactly the keys
   in that visit’s `required` array. Set each to `True` only after independent
   verification. Check `device`, installation and `profile`, native `mode`,
   `teardown` for private or marker-unavailable visits, and `newness` across
   all pools for U. Resolve the anchor first. Returns need trusted edge
   comparison and timing.
4. Use `field.mark(visit_id, reason)` for exceptions. A prior marker, swapped
   device or network mismatch is a deviation. Missing proof stays unverified.
   No-shows and declines are non-attempts. Only independently witnessed,
   consented failures can use `field.record_failure(visit_id, checks, proof)`
   while the code is pending. Verify every required check and always include
   `teardown=True`, even when a pending normal anchor omits it from `required`.
   Proof requires `attempted_at` (UTC epoch seconds), `revision` (`study-v1`),
   `canvas` (boolean) and `address_tag` (authenticated or null). Never guess
   a tag. A verified failed return stays unknown and a failed anchor stays empty.

```sh
python3 -m ops.transfer --wave "$FIELDBOOK_WAVE" --verify
```

Close operator sessions before commands. Reconcile all 140 positions and
confirm enrollment ended before every scored query. Freeze by day 37 and
score by day 42.

```sh
python3 -m ops.transfer --wave "$FIELDBOOK_WAVE" --verify --freeze
python3 -m study.cli pilot --config configs/pilot.json
```

The analyst sees only shuffled observations and random handles. Both exact
prediction maps become immutable before the evaluator opens separate labels
linking eligible returns to their originals. The CLI prints exploratory
aggregates only. Empty denominators have null rates. The conservative analysis
counts unresolved attempts as misses on returns and false links on U.
One process cannot enforce separate permissions or audit device and household
independence. No result can qualify.

## Withdraw and retire

For a verified P01 withdrawal, run
`python3 -m ops.erase --wave "$FIELDBOOK_WAVE" --slot P01 --verify`.
Confirm success and reconcile other copies. This invalidates both role files
and managed models. Freeze the remaining wave again before use. Only
`field.model_directory()` after freeze is managed for that generation.
The pilot saves no model.

Supervise `field.maintenance()` regularly and at deadlines, even after errors.
There is no unattended cleanup. Each receipt starts a separate 48-hour intake
deadline. Sync and verify promptly so intake clears before that deadline.
Reconcile expired, unsynced receipts as lost intake. Retire rows, keys and
mappings by day 45 from provisioning or earlier on withdrawal. Opening an
expired wave triggers retirement and refuses access. Preserve the guard.
Verify external copies and reapply withdrawals after any restore, including the
[D1 Free seven-day recovery window](https://developers.cloudflare.com/d1/platform/limits/).
Local removal cannot guarantee physical or provider-side erasure.
