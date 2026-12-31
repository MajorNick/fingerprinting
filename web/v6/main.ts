import { InvalidCode, visit, WrongNotice } from "./collect";
import { removeMarker, StorageStop } from "./preflight";
import { hex32, stores, type Consent } from "./types";

const el = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const input = (id: string) => el<HTMLInputElement>(id);
const button = (id: string) => el<HTMLButtonElement>(id);
const profile = el<HTMLSelectElement>("profile");
const build = document.querySelector<HTMLMetaElement>('meta[name="release"]')!.content;
el("stamp").textContent = "Release " + build.slice(0, 12);
let active: AbortController | undefined;
let checksStarted = false;
let sending = false;
let owned = false;
let choice: Consent | undefined;

function show(id: string, focus = true) {
  for (const name of ["choice", "entry", "result"]) el(name).hidden = name !== id;
  if (focus) el(id).querySelector("h2")!.focus();
}

function reset(android = true) {
  active?.abort();
  active = choice = undefined;
  owned = sending = checksStarted = false;
  profile.value = android ? "android" : "safari";
  el("option").hidden = !android;
  for (const id of ["basic", "optional", "own"]) input(id).checked = false;
  input("code").value = "";
  input("own").disabled = input("code").disabled = false;
  el("removed").textContent = el("message").textContent = "";
  el("notice").textContent = el("receipt").textContent = el("progress").textContent = "";
  el<HTMLDetailsElement>("proof").open = false;
  el("proof").hidden = el("limited").hidden = el("removal").hidden = true;
  button("continue").disabled = button("cleanup").disabled = true;
  button("submit").hidden = false;
  show("choice", false);
}

function finish(title: string, text: string) {
  active?.abort();
  active = choice = undefined;
  input("code").value = "";
  el("result").querySelector("h2")!.textContent = title;
  el("message").textContent = text;
  el("removal").hidden = !owned;
  show("result");
}

function uncertain() {
  finish("Delivery uncertain", "Stop and ask the operator to check the ledger. Do not submit again. To withdraw, tell them now.");
}

function storageMessage({reason, checks}: StorageStop) {
  const names = {cookies:"cookies", local:"local storage", session:"session storage",
    indexedDB:"IndexedDB", cache:"Cache Storage", serviceWorker:"service workers"};
  const affected = (state: "unavailable" | "unexpected") =>
    stores.filter(name => checks[name] === state).map(name => names[name]).join(", ");
  const unexpected = affected("unexpected");
  const unavailable = affected("unavailable");
  return (reason === "marker" ? "We could not verify the study marker in cookies. " : "")
    + (unexpected ? `We found unexpected data in ${unexpected}. ` : "")
    + (unavailable ? `Checks for ${unavailable} were unavailable. ` : "")
    + "Tell the operator. Do not clear storage or repeat this visit.";
}

function confirmLimited(signal: AbortSignal): Promise<boolean> {
  el("limited").hidden = false;
  button("confirm").focus();
  return new Promise(resolve => {
    function done(yes: boolean) {
      el("limited").hidden = true;
      button("confirm").onclick = null;
      signal.removeEventListener("abort", cancel);
      resolve(yes);
    }
    const cancel = () => done(false);
    signal.addEventListener("abort", cancel, {once:true});
    button("confirm").onclick = () => done(true);
  });
}

reset();
window.addEventListener("pageshow", () => reset());
window.addEventListener("pagehide", () => reset());
profile.onchange = () => reset(profile.value === "android");
input("basic").onchange = () => { button("continue").disabled = !input("basic").checked; };
button("continue").onclick = () => {
  if (!input("basic").checked || active) return;
  choice = {revision:"study-v6", accepted:true, androidMajor:profile.value === "android" && input("optional").checked};
  show("entry");
  input("code").focus();
};
button("decline").onclick = () => finish("Visit declined", "No study checks or submission were made.");
button("cancel").onclick = () => {
  if (sending) uncertain();
  else finish("Visit cancelled", "No visit was submitted. Tell the operator you cancelled "
    + (checksStarted ? "after" : "before") + " storage checks began.");
};

el("entry").onsubmit = async event => {
  event.preventDefault();
  const ticket = input("code").value;
  if (!choice || active || !hex32.test(ticket)) return;
  const request = active = new AbortController();
  const {signal} = request;
  input("code").value = "";
  input("code").disabled = button("submit").hidden = true;
  el("progress").textContent = "Checking code…";
  button("cancel").focus();
  try {
    const result = await visit(ticket, choice, {
      build, android:profile.value === "android", signal,
      confirmLimited:() => confirmLimited(signal),
      onChecks:() => { checksStarted = true; el("progress").textContent = "Checking storage…"; },
      onMarker:() => { owned = true; el("progress").textContent = "Taking readings…"; },
      onSending:() => { sending = true; el("progress").textContent = "Sending once…"; },
    });
    if (active !== request) return;
    el("receipt").textContent = result.receipt;
    el("proof").hidden = false;
    const note = result.limited ? "Limited visibility. " : "";
    finish("Visit received", note + (result.unavailable ? "Some requested readings were unavailable. " : "")
      + "This receipt confirms delivery only. Show it to the operator. Do not repeat this visit. "
      + "Keep the marker until the operator finishes the checks.");
  } catch (error) {
    if (active !== request) return;
    if (sending) return uncertain();
    // Ticket expiry aborts measurement separately from the participant's cancel signal.
    const timedOut = owned && !signal.aborted && error instanceof DOMException && error.name === "AbortError";
    if (error instanceof WrongNotice) {
      reset(error.android);
      el("notice").textContent = "This code needs the browser shown below. Check the notice and choose again.";
      show("choice");
    } else if (error instanceof StorageStop) {
      finish("Storage check stopped", storageMessage(error));
    } else if (checksStarted && (error instanceof InvalidCode || timedOut)) {
      finish("Visit stopped", "The code expired after storage checks began. No visit was submitted. "
        + "Tell the operator. Do not repeat this visit.");
    } else if (error instanceof InvalidCode) {
      finish("Code not confirmed", "Storage checks did not begin. The code may be invalid, expired, already used "
        + "or for another release. Ask the operator to check.");
    } else {
      finish("Visit stopped", "No delivery was confirmed. Reconcile with the operator before continuing.");
    }
  }
};

input("own").onchange = () => { button("cleanup").disabled = !owned || !input("own").checked; };
button("cleanup").onclick = () => {
  const removed = removeMarker(owned && input("own").checked);
  el("removed").textContent = removed ? "Study marker removed." : "Removal unverified. Tell the operator.";
  owned = false;
  button("cleanup").disabled = input("own").disabled = true;
};
