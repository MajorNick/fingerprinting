import { CodeCheckError, deviceLab, visit } from "./visit";
import type { Consent } from "./groups";

const choice = document.querySelector<HTMLElement>("#choice")!;
const canvas = document.querySelector<HTMLInputElement>("#canvas");
const parts = deviceLab ? document.querySelector<HTMLInputElement>("#parts")! : null;
const agree = document.querySelector<HTMLButtonElement>("#agree")!;
const decline = document.querySelector<HTMLButtonElement>("#decline")!;
const entry = document.querySelector<HTMLFormElement>("#entry")!;
const code = document.querySelector<HTMLInputElement>("#code")!;
const submit = document.querySelector<HTMLButtonElement>("#submit")!;
const status = document.querySelector<HTMLElement>("#status")!;
const result = document.querySelector<HTMLElement>("#result")!;
const heading = result.querySelector("h2")!;
const message = document.querySelector<HTMLElement>("#message")!;
const receipt = document.querySelector<HTMLOutputElement>("#receipt")!;
const proof = document.querySelector<HTMLDetailsElement>("#proof");
const noVisit = deviceLab
  ? "No measurements were taken. You can close this page."
  : "No study measurements were taken. You can close this page.";
let consent: Consent | undefined;
let pending: AbortController | undefined;

function clearVisit() {
  pending?.abort();
  pending = undefined;
  consent = undefined;
  if (canvas) canvas.checked = false;
  if (parts) parts.checked = false;
  code.value = "";
  status.textContent = "";
  receipt.value = "";
  receipt.hidden = true;
  if (proof) {
    proof.open = false;
    proof.hidden = true;
  }
}

function finish(title: string, explanation: string) {
  clearVisit();
  entry.hidden = choice.hidden = true;
  result.hidden = false;
  heading.textContent = title;
  message.textContent = explanation;
  heading.focus();
}

function start() {
  clearVisit();
  entry.hidden = result.hidden = true;
  choice.hidden = false;
  agree.disabled = decline.disabled = submit.disabled = code.disabled = false;
  if (canvas) canvas.disabled = false;
  if (parts) parts.disabled = false;
  message.removeAttribute("role");
}

agree.addEventListener("click", () => {
  if (choice.hidden) return;
  consent = { revision: "study-v1", accepted: true, canvas: canvas?.checked ?? false };
  if (deviceLab && parts) {
    parts.disabled = true;
    if (parts.checked) consent = { ...consent, displayParts: true };
    const length = parts.checked ? 64 : 32;
    code.pattern = `[a-f0-9]{${length}}`;
    code.title = `Use ${length} characters with digits and lowercase a–f.`;
    document.querySelector<HTMLElement>("#format")!.textContent = code.title;
  }
  choice.hidden = true;
  if (canvas) canvas.disabled = true;
  entry.hidden = false;
  code.focus();
});

decline.addEventListener("click", () => {
  finish("Visit declined", noVisit);
});

document.querySelector("#cancel")!.addEventListener("click", () => {
  finish("Visit cancelled", pending
    ? "The visit may already have arrived. Ask your operator to check and withdraw it."
    : noVisit);
});

if (deviceLab) {
  document.querySelector("#restart")!.addEventListener("click", () => {
    start();
    choice.querySelector("h2")!.focus();
  });
}

entry.addEventListener("submit", async event => {
  event.preventDefault();
  if (!consent || pending) return;
  const controller = pending = new AbortController();
  const input = code.value;
  code.value = "";
  submit.disabled = code.disabled = true;
  status.textContent = deviceLab
    ? "Checking your code before measuring and submitting…"
    : "Checking your browser and submitting this visit…";
  try {
    const response = await visit(input, consent, controller.signal);
    if (controller.signal.aborted) return;
    finish("Visit received", deviceLab
      ? "Show this receipt to the test operator. Use a different code for the next visit."
      : "Show this receipt to your study operator. Keep it in case you want to withdraw.");
    receipt.hidden = false;
    receipt.value = response.receipt;
    if (proof) proof.hidden = false;
  } catch (error) {
    if (controller.signal.aborted) return;
    message.setAttribute("role", "alert");
    if (deviceLab && error instanceof CodeCheckError) {
      finish(error.message, "No measurements were taken. Ask the test operator for a new one-use code.");
    } else {
      finish("Visit not confirmed", deviceLab
        ? "Ask the test operator to check whether your visit arrived before starting again."
        : "Ask your study operator to check whether your visit arrived.");
    }
  }
});

window.addEventListener("pagehide", clearVisit);
window.addEventListener("pageshow", event => { if (event.persisted) start(); });
start();
