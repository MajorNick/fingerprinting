# Supervise a two-visit display check

Use this check on a controlled device with consent on **each** visit. It
compares screen dimensions and color depth separately. It cannot establish
identity, browser mode, device continuity or a change of IP address. It makes
no recognition decision and sends nothing to the ordinary study intake.

Keep the phone on the same controlled network for both display visits.
Switching to cellular can make the local address unreachable. Run the
[network check](v3-network.md#review-a-future-supervised-sequence) separately
on a study origin that both connections can reach.

## Choose where to run it

From the project root with Node 24+ and the locked dependencies installed,
run `./start-study --display` or `node ops/display-check.mjs`. The default
serves one pair over HTTP on loopback. Both visits take place on that
computer. The [eight-setting V2 check](v2-diagnostics.md) stays on loopback.

For a phone on a controlled local network, use HTTPS. Set `LAB_IPV4` to
the operator computer’s private IPv4 address, and set `CERT_PEM` and
`KEY_PEM` to absolute paths to its certificate chain and matching private
key. The phone must already trust the certificate, which must cover that
address as an IP subject alternative name.

```sh
node ops/display-check.mjs --bind "$LAB_IPV4" --cert "$CERT_PEM" --key "$KEY_PEM"
```

The shortcut accepts the same three options after `--display`. Supply
all three together. The listener accepts one literal RFC 1918 address or
the IPv4 loopback address for a local TLS test. It chooses a temporary port.
Keep the files outside the project and restrict network access to the test
devices. Never publish, forward or tunnel the listener. If the phone shows
a certificate warning, stop. Leave browser protections and trust settings
unchanged. Use loopback if a trusted setup is unavailable.

## Complete one pair

1. Keep the terminal private. Open the printed **Participant** link in a
   fresh context on the test device. Pass the **Visit 1** code separately
   and privately. Keep codes out of links, logs and reports.
2. Let the tester decide. After **I agree and continue**, enter the code
   and select **Run check**. No setting is read until that code is authorized.
   Each visit has a three-second collection budget.
3. After **Check received**, the terminal supplies the **Visit 2** code.
   Open the same plain link in another fresh context. Another tab in the
   same session can share state. Follow the browser’s normal closure
   procedure if needed. Repeat consent and use the new code once. Finish
   both visits within **30 minutes of launch**. The operator’s computer
   sets the deadline. The phone uses elapsed time to stop reading settings.
4. On a decline, lost page, cancellation or interruption, press **Ctrl+C**
   in the terminal to discard any pending pair. Leaving the page stops
   local work. Closing a completed first page still allows the second visit.
   If the first page is open, **Withdraw pair** stops the pending comparison.
   **Pair ended** appears when the service confirms closure. If closure or
   withdrawal is unconfirmed, the tester can still try **Withdraw pair**.
   Stop the listener yourself and check that it has exited.

## Read the result

Only the operator’s terminal shows the finished comparison. Each row gives
availability on both visits and one outcome.

| Result | What it means |
| --- | --- |
| `same` | Both readings were available and agreed. The shorter screen side is compared first, so rotation alone preserves the dimensions. |
| `different` | Both readings were available and differed. |
| `unpaired` | At least one reading was unavailable. A blocked depth leaves working dimensions comparable. |

Unavailable readings retain their reason, such as blocked, absent,
unsupported, unstable, timeout or error. Keep incomplete attempts separate.
Do not substitute a retry for an unsuccessful check.

Raw settings stay on the device. A fresh pair key lets the browser send a
separate temporary tag per available setting. Treat those tags as linkable
within this pair. The service holds them in memory only and clears the pair
on completion, withdrawal, expiry or operator stop. It uses no marker,
browser storage, drawing or network labels. Close the contexts and clear
copied codes and terminal scrollback. Restart for a new pair.
