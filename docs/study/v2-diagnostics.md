# Run a local two-visit component check

Use two supervised test visits on one trusted computer. Keep the terminal
private and the service on loopback. Do not forward the port, use real
participant records or add codes to links, logs or reports.

## Launch one pair

From the project root, run `./start-study --diagnostics`. The launcher
checks for Node 24+, Python 3.12+ and the installed dependencies. On a fresh
checkout, install the locked dependencies once with `npm ci`. To run the
same check directly with Node, use `node ops/diagnostics.mjs`.

Keep the terminal open. It prints a **Participant** link on `127.0.0.1` and
the first one-use code. Both visits must finish within **30 minutes of
launch**. The second code does not extend the deadline.

## Supervise both visits

1. Open the plain link in a fresh browser profile. Give the tester only
   the **Visit 1** code, privately and separately from the link. Let them
   choose whether to agree. After agreeing, they enter the code and select
   **Run check**.
2. Wait for **Check received** and the **Visit 2** code in the terminal.
   The first page can stay open for **Withdraw pair**. Open the same link
   in a separate clean browser profile for the second visit. If using a
   private session, close all previous private windows first. Another tab
   in an existing session shares its browser context.
3. Pass the **Visit 2** code privately only for this visit. Obtain a new
   choice before running the check. Each code works once.

## Stop or restart

On a decline, cancellation, interruption or lost page, **press Ctrl+C**
in the terminal to discard the pending pair. Closing a page alone leaves
the service running. The first page's **Withdraw pair** also stops the
pending pair. If withdrawal is unconfirmed, stop the service yourself.

Completion, withdrawal and expiry stop the service and clear its in-memory
pair data. Close the test contexts and clear copied codes and terminal
scrollback. For another pair, rerun `./start-study --diagnostics` and use
the new link and fresh codes. Start again with visit one.

Only a completed pair produces a comparison. The terminal shows collection
stages and per-setting availability. Read `same` and `different` as results
for that setting alone. An `unpaired` result means at least one visit lacked
a usable reading. These flags cannot establish identity or browser mode.
