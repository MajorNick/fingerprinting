import { collectDisplay, consent } from "./collect";

const choice = document.querySelector<HTMLElement>("#choice")!;
const agree = document.querySelector<HTMLButtonElement>("#agree")!;
const decline = document.querySelector<HTMLButtonElement>("#decline")!;
const entry = document.querySelector<HTMLFormElement>("#entry")!;
const code = document.querySelector<HTMLInputElement>("#code")!;
const run = document.querySelector<HTMLButtonElement>("#run")!;
const cancelButton = document.querySelector<HTMLButtonElement>("#cancel")!;
const status = document.querySelector<HTMLElement>("#status")!;
const result = document.querySelector<HTMLElement>("#result")!;
const heading = result.querySelector("h2")!;
const message = document.querySelector<HTMLElement>("#message")!;
const withdraw = document.querySelector<HTMLButtonElement>("#withdraw")!;

const token = /^[a-f0-9]{32}$/;
let agreed = false;
let pending: AbortController | undefined;
let watch: AbortController | undefined;
let permit = "";

function stopVisit() {
  pending?.abort();
  pending = undefined;
  agreed = false;
  code.value = status.textContent = "";
}

function clear() {
  stopVisit();
  watch?.abort();
  watch = undefined;
  permit = "";
  withdraw.hidden = true;
}

function present(title: string, details: string, error: boolean) {
  choice.hidden = entry.hidden = true;
  result.hidden = false;
  heading.textContent = title;
  message.textContent = details;
  if (error) result.setAttribute("role", "alert");
  else result.removeAttribute("role");
  heading.focus();
}

function show(title: string, details: string, error = false) {
  clear();
  present(title, details, error);
}

function unconfirmed(title: string, details: string) {
  // Stop collection, but keep the withdrawal permit and any outstanding watch.
  stopVisit();
  cancelButton.disabled = false;
  withdraw.hidden = !permit;
  present(title, details, true);
}

function start() {
  clear();
  choice.hidden = false;
  entry.hidden = result.hidden = true;
  agree.disabled = decline.disabled = run.disabled = cancelButton.disabled = code.disabled = false;
  result.removeAttribute("role");
}

function post(path: "/start" | "/active" | "/watch" | "/finish" | "/withdraw", body: object, signal: AbortSignal) {
  return fetch(path, {
    method: "POST", credentials: "omit", mode: "same-origin", redirect: "error",
    // WebKit sends a null Origin with no-referrer. Keep the origin but omit the path and query.
    referrerPolicy: "origin", cache: "no-store", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal,
  });
}

function interrupted() {
  unconfirmed("Check interrupted", "Ask the operator to stop the pair before trying again.");
}

function watchPair(deadline: number) {
  const { signal } = watch = new AbortController();
  const timer = setTimeout(() => {
    if (!signal.aborted) unconfirmed("Closure unconfirmed", "Ask the operator to confirm closure or stop the check.");
  }, Math.max(0, deadline - performance.now()));
  signal.addEventListener("abort", () => clearTimeout(timer), { once: true });
  void post("/watch", { permit }, signal).catch(() => null).then(response => {
    if (signal.aborted) return;
    clearTimeout(timer);
    if (response?.status === 204) show("Pair ended", "This pair is closed. You can close this page.");
    else interrupted();
  });
}

agree.onclick = () => {
  if (choice.hidden) return;
  agreed = true;
  choice.hidden = true;
  entry.hidden = false;
  code.focus();
};
decline.onclick = () => show("Check declined", "No settings were read. Tell your operator to stop the pair.");

entry.onsubmit = async event => {
  event.preventDefault();
  if (!agreed || pending || !token.test(code.value)) return;
  const { signal } = pending = new AbortController();
  code.disabled = run.disabled = true;
  status.textContent = "Verifying your code…";
  try {
    // Count the entire round trip against the server's remaining time, never the phone's wall clock.
    const requestedAt = performance.now();
    const request = post("/start", { code: code.value, consent }, signal);
    code.value = "";
    const response = await request;
    if (signal.aborted) return;
    if (response.status === 403) {
      show("Code unavailable", "No settings were read. Ask your operator for a fresh code and reload.", true);
      return;
    }
    if (response.status !== 200) throw Error();
    const grant = await response.json();
    signal.throwIfAborted();
    if (typeof grant.permit !== "string" || !token.test(grant.permit) || typeof grant.salt !== "string" ||
        !Number.isSafeInteger(grant.remainingMs) || grant.remainingMs <= 0 || grant.remainingMs > 1_800_000) throw Error();
    permit = grant.permit;
    const deadline = requestedAt + grant.remainingMs;
    watchPair(deadline);
    status.textContent = "Checking display settings…";
    const data = await collectDisplay(grant.salt, signal, {
      deadline,
      confirm: async () => {
        if ((await post("/active", { permit }, signal)).status !== 204) throw Error();
      },
    });
    signal.throwIfAborted();
    watch?.abort();
    const receipt = await post("/finish", { permit, ...data }, signal);
    if (receipt.status !== 200) throw Error();
    const { status: outcome } = await receipt.json();
    if (signal.aborted) return;
    if (outcome === "waiting") {
      show("Check received", "Use a fresh browser context for your next visit. Your operator has the new code.");
      permit = grant.permit;
      withdraw.hidden = false;
      watchPair(deadline);
    } else if (outcome === "complete") {
      show("Check received", "Your operator has the comparison. You can close this page.");
    } else throw Error();
  } catch {
    if (!signal.aborted) interrupted();
  }
};

async function stop(cancel: boolean) {
  if (cancelButton.disabled) return;
  if (!permit) {
    show("Check cancelled", pending ? "Ask the operator to stop this pair." : "No settings were read.");
    return;
  }
  const ticket = permit;
  clear();
  cancelButton.disabled = true;
  (cancel ? status : message).textContent = "Withdrawing the pair…";
  const { signal } = pending = new AbortController();
  const response = await post("/withdraw", { permit: ticket }, signal).catch(() => null);
  if (signal.aborted) return;
  if (response?.status === 204) show(cancel ? "Check cancelled" : "Pair withdrawn", "The operator’s computer cleared this pair.");
  else {
    permit = ticket;
    unconfirmed("Withdrawal unconfirmed", "Try withdrawing again or ask the operator to stop the check.");
  }
}

withdraw.onclick = () => stop(false);
cancelButton.onclick = () => stop(true);
window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", event => { if (event.persisted) start(); });
start();
