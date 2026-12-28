(() => {
  "use strict";
  if (location.protocol !== "file:" || window.top !== window.self) return;
  const get = id => document.getElementById(id);
  if (!globalThis.crypto?.subtle || !crypto.getRandomValues) {
    get("status").textContent = "This browser needs Web Crypto to issue codes.";
    return;
  }
  const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
  const random = () => hex(crypto.getRandomValues(new Uint8Array(16)));
  const sha = async s => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))));
  const digest = async code => sha((await sha("fieldbook:lab-v3:" + code)).slice(0, 32));
  const indices = [0, 1, 2];
  const actions = ["issue", "check", "remove"];
  const warn = event => event.preventDefault();
  let codes = [];
  let shown = -1;
  let timer;

  // Construct the entire query together. Comparisons across separate bookings
  // would be meaningless because each has a new display key.
  function checkSql(digests) {
    const paths = ["groups[0]", "groups[1]", "groups[2]", "groups[3]", "groups[4]",
      "displayParts.resolution", "displayParts.depth"];
    const names = ["environment", "display", "hardware", "region", "drawing", "resolution", "depth"];
    const edge = tag => `CASE WHEN a.${tag} IS NULL OR b.${tag} IS NULL OR b.ts<=a.ts OR a.accepted*b.accepted=0 THEN 'unverified'
      WHEN a.${tag}=b.${tag} THEN 'same' ELSE 'diff' END`;
    return `WITH planned(step,digest) AS (VALUES ${digests.map((d,i) => `(${i},'${d}')`).join(",")}),
visits AS (
  SELECT step,t.digest IS NOT NULL AS issued,
    (r.receipt IS NOT NULL AND e.receipt IS NOT NULL AND q.receipt IS NOT NULL
      AND c.receipt IS NOT NULL AND c.revision='study-v1') AS accepted,
    q.received_at AS ts,q.freshness AS marker,q.address_tag,q.operator_tag,c.canvas,e.observation AS obs
  FROM planned p LEFT JOIN tickets t USING(digest) LEFT JOIN redemptions r USING(digest)
    LEFT JOIN evidence e ON e.receipt=r.receipt LEFT JOIN quality q ON q.receipt=r.receipt
    LEFT JOIN consents c ON c.receipt=r.receipt
), paths(idx,path) AS (VALUES ${paths.map((p,i) => `(${i},'$.${p}')`).join(",")}),
parts AS (
  SELECT b.step,b.issued,b.accepted,b.marker,b.ts-a.ts AS elapsed_s,unixepoch()-a.ts AS age_s,
    CASE WHEN b.accepted=0 THEN 'missing' WHEN b.step=0 THEN 'start'
      WHEN a.accepted=0 THEN 'no_start' WHEN b.ts<=a.ts THEN 'reversed'
      WHEN b.step=2 AND r1.accepted=0 THEN 'prior_missing'
      WHEN r1.ts>=r2.ts THEN 'out_of_order'
      WHEN b.ts-a.ts<300 THEN 'early' WHEN b.ts-a.ts>1800 THEN 'late'
      ELSE 'in_window' END AS timing,
    ${edge("address_tag")} AS edge,${edge("operator_tag")} AS net,idx,
    json_extract(a.obs,path||'.status') AS start_status,json_extract(b.obs,path||'.status') AS status,
    json_extract(a.obs,path||'.token') AS first_value,json_extract(b.obs,path||'.token') AS next_value,
    a.accepted AND b.ts>a.ts AND (idx<>4 OR (a.canvas AND b.canvas)) AS paired
  FROM visits a CROSS JOIN visits b CROSS JOIN paths
    JOIN visits r1 ON r1.step=1 JOIN visits r2 ON r2.step=2 WHERE a.step=0
), flags AS (
  SELECT *,CASE
    WHEN accepted=0 THEN 'missing'
    WHEN status IS NULL OR status NOT IN ('available','absent','blocked','unsupported','unstable','timeout','error','skipped') THEN 'unpaired'
    WHEN step=0 OR status<>'available' THEN status
    WHEN paired IS NOT 1 OR start_status IS NOT 'available' OR first_value IS NULL OR next_value IS NULL THEN 'unpaired'
    WHEN first_value=next_value THEN 'same' ELSE 'diff' END AS flag
  FROM parts
)
SELECT step,issued,accepted,elapsed_s,age_s,timing,marker,edge,net,
  ${names.map((name,i) => `MAX(flag) FILTER (WHERE idx=${i}) AS ${name}`).join(",\n  ")}
FROM flags GROUP BY step,issued,accepted,elapsed_s,age_s,timing,marker,edge,net ORDER BY step;`;
  }

  function hide() {
    clearTimeout(timer);
    if (shown !== -1) get("reveal-" + shown).setAttribute("aria-expanded", "false");
    get("code").textContent = "";
    get("code").hidden = true;
    shown = -1;
  }
  document.addEventListener("visibilitychange", hide);
  window.addEventListener("blur", hide);
  for (const i of indices) {
    get("reveal-" + i).addEventListener("click", () => {
      const toggle = shown === i;
      hide();
      if (toggle || !codes[i]) return;
      shown = i;
      get("code").textContent = codes[i];
      get("code").hidden = false;
      get("reveal-" + i).setAttribute("aria-expanded", "true");
      timer = setTimeout(hide, 30000);
    });
  }

  get("new").disabled = false;
  get("status").textContent = "Only the operator can see these codes.";
  get("new").addEventListener("click", async () => {
    if (get("new").disabled) return;
    get("new").disabled = true;
    try {
      const key = random();
      const batch = indices.map(() => random() + key);
      if (new Set(batch).size !== batch.length) throw new Error("Duplicate code");
      const hashes = await Promise.all(batch.map(digest));
      const sql = {
        issue: `INSERT INTO tickets(digest,valid_from,valid_until) VALUES ${hashes.map(h => `('${h}',unixepoch(),unixepoch()+900)`).join(",")};`,
        check: checkSql(hashes),
        remove: `DELETE FROM tickets WHERE digest IN (${hashes.map(h => `'${h}'`).join(",")});`,
      };
      for (const id of actions) get(id + "-sql").textContent = sql[id];
      codes = batch;
    } catch {
      get("status").textContent = "Code generation failed. Try again.";
      get("new").disabled = false;
      return;
    }
    window.addEventListener("beforeunload", warn);
    get("ready").hidden = true;
    get("ticket").hidden = false;
    get("verified").checked = false;
    get("clear").disabled = true;
    get("heading").focus();
  });
  get("verified").addEventListener("change", () => {
    hide();
    get("clear").disabled = !get("verified").checked;
  });
  get("clear").addEventListener("click", () => {
    if (!get("verified").checked) return;
    window.removeEventListener("beforeunload", warn);
    hide();
    codes = [];
    for (const id of actions) get(id + "-sql").textContent = "";
    for (const el of document.querySelectorAll("details")) el.open = false;
    get("verified").checked = false;
    get("clear").disabled = true;
    get("ticket").hidden = true;
    get("ready").hidden = false;
    get("new").disabled = false;
    get("new").focus();
  });
})();
