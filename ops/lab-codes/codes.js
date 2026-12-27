(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
  const actions = ["issue", "check", "statuses", "remove"];
  const groups = ["environment", "display", "hardware", "region", "canvas"];
  const warn = event => event.preventDefault();
  let code = "";
  if (location.protocol !== "file:" || window.top !== window.self) return;
  if (!globalThis.crypto?.subtle || !crypto.getRandomValues) {
    get("status").textContent = "Open this file in a browser with Web Crypto available.";
    return;
  }

  function checkSql(digest) {
    const available = groups.map((name, index) =>
      `COUNT(*) FILTER (WHERE json_extract(e.observation, '$.groups[${index}].status') = 'available') AS ${name}`);
    return `SELECT COUNT(t.digest) AS tickets, COUNT(r.receipt) AS redemptions,
  COUNT(e.receipt) AS evidence, COUNT(q.receipt) AS quality, COUNT(c.receipt) AS consents,
  ${available.join(",\n  ")}
FROM (SELECT '${digest}' AS digest) AS target
LEFT JOIN tickets t ON t.digest = target.digest
LEFT JOIN redemptions r ON r.digest = target.digest
LEFT JOIN evidence e ON e.receipt = r.receipt
LEFT JOIN quality q ON q.receipt = r.receipt
LEFT JOIN consents c ON c.receipt = r.receipt;`;
  }

  function statusSql(digest) {
    // The schema checks the group count but leaves status validation to the Worker.
    const fields = groups.map((name, index) =>
      `json_extract(e.observation, '$.groups[${index}].status') AS ${name}`);
    const allowed = groups.map(name => `${name} IN (SELECT status FROM allowed)`);
    return `WITH allowed(status) AS (
  VALUES ('available'), ('absent'), ('skipped'), ('unsupported'),
    ('unstable'), ('blocked'), ('timeout'), ('error')
), visit AS (
  SELECT ${fields.join(",\n    ")}
  FROM tickets t JOIN redemptions r USING (digest)
    JOIN evidence e USING (receipt) JOIN quality q USING (receipt)
    JOIN consents c USING (receipt)
  WHERE t.digest = '${digest}' AND c.revision = 'study-v1'
    AND (c.canvas = 1 OR json_extract(e.observation, '$.groups[4].status') = 'skipped')
)
SELECT ${groups.join(", ")} FROM visit
WHERE ${allowed.join("\n  AND ")};`;
  }

  get("new").disabled = false;
  get("status").textContent = "Nothing is saved by this page.";
  get("new").addEventListener("click", async () => {
    if (get("new").disabled) return;
    get("new").disabled = true;
    let value, digest;
    try {
      value = hex(crypto.getRandomValues(new Uint8Array(16)));
      const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
      digest = hex(new Uint8Array(hash));
    } catch {
      get("status").textContent = "Couldn’t generate a code securely. Try again.";
      get("new").disabled = false;
      return;
    }
    get("status").textContent = "Nothing is saved by this page.";
    const start = Math.floor(Date.now() / 1000);
    const end = start + 15 * 60;
    get("expires").textContent = new Date(end * 1000).toISOString().slice(0, 19).replace("T", " ") + " UTC";
    get("issue-sql").textContent = `INSERT INTO tickets (digest, valid_from, valid_until)
VALUES ('${digest}', ${start}, ${end});`;
    get("check-sql").textContent = checkSql(digest);
    get("statuses-sql").textContent = statusSql(digest);
    get("remove-sql").textContent = `DELETE FROM tickets WHERE digest = '${digest}';`;
    code = value;
    get("ready").hidden = true;
    get("ticket").hidden = false;
    window.addEventListener("beforeunload", warn);
    get("heading").focus();
  });

  function reveal(show) {
    get("code").textContent = show ? code : "";
    get("code").hidden = !show;
    get("reveal").textContent = show ? "Hide code" : "Reveal code";
    get("reveal").setAttribute("aria-expanded", String(show));
  }
  get("reveal").addEventListener("click", () => reveal(get("code").hidden));

  for (const action of actions) {
    get(action).addEventListener("click", async () => {
      const sql = get(action + "-sql");
      const text = sql.textContent;
      if (!text) return;
      reveal(false);
      for (const id of actions) get(id + "-status").textContent = "";
      try {
        await navigator.clipboard.writeText(text);
        if (text === sql.textContent) get(action + "-status").textContent = "SQL copied. Run it in D1.";
      } catch {
        if (text !== sql.textContent) return;
        get(action + "-preview").open = true;
        get(action + "-status").textContent = "Clipboard unavailable. Select and copy the SQL above.";
        sql.focus();
      }
    });
  }

  get("clear").addEventListener("click", () => {
    if (!window.confirm("Discard the code and removal SQL? This only clears the page. Verify zero rows in D1 first.")) return;
    window.removeEventListener("beforeunload", warn);
    code = "";
    reveal(false);
    get("diagnostics").open = false;
    for (const id of actions) {
      get(id + "-sql").textContent = "";
      get(id + "-status").textContent = "";
      get(id + "-preview").open = false;
    }
    get("expires").textContent = "";
    get("ticket").hidden = true;
    get("ready").hidden = false;
    get("new").disabled = false;
    get("new").focus();
  });
})();
