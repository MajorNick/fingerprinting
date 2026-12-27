// The only source of saved state is the local operator. Codes and unchecked
// inputs live solely in the current view and never enter history or storage.
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const roles = { normal: "Normal anchor", private: "Private anchor", unseen: "Unseen device" };
const statuses = {
  pending: "Pending", received: "To review", checked: "Checked", unverified: "Unverified",
  deviation: "Deviation", no_show: "No-show", declined: "Declined", withdrawn: "Withdrawn",
  expired: "Expired", unusable: "Exception",
};
const reasons = {
  no_show: "No-show", declined: "Declined consent", unverified: "Could not verify the visit",
  interrupted: "Visit interrupted", device_mismatch: "Different physical device",
  profile_mismatch: "Different browser or profile", wrong_mode: "Wrong browsing mode",
  open_context: "Previous session still open", not_new: "Device already in a pool",
  deviation: "Other protocol deviation",
};
const explanations = {
  ...reasons,
  marker_present: "A previous session marker was present",
  marker_unverified: "The session marker was unavailable",
  network_unverified: "The network relationship could not be verified",
  network_mismatch: "The actual network differed from the plan",
  outside_window: "The visit fell outside the 5–30 minute return window",
  out_of_order: "The returns arrived out of order",
  missing_anchor: "There was no checked anchor for this return",
  lost_intake: "Intake expired before the receipt was synced",
  expired: "The one-use code expired",
};
const totals = {
  planned: "Planned", attempted: "Attempted", pending: "Pending", received: "To review",
  checked: "Checklist complete", unusable: "Exceptions", withdrawn: "Withdrawn", lost: "Lost at intake",
};
const open = v => v.status === "received" || v.status === "pending";
const platform = s => s.firefox_os ? s.platform + " · " + s.firefox_os : s.platform;
const stepName = (v, i) => v.kind === "return" ? "Return " + i : v.kind === "anchor" ? "Anchor" : "First visit";
const progress = v => Object.hasOwn(totals, v.status) ? v.status : "unusable";
let state;
let selected = 0;
let step = 0;
let request;
const current = () => state.slots[selected];
const visit = () => current().visits[step];

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function showCounts() {
  for (const counter of all("[data-count]")) counter.textContent = state.counts[counter.dataset.count];
  $("#lost").hidden = !state.counts.lost;
  $("#counts").replaceChildren();
  for (const [key, label] of Object.entries(totals)) {
    $("#counts").append(element("dt", label), element("dd", String(state.counts[key])));
  }
}

function showRoster() {
  const query = $("#search").value.trim().toLowerCase();
  const [browser, role, filter] = all("#filters select").map(select => select.value);
  const filters = [browser, role, filter].filter(Boolean).length;
  $("#filter-toggle span").textContent = filters ? "Filters (" + filters + ")" : "Filters";
  const list = $("#slots");
  const before = list.scrollTop;
  list.replaceChildren();
  state.slots.forEach((slot, index) => {
    const { visits } = slot;
    const search = [slot.slot, platform(slot), roles[slot.role]].join(" ").toLowerCase();
    // Receipts only match in full. Search locally and open that exact visit.
    const match = visits.findIndex(v => v.receipt === query);
    if ((!search.includes(query) && match < 0) || (browser && browser !== slot.platform) ||
        (role && role !== slot.role) || (filter && !visits.some(v => progress(v) === filter))) return;
    const status = ["received", "unusable", "pending", "checked", "withdrawn"]
      .find(status => visits.some(v => progress(v) === status));
    const row = element("li");
    const button = element("button");
    const identity = element("span", platform(slot), "platform");
    identity.append(element("small", roles[slot.role]));
    const badge = element("span", statuses[status], "badge");
    badge.dataset.status = status;
    button.append(element("strong", slot.slot), identity, badge);
    if (index === selected) button.setAttribute("aria-current", "true");
    button.onclick = () => {
      selected = index;
      const first = visits.findIndex(open);
      step = match >= 0 ? match : Math.max(first, 0);
      toggleRoster(false);
      render();
      $("#slot-title").focus();
    };
    row.append(button);
    list.append(row);
  });
  list.scrollTop = before;
  $("#empty").hidden = list.childElementCount > 0;
  $("#result-count").textContent = list.childElementCount;
}

function toggleRoster(visible) {
  $("#workspace").classList.toggle("show-roster", visible);
  $("#toggle-roster span").textContent = visible ? "Back to visit" : "Device roster";
  if (visible) $("#search").focus();
  else $("#slot-title").focus();
}

function selectStep(index) {
  step = index;
  render();
  $("#visit-title").focus();
}

function showTimeline() {
  const list = $("#timeline");
  list.replaceChildren();
  current().visits.forEach((v, index) => {
    const item = element("li");
    const button = element("button");
    const title = element("span", stepName(v, index), "step-name");
    title.append(element("small", statuses[v.status]));
    button.dataset.status = v.status;
    button.append(element("span", String(index + 1), "number"), title);
    if (index === step) button.setAttribute("aria-current", "step");
    button.onclick = () => selectStep(index);
    item.append(button);
    list.append(item);
  });
}

function hideCode() {
  $("#ticket output").textContent = "";
  $("#ticket").hidden = true;
  $("#copy-status").textContent = "";
  $("#reveal").hidden = false;
}

function showPending(v) {
  const local = "The roster shows planned devices. Both pages run only on this computer. ";
  let instruction = local + (v.mode === "normal"
    ? "Give the tester a one-use code for a normal visit."
    : "Share a one-use code and open the participant link in a fresh private window.");
  if (v.kind === "return") {
    instruction = local + "Close all private windows, then start a new private session on " +
      (v.network === "same" ? "the original" : "a different") + " network.";
  }
  if (v.kind === "unseen") {
    instruction = local + "Rehearse a first private visit with no prior enrollment in any pool.";
  }
  if (!v.can_reveal) {
    instruction = "Resolve the earlier pending visit before issuing this code.";
    const first = current().visits.findIndex(item => item.status === "pending");
    $("#next").textContent = "Go to " + stepName(current().visits[first], first).toLowerCase();
    $("#next").onclick = () => selectStep(first);
    $("#next").hidden = $("#outcome").hidden = false;
  }
  $("#instruction").textContent = instruction;
  $("#pending").hidden = !v.can_reveal;
}

function labels(v) {
  return {
    matched: "The full receipt matches the participant’s copy.",
    device: "I verified the assigned physical device.",
    profile: "I verified the browser installation and profile.",
    mode: "I observed " + v.mode + " mode in the browser itself.",
    teardown: "All previous private windows and tabs were closed before this visit.",
    newness: "I confirmed the device was absent from all study pools.",
  };
}

function showReview(v) {
  $("#review").hidden = false;
  $("#instruction").textContent = "Compare the full receipt with the participant’s copy. " +
    "It confirms delivery only. Verify the device and browser separately.";
  $("#marker").textContent = {
    fresh: "No previous session marker found. Check the session independently.",
    present: "Previous marker found. This will be recorded as a deviation.",
    unverified: "Session marker unavailable. Verify teardown independently.",
  }[v.freshness];
  const wait = v.kind === "return" && current().visits.findIndex(open) === 0;
  $("#resolve").hidden = !wait;
  $("#checklist").hidden = wait;
  if (wait) {
    $("#instruction").textContent = "The anchor needs a decision first. This return receipt will stay here.";
    $("#resolve").textContent = "Review anchor first";
    return;
  }
  const text = labels(v);
  for (const name of ["matched", ...v.required]) {
    const label = element("label");
    const checkbox = element("input");
    checkbox.type = "checkbox";
    checkbox.name = name;
    checkbox.required = true;
    label.append(checkbox, element("span", text[name]));
    $("#checks").append(label);
  }
  $("#save").disabled = true;
}

function showOutcome(v) {
  $("#outcome").hidden = false;
  const done = v.status === "checked";
  $("#visit-title").textContent = current().withdrawn ? "Slot withdrawn" :
    done ? "Checklist complete" : statuses[v.status];
  const detail = v.reason ? explanations[v.reason] + ". " : "";
  $("#instruction").textContent = current().withdrawn
    ? "All visits, receipts and unused codes for this slot have been removed."
    : detail + (done ? "This is a local checklist only. It does not approve a field result." :
      "This visit is closed and cannot be repeated.");
  const text = labels(v);
  for (const name of Object.keys(v.checks)) $("#saved-checks").append(element("li", text[name]));
  const next = current().visits.findIndex(open);
  $("#next").hidden = next === -1;
  if (next >= 0) {
    $("#next").textContent = "Go to " + stepName(current().visits[next], next).toLowerCase();
    $("#next").onclick = () => selectStep(next);
  }
}

function showException(v) {
  const select = $("#reason");
  const marker = v.freshness === "present";
  $("#exception p").textContent = marker
    ? "The prior marker establishes a deviation. If identity or another check is uncertain, save the deviation without any checklist answers."
    : "Close this visit if it didn’t happen or you cannot verify it. This ends the attempt and retires its code.";
  $("#mark").textContent = marker ? "Save deviation" : "Save exception";
  $("#mark").disabled = !marker;
  select.closest("label").hidden = marker;
  if (marker) {
    select.replaceChildren(new Option("Previous session marker", "deviation"));
    return;
  }
  select.replaceChildren(new Option("Select a reason", ""));
  for (const [key, label] of Object.entries(reasons)) {
    if ((key === "declined" || key === "no_show") && v.status !== "pending") continue;
    if (key === "not_new" && v.kind !== "unseen") continue;
    select.add(new Option(label, key));
  }
}

function render() {
  const slot = current();
  const v = visit();
  showCounts();
  showRoster();
  showTimeline();
  hideCode();
  $("#device-icon").setAttribute("href", /iOS|Android/.test(slot.platform) ? "#phone" : "#desktop");
  $("#slot-title").textContent = slot.slot + " · " + platform(slot);
  $("#slot-role").textContent = roles[slot.role] + (slot.role === "unseen" ? " · 1 visit" : " · 3 visits");
  $("#withdraw-open").hidden = slot.withdrawn;
  $("#status").textContent = statuses[v.status];
  $("#status").dataset.status = v.status;
  $("#visit-title").textContent = v.kind === "return" ? "Private return · " + v.network + " network" :
    v.kind === "unseen" ? "First private visit" : "Anchor visit";
  $("#pending").hidden = $("#review").hidden = $("#outcome").hidden = true;
  $(".receipt").hidden = !v.receipt;
  $("#receipt").textContent = v.receipt || "";
  $("#checks").replaceChildren();
  $("#saved-checks").replaceChildren();
  $("#exception").open = false;
  $("#exception").hidden = !open(v) || (v.status === "pending" && !v.can_reveal) ||
    (v.kind === "return" && v.status === "received" && open(slot.visits[0]));
  $("#guidance").hidden = slot.withdrawn;
  $("#window").textContent = v.kind === "unseen"
    ? "Check that the device is new to every pool. A receipt alone cannot establish this."
    : "Schedule both returns 5–30 minutes after the anchor. Network changes stay unverified in a local rehearsal.";
  if (v.status === "pending") showPending(v);
  else if (v.status === "received") showReview(v);
  else showOutcome(v);
  if (open(v)) showException(v);
  $("#workspace").hidden = false;
}

async function perform(action, data = {}) {
  if (request) return;
  const controller = request = new AbortController();
  $("#alert").textContent = $("#notice").textContent = "";
  $("#workspace").inert = true;
  $("#summary-open").disabled = true;
  for (const button of all(".sync")) button.disabled = true;
  hideCode();
  try {
    const response = await fetch("/api/" + action, {
      method: "POST", credentials: "omit", cache: "no-store", mode: "same-origin",
      referrerPolicy: "origin", redirect: "error", signal: controller.signal,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
    });
    if (!response.ok) throw Error();
    const result = await response.json();
    if (controller.signal.aborted) return;
    state = result.state;
    $("#participant").href = result.participant;
    if (action === "withdraw" || action === "state") $("#search").value = "";
    if (action === "state") {
      const platforms = [...new Set(state.slots.map(slot => slot.platform))];
      $("#browser").replaceChildren(new Option("All browsers", ""), ...platforms.map(p => new Option(p, p)));
    }
    render();
    if (action === "reveal") {
      $("#ticket output").textContent = result.code;
      $("#ticket").hidden = false;
      $("#reveal").hidden = true;
      $("#instruction").textContent = "Share this code for this visit only. After submission, select Sync visits to check the receipt.";
    }
    if (action === "sync") $("#notice").textContent = "Visits synced. " + state.counts.received + " awaiting review.";
  } catch {
    if (controller.signal.aborted) return;
    $("#alert").textContent = action === "state"
      ? "Could not load visits. Check the local server, then reload this page to resume the same rehearsal."
      : "Action not confirmed. Check the local server, then sync visits and review the selection.";
    $("#alert").scrollIntoView({ block: "nearest" });
    return;
  } finally {
    if (request === controller) {
      request = undefined;
      $("#workspace").inert = false;
      $("#summary-open").disabled = !state;
      for (const button of all(".sync")) button.disabled = false;
    }
  }
  if (action === "reveal") $("#copy").focus();
  else if (!["state", "sync"].includes(action)) $("#visit-title").focus();
}

$("#search").oninput = showRoster;
$("#filters").onchange = showRoster;
$("#filter-toggle").onclick = () => {
  $("#filters").hidden = !$("#filters").hidden;
  $("#filter-toggle").setAttribute("aria-expanded", String(!$("#filters").hidden));
};
$("#reset").onclick = () => {
  for (const input of all("#filters select, #search")) input.value = "";
  showRoster();
};
$("#toggle-roster").onclick = () => toggleRoster(!$("#workspace").classList.contains("show-roster"));
$("#summary-open").onclick = () => $("#summary").showModal();
$("#summary-close").onclick = () => $("#summary").close();
for (const button of all(".sync")) button.onclick = () => perform(state ? "sync" : "state");
$("#reveal").onclick = () => perform("reveal", { visit: visit().id });
$("#hide").onclick = () => {
  hideCode();
  $("#reveal").focus();
};
$("#copy").onclick = async () => {
  const output = $("#ticket output");
  try {
    await navigator.clipboard.writeText(output.textContent);
    $("#copy-status").textContent = "Code copied. Clear your clipboard after use.";
  } catch {
    getSelection().selectAllChildren(output);
    $("#copy-status").textContent = "Copy the selected code manually.";
  }
};
$("#resolve").onclick = () => selectStep(0);
$("#checklist").onchange = () => { $("#save").disabled = !$("#checklist").checkValidity(); };
$("#checklist").onsubmit = event => {
  event.preventDefault();
  const v = visit();
  const inputs = event.currentTarget.elements;
  const checks = Object.fromEntries(v.required.map(name => [name, inputs[name].checked]));
  perform("review", { visit: v.id, receipt: v.receipt, matched: inputs.matched.checked, checks });
};
$("#reason").onchange = () => { $("#mark").disabled = !$("#reason").value; };
$("#exception form").onsubmit = event => {
  event.preventDefault();
  perform("mark", { visit: visit().id, receipt: visit().receipt, reason: $("#reason").value });
};
$("#withdraw-open").onclick = () => {
  const slot = current();
  $("#withdraw-title").textContent = "Withdraw " + slot.slot + "?";
  $("#withdraw-message").textContent = "This permanently removes every visit, receipt and unused code for " +
    slot.slot + " (" + platform(slot) + "). You cannot undo this action.";
  $("#withdraw").showModal();
};
$("#cancel").onclick = () => $("#withdraw").close();
$("#confirm").onclick = () => {
  $("#withdraw").close();
  perform("withdraw", { slot: current().slot, confirm: true });
};

window.addEventListener("pagehide", () => {
  request?.abort();
  request = state = undefined;
  $("#search").value = "";
  hideCode();
  $("#receipt").textContent = "";
  $("#checks").replaceChildren();
  $("#workspace").hidden = true;
  for (const dialog of all("dialog")) dialog.close();
});
window.addEventListener("pageshow", event => { if (event.persisted) perform("state"); });
perform("state");
