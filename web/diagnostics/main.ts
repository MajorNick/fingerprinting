import { collectComponents } from "./collect";

const choice = document.querySelector<HTMLElement>("#choice")!;
const agree = document.querySelector<HTMLButtonElement>("#agree")!;
const decline = document.querySelector<HTMLButtonElement>("#decline")!;
const entry = document.querySelector<HTMLFormElement>("#entry")!;
const code = document.querySelector<HTMLInputElement>("#code")!;
const run = document.querySelector<HTMLButtonElement>("#run")!;
const status = document.querySelector<HTMLElement>("#status")!;
const result = document.querySelector<HTMLElement>("#result")!;
const heading = result.querySelector("h2")!;
const message = document.querySelector<HTMLElement>("#message")!;
const withdraw = document.querySelector<HTMLButtonElement>("#withdraw")!;

let consent = false;
let pending: AbortController | undefined;
let watcher: AbortController | undefined;
let withdrawalPermit = "";

function clear() {
  pending?.abort();
  pending = undefined;
  watcher?.abort();
  watcher = undefined;
  consent = false;
  code.value = status.textContent = withdrawalPermit = "";
  withdraw.hidden = true;
}

function finish(title: string, explanation: string, error = false) {
  clear();
  choice.hidden = entry.hidden = true;
  result.hidden = false;
  heading.textContent = title;
  message.textContent = explanation;
  if (error) result.setAttribute("role", "alert");
  heading.focus();
}

function start() {
  clear();
  choice.hidden = false;
  entry.hidden = result.hidden = true;
  agree.disabled = decline.disabled = run.disabled = withdraw.disabled = code.disabled = false;
  result.removeAttribute("role");
}

function post(path: "/start" | "/active" | "/watch" | "/finish" | "/withdraw", body: object, signal: AbortSignal) {
  return fetch(path, {
    method: "POST", mode: "same-origin", credentials: "omit", redirect: "error",
    // WebKit sends a null Origin with no-referrer. Keep the origin but omit the path and query.
    cache: "no-store", referrerPolicy: "origin", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal,
  });
}

function watchPair(permit: string, expiresAt: number) {
  const { signal } = watcher = new AbortController();
  const ended = () => finish("Pair ended", "This pair is closed. You can close this page.");
  const timer = setTimeout(ended, expiresAt - Date.now());
  signal.addEventListener("abort", () => clearTimeout(timer), { once: true });
  void post("/watch", { permit }, signal).catch(() => null).then(response => {
    if (signal.aborted) return;
    if (response?.status === 204) ended();
    else finish("Check interrupted", "Ask the operator to stop this pair before trying again.", true);
  });
}

agree.onclick = () => {
  if (choice.hidden) return;
  consent = true;
  choice.hidden = true;
  entry.hidden = false;
  code.focus();
};
decline.onclick = () => finish("Check declined", "No settings were read. You can close this page.");
document.querySelector<HTMLButtonElement>("#cancel")!.onclick = () => {
  finish("Check cancelled", pending
    ? "Ask the operator to stop this pair. Your check may already have arrived."
    : "No settings were read. You can close this page.");
};

entry.onsubmit = async event => {
  event.preventDefault();
  if (!consent || pending || !/^[0-9a-f]{32}$/.test(code.value)) return;
  const { signal } = pending = new AbortController();
  const ticket = code.value;
  code.disabled = run.disabled = true;
  code.value = "";
  status.textContent = "Checking your code…";
  try {
    const grant = await post("/start", { code: ticket, consent: "components-v2" }, signal);
    if (signal.aborted) return;
    if (grant.status === 403) {
      finish("Code unavailable", "No settings were read. Ask the operator for a fresh code and reload the page.", true);
      return;
    }
    if (grant.status !== 200) throw Error();
    const { permit, salt, expiresAt } = await grant.json();
    if (typeof permit !== "string" || !/^[0-9a-f]{32}$/.test(permit) || typeof salt !== "string" ||
        !Number.isSafeInteger(expiresAt) || expiresAt <= Date.now()) throw Error();
    signal.throwIfAborted();
    watchPair(permit, expiresAt);
    status.textContent = "Checking settings on this computer…";
    const data = await collectComponents(salt, signal, {
      expiresAt,
      confirm: async () => {
        if ((await post("/active", { permit }, signal)).status !== 204) throw Error();
      },
    });
    signal.throwIfAborted();
    watcher?.abort();
    const receipt = await post("/finish", { permit, ...data }, signal);
    if (receipt.status === 410) {
      if (!signal.aborted) finish("Pair ended", "The check expired before the next visit.");
      return;
    }
    if (receipt.status !== 200) throw Error();
    const outcome = (await receipt.json()).status;
    if (signal.aborted) return;
    if (outcome === "waiting") {
      finish("Check received", "The operator has the next code. Use a fresh browser context for the next visit.");
      withdrawalPermit = permit;
      withdraw.hidden = false;
      watchPair(permit, expiresAt);
    } else if (outcome === "complete") {
      finish("Check received", "The operator has the comparison. The local check has ended.");
    } else throw Error();
  } catch {
    if (!signal.aborted) finish("Check interrupted", "Ask the operator to stop this pair before trying again.", true);
  }
};

withdraw.onclick = async () => {
  if (pending || !withdrawalPermit) return;
  watcher?.abort();
  withdraw.disabled = true;
  const { signal } = pending = new AbortController();
  const response = await post("/withdraw", { permit: withdrawalPermit }, signal).catch(() => null);
  if (signal.aborted) return;
  if (response?.status === 204) finish("Pair withdrawn", "The local check has stopped. Its pending codes were cleared.");
  else finish("Withdrawal unconfirmed", "Ask the operator to stop the local check.", true);
};

window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", event => { if (event.persisted) start(); });
start();
