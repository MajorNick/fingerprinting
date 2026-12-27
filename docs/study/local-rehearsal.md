# Run a local Fieldbook rehearsal

Use artificial visits on one trusted Linux computer. The roster shows planned
scenarios. Selecting iOS Safari, for example, does not turn this browser into
an iPhone or verify a device. No rehearsal is a field enrollment or a score.

## Start and stop

- Use Python 3.12+, Node 24+ and a private user session with Linux tmpfs
  mounted at `/dev/shm`. On a fresh checkout install the locked packages once
  with `npm ci`. The prepared workspace already has them.
- From the project root, run `./start-study`. It builds the participant assets
  locally and prints two separate `http://127.0.0.1` links with temporary ports.
  Startup does not install packages or contact a remote study.
- Open **Operator** in a private workspace. Open **Participant** on this same
  computer, using a separate clean test profile for simulated visits.
  Keep the operator page out of view of the tester. Any local process or user
  with access to this computer may reach the console. Never forward either
  port, publish the links or use this setup with real participants.
- Keep the terminal running. **Ctrl+C** or SIGTERM stops both pages and clears
  the rehearsal stores. Closing the browser alone leaves the study running.
  Close test profiles and clear any copied codes. Starting again creates a
  blank roster with new codes.

## Supervise a visit

- Choose one of the 60 slots in **Device roster**. Search by slot or browser.
  **Filters** narrows the roster by platform, role and the status of any
  visit. The 140 scheduled visits start pending.
- **Reveal code** shows one code for the selected pending visit. Copy it
  privately. Open the plain participant page and let the tester choose
  whether to agree. Each visit requires a new choice. For a private visit,
  first close all private contexts, then open the participant link in a new
  native private window. The link cannot select the mode for you.
- After submission, use **Sync visits**. Compare the entire receipt with the
  tester’s copy. It establishes delivery only. Check the physical device,
  installation, profile and browser mode independently. Verify teardown
  when requested. For an unseen device, confirm absence from every pool.
  Save a checklist only when every statement is true.
- Review the anchor before either return. A return already received stays
  available while you review its anchor. Use the ordered visits to inspect
  each planned network condition. Both returns are due **5–30 minutes**
  after the anchor. Loopback cannot verify the network relationship.
  A mistimed return or prior session marker is a deviation. A checked
  checklist can never establish a successful recognition result.
- Choose **Record an exception** for missing proof, wrong mode, interrupted
  collection, a decline or a no-show. A decision closes that visit. Keep
  failed attempts in the roster. If a request fails, sync and inspect the
  selected visit before trying again. Reloading reads the saved decisions
  and clears any displayed code and unsaved checks.
- For withdrawal, find the slot by its ID or paste the complete receipt into
  roster search. Match the visit, choose **Withdraw slot** and confirm.
  This removes every linked visit and unused code for that slot. Check for
  **Slot withdrawn** and verify the changed totals in **All counts**.

## Limits

- The dashboard only shows scheduling, receipts, independent checks and
  disposition. No measurements or answers are sent to a scorer. Share only
  the aggregate counts. Attempted visits and lost intake overlap other counts.
- Unsynced intake expires within 48 hours of receipt. Unused codes expire
  48 hours after startup. The supervisor checks expiry every 30 seconds,
  even with no browser open. Verified transfers clear intake earlier.
  Local records end on withdrawal, clean shutdown or the day-45 limit.
- After a crash or forced kill, identify this run’s
  `/dev/shm/fieldbook-coordinator-<random>` and `/dev/shm/fieldbook-<random>`
  by comparing the pre-launch directory list, owner, permissions and exact
  start time. Confirm the launcher, Node bridge and workerd have stopped and
  check each exact directory with `lsof +D <path>` for open files. Remove
  only closed directories proven to belong to this run by exact absolute
  path, never with a wildcard, then recheck the paths and listeners.
- This rehearsal has no remote backups or recovery service. Follow the
  [field protocol](../research/field-protocol.md) before a separate real study.
