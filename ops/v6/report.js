"use strict";
const byId = id => document.getElementById(id);
const data = JSON.parse(byId("source").textContent);
const entries = Object.entries;
const panelNames = { android:"Android Chrome", "safari-normal":"Safari · normal start", "safari-private":"Safari · private start" };
const labels = { full:"All planned starts", remove_own:"Remove own start", chronological:"Earlier starts only",
  enrollment_removal:"Enrollment removal", withheld:"Withheld models", "30–299":"30–299 seconds",
  "300–600":"300–600 seconds", unbanded:"Unbanded returns" };
const scenarios = {
  "android/complete":"Android · Stable split", "android/hidden-harm":"Android · Hidden harm",
  "android/three-symbol":"Android · Three invented symbols", "android/reduced-gallery":"Android · Reduced gallery",
  "android/retained-errors":"Android · Shared errors",
  "android/missing-rival":"Android · Missing rival", "android/interrupted":"Android · Interruption",
  "android/unstable":"Android · Unstable split", "android/all-tied":"Android · All tied",
  "safari-normal/display-drift":"Safari normal · Display drift", "safari-private/all-tied":"Safari private · All tied",
};
const stepNames = {S:"Start", R:"Reload", P:"Private return", H:"Withheld"};
const words = text => String(text).replaceAll("_", " ");
const caps = text => words(text).replace(/^./, ch => ch.toUpperCase());
const list = items => items.length ? items.join(", ") : "—";
const tally = counts => list(entries(counts).map(([k,n]) => words(k)+" "+n));
const rate = n => n == null ? "—" : (100*n).toFixed(1)+"%";
const fraction = (a,b) => a+"/"+b;
const stage = value => value == null ? "Unknown" : value ? "Yes" : "No";
const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const fill = (id, html) => { byId(id).innerHTML = html; };
const options = (id, names) => byId(id).replaceChildren(...entries(names).map(([v,title]) => new Option(title,v)));
const stats = pairs => '<div class="stats">'+pairs.map(([n,title]) =>
  '<div><b>'+esc(n)+'</b>'+esc(title)+'</div>').join("")+'</div>';
const table = (label, headings, rows, id="") => '<div class="scroll" role="region" tabindex="0" aria-label="'+esc(label)+'">'+
  '<table'+(id?' id="'+esc(id)+'"':"")+' aria-label="'+esc(label)+'"><thead><tr>'+
  headings.map(h => '<th scope="col">'+esc(h)+'</th>').join("")+'</tr></thead><tbody>'+
  rows.map(row => '<tr><th scope="row">'+esc(row[0])+'</th>'+row.slice(1).map(v=>'<td>'+esc(v)+'</td>').join("")+"</tr>").join("")+
  "</tbody></table></div>";
const details = (label,html) => "<details><summary>"+esc(label)+"</summary>"+html+"</details>";
const note = text => '<p class="muted">'+esc(text)+'</p>';
const outcome = value => value.startsWith("B") ? "wrong" : value;
const removalText = value => value.startsWith("B") ? "wrong → "+value : words(value);
function strip(name, row) {
  const marks = entries(row.removals).map(([slot,value]) => '<span class="tile '+outcome(value)+
    '" title="'+slot+" · "+removalText(value)+'"></span>').join("");
  return '<div class="strip"><div><strong>'+name+'</strong><small>'+row.wrong+' wrong · '+row.tie+' tied · '+
    row.no_match+' no match</small></div><div class="tiles" aria-hidden="true">'+marks+'</div></div>';
}

function historical() {
  const {android:a, safari:s} = data.history;
  const {full:f, catalog_counterfactual:c, anchors:t, anchor_counterfactual:h} = a;
  const {wrong_avoided:avoided, new_wrong:added} = a.transitions;
  fill("removal", '<div class="box"><div class="chart-head"><h3>After removing each matching start</h3>'+
    '<div class="legend"><span><i class="tile wrong"></i>Wrong</span><span><i class="tile tie"></i>Tie</span>'+
    '<span><i class="tile"></i>No match</span></div></div>'+
    note("Each square is one search, ordered B01–B30. The query is the saved start and the remaining 29 models are its rivals.")+
    strip("Four groups", f)+strip("Ideal catalog split", c)+
    '<div class="split"><div><strong>'+avoided.length+' wrong links avoided</strong>'+
    '<p>The four two-model ties would separate. Removing one member would leave no equal candidate.</p></div>'+
    '<div><strong class="harm">'+added.length+' new wrong links</strong>'+
    '<p>The four-way tie would shrink. Removing B26 would select B29 and removing B29 would select B26.</p></div></div>'+
    details("Inspect all 30 paired searches",table("Original enrollment removal versus ideal split",
      ["Query","Four groups","Ideal catalog split","Change"],Object.keys(f.removals).map(k=>
        [k,removalText(f.removals[k]),removalText(c.removals[k]),avoided.includes(k)?"Wrong avoided":
          added.includes(k)?"New wrong":f.removals[k]!==c.removals[k]?"Tie to no match":"Unchanged"])))+'</div>');
  fill("historical-enrollment", table("Android historical enrollment ceilings",
    ["Pool and rule","Classes","Equal / all pairs","Perfect-repeat ceiling","Wrong¹","Tied¹","No match¹"],
    [["All 30 · four groups",f],["All 30 · ideal catalog",c],["Selected 15 · four groups",t],["Selected 15 · ideal catalog",h]]
      .map(([title,r])=>[title,r.classes,fraction(r.equal_pairs,r.pairs),r.ceiling.join("/"),r.wrong,r.tie,r.no_match]))+
    note("¹ Enrollment removal only. The original 30 have 18 singletons, four pairs and one class of four. The counterfactual uses listed versions. New scores can use only a consented browser reading.")+
    details("See the ten collision pairs and group counts",
      table("Historical collisions",["First","Second","Equal after ideal catalog split"],
        f.collisions.map(([a,b])=>[a,b,c.collisions.some(([x,y])=>a===x&&b===y)?"Yes":"No"]))+
      table("Historical group counts",["Group","Distinct","Equal pairs","Sole difference","Equal without group","Singletons without group"],
        entries(a.groups).map(([k,v])=>[k,v.distinct_values,fraction(v.equal_pairs,v.pairs),v.only_difference,
          v.without_group_pairs,v.without_group_singletons]))+
      note("Only whole-key equality and released group totals survive. They cannot reconstruct component readings or genuine returns.")));
  const rows = [["Normal · retrospective",s.normal.full],["Normal · chronological",s.normal.chronological],
    ["Normal · prior-marker pair excluded",s.normal.clean_chronological],
    ["Private · retrospective",s.private.full],["Private · chronological",s.private.chronological]];
  fill("historical-safari",table("Recount of Safari two-start comparisons",
    ["Start and scope","Queries","Own agrees","Correct","Wrong","Tie","No match","Rival alone","Same flags"],
    rows.map(([title,v])=>[title,v.n,v.repeat,v.correct,v.wrong,v.tie,v.no_match,v.other_alone,fraction(v.identical_flags,v.n)]))+
    note("Same flags means the four agreement indicators were identical for both candidates. The prior-marker exclusion uses the normal chronological subset. Rival alone counts links after removing the genuine start.")+
    '<div class="callout">All '+(s.normal.full.address_leaks+s.private.full.address_leaks)+
    ' retrospective queries shared an edge address with their own start and differed from the rival. Using it would reveal the booking setup. V6 uses no address feature.</div>'+
    note("Differences from V5 four-group totals · Normal "+tally(s.normal.discrepancies)+
         " · Private "+tally(s.private.discrepancies)+". A dash means none."));
}

function planned(panel) {
  return data.supervised[panel].schedule.flatMap(r=>Array.from(r.visits,step=>({
    id:r.slot+"-"+step, r, step, mode:"SR".includes(step)?r.start:"private",
  })));
}
function supervised() {
  const panel=byId("panel").value, step=byId("step").value;
  const all=planned(panel), filtered=all.filter(v=>step==="all"||v.step===step);
  fill("plan",'<p role="status">'+(filtered.length ? "Showing "+filtered.length+" of "+all.length+" positions." :
    "No planned visits match this filter.")+"</p>"+
    table("Planned positions",["ID","Order","Configuration","Listed OS","Fold / pair","Visit","Mode","Status"],
      filtered.map(({id,r,step,mode})=>[id,r.order,r.model,r.system+" "+r.major,r.fold||r.pair,
        stepNames[step],mode,data.supervised[panel].status]),"planned"));
}
function interpretations(r) {
  const c=r.coverage, d=r.decision;
  const metrics=[[fraction(c.issued,c.planned),"Issued positions"],[c.attempted,"Known attempts"],
    [c.attempts_unknown,"Attempt unknown"],[c.eligible,"Eligible visits"],[c.comparable,"Complete C4"]];
  if (d) metrics.push([c.enhanced_comparable,"Complete C4M"]);
  metrics.push([c.excluded,"Excluded"],[c.unresolved,"Unresolved"]);
  const general = '<div class="box"><p class="tag">Synthetic · '+panelNames[r.panel]+'</p><p>'+esc(r.description)+
    '</p>'+stats(metrics)+note("Missing C4 readings "+c.missing+(d?" · Missing C4M readings "+c.enhanced_missing:"")+
      " · Limited visibility "+c.limited+" · "+tally(c.dispositions))+
    '<p><strong>Baseline '+(r.baseline_complete?"complete":"incomplete")+'</strong> · Panel '+
    (r.complete?"complete":"incomplete")+' · <code>'+r.recommendation+'</code></p>';
  if (!d) return general+
    "<p>C4 requires all four groups. C3 drops display to explain what changes. Neither sensitivity analysis nor a tie justifies a new rule.</p></div>";
  const scopes = ["full","remove_own","withheld"];
  const alerts = scopes.map(k=>{
    const {c4,new_wrong,wrong_avoided,both_wrong,residual_wrong} = d.wrong_counts[k];
    const n = r.views[k].methods.C4.planned;
    return [labels[k],fraction(c4,n),new_wrong,wrong_avoided,both_wrong,fraction(residual_wrong,n)];
  });
  const errors = scopes.filter(k=>d.wrong_counts[k].residual_wrong||d.wrong_counts[k].c4);
  const links = errors.length ? table("Wrong links by visit",["Primary search","New with C4M","Avoided","All wrong with C4M"],
    errors.map(k=>[labels[k],list(d.new_wrong[k]),list(r.views[k].changes["C4-C4M"].wrong_avoided),
      list(d.residual_wrong[k])])) : "";
  const incomplete = !r.views.full.methods.C4M.complete_gallery;
  return general+'<h3>Illustrated decision · <code>'+d.illustration+"</code></h3>"+
    (incomplete ? '<p class="callout">Some starts were missing or unreadable. Pair counts and gains include reduced-gallery diagnostics.</p>' : "")+
    "<p>"+r.pairs.both_unique+" of "+r.pairs.planned+" historical pairs split, repeat and give two correct choices "+
    (incomplete?"among readable starts. ":"against all 15 starts. ")+
    "Net change in correct returns "+(d.net_correct>0?"+":"")+d.net_correct+".</p>"+
    note("Blocking reasons — "+(d.reasons.map(words).join(", ")||"none")+" · Correct selections lost — "+(d.lost_correct.join(", ")||"none"))+
    table("Feature checks",["Primary search","C4 wrong","New wrong","Avoided","Wrong with both","C4M wrong"],alerts)+
    note("Wrong choices use all planned queries. C4M totals include both new and repeated errors. A replication decision only calls for another experiment.")+
    links+note("C4 requires all four groups. C4M also requires an available, matching major. A matching rival with a missing major forces abstention.")+"</div>";
}

function fitInfo(fold) {
  const description="FS4 is an exploratory comparison. It trains on the other ten anchors and their private returns. "+
    "Each of nine different-model comparisons per query has weight 1/9 before smoothing. Count agreement and disagreement separately. "+
    "At least three fitted groups per rival, a complete pool, a unique best ratio of 3 or more and a lead ratio of 2 or more are required.";
  return "<h3>Training support · "+fold.training+" of 10</h3>"+note(description)+
    (fold.available ? table("Unweighted FS4 training counts",["Group","Same agree","Same differ","Other agree","Other differ"],
      entries(fold.support).map(([k,v])=>[caps(k),...v.same,...v.different])) : "<p>Training fold unavailable.</p>");
}
function comparisonCard([name, result], absent) {
  const {planned, comparable, comparisons:{complete,reduced}} = result;
  const width = count => planned ? 100*count/planned : 0;
  const outcomes = part => part.queries ?
    "<small>"+part.correct+" correct · "+part.wrong+" wrong · "+part.unknown+" abstained</small>" : "";
  return '<article aria-label="'+esc(name)+' comparison coverage"><h3>'+esc(name)+'</h3>'+
    '<p>'+fraction(comparable,planned)+' comparable queries</p>'+
    '<div class="coverage-track" aria-hidden="true"><span style="width:'+width(complete.queries)+'%"></span>'+
    '<span style="width:'+width(reduced.queries)+'%"></span></div>'+
    '<p><strong>'+fraction(complete.queries,planned)+' complete</strong>'+outcomes(complete)+'</p>'+
    '<p>'+(absent ? "Full-set wrong links "+(complete.queries?fraction(complete.wrong,complete.queries):"—") :
      "Full-set accuracy "+rate(complete.accuracy))+'</p>'+
    '<p><strong class="reduced">'+fraction(reduced.queries,planned)+' reduced</strong>'+outcomes(reduced)+'</p></article>';
}

function replay() {
  const r=data.examples[byId("scenario").value], name=byId("scope").value;
  const view=r.views[name]||r.bands[name];
  if (!view) {
    fill("replay",'<p class="callout" role="status">No queries. This replay is unavailable for the selected panel. Choose another replay to compare searches.</p>'+
      table("Unavailable replay",["Visit","Pool"],[],"case-table"));
    return;
  }
  const methods=entries(view.methods);
  const absent=name==="remove_own"||name==="enrollment_removal"||name.endsWith("withheld")||name.endsWith("_rival");
  const keys=planned(r.panel).map(p=>p.id).filter(id=>id in view.methods.C4.cases);
  const guidelines = {
    full:"Private returns use the planned set of starts. Later bookings may supply rivals.",
    remove_own:"Search each private return after removing its own start. Any selection is wrong.",
    enrollment_removal:"Search the enrollment itself after removing its own start. These are start-only comparisons.",
    chronological:"Only starts accepted strictly before each private return qualify. A one-candidate search says little about discrimination.",
    withheld:"Private-only probes use earlier frozen starts. They supply no independent evidence of a new device.",
  };
  const help=guidelines[name]||(r.bands[name]?
    "A subset of private returns with the same planned rivals. Unbanded includes missing or out-of-window returns.":
    name.startsWith("fold")?"Five held-out starts. Compare all three rules on the same queries. Training folds overlap.":
    name.endsWith("rival")?"Search only the paired rival. Every selection is wrong.":
    name.endsWith("chronological")?"The second booking’s private return can use both earlier starts.":"Search each return against both starts in this pair.");
  const caseText = (v) => (v.selected ? v.outcome+" → "+v.selected : v.outcome+" · "+words(v.reason))+
    " ("+v.readable+" readable)"+(!v.pool_resolved ? " · time unresolved" :
      v.comparison==="reduced" ? " · reduced" : "");
  let html=note(help)+(keys.length?'<div class="comparisons">'+methods.map(m=>comparisonCard(m,absent)).join("")+'</div>'+
    note("Green marks comparable queries with every intended reference readable. Stripes mark reduced-gallery diagnostics. The rest could not be compared. "+
      (absent?"The original is absent. Every selection is a wrong link. ":"Full-set accuracy uses only complete comparisons. ")+
      "A dash means no denominator."):"")+
    '<h3>All planned searches</h3>'+note("Totals include reduced galleries. An attempt begins with consented storage checks or measurement.")+
    table("Search results",["Rule","Planned","Issued","Tried","Attempt unknown","Eligible","Correct","Wrong","Unknown","Excluded"],
      methods.map(([m,v])=>[m,v.planned,v.issued,v.attempted,v.attempts_unknown,v.eligible,v.correct,v.wrong,v.unknown,v.excluded]))+
    table("Reasons for unknown outcomes",["Rule","Unknown by reason","Missing","Unresolved"],
      methods.map(([m,v])=>[m,tally(v.reasons),v.missing,v.unresolved]))+
    details("Compare rates and coverage",table("Search rates",["Rule","Correct","Wrong","Unknown","Wrong / selected",
      "Selected / tried","Selected / comparable","Query coverage"],methods.map(([m,v])=>[m,...[v.correct_rate,
        v.wrong_rate,v.unknown_rate,v.wrong_per_selected,v.selected_per_attempt,v.selected_per_comparable,v.coverage].map(rate)]))+
      note("Correct, wrong and unknown use all eligible queries. Query coverage uses all planned queries. A dash indicates an unknown or empty denominator."))+
    '<h3>Individual searches</h3>'+note("Each pool shows present versus intended starts. Exact rules count complete reference keys. FS4 counts rivals with at least three jointly fitted groups for the query.")+
    (!keys.length?"<p>No queries match this replay.</p>":"")+
    table("Per-query outcomes",["Visit","Present / intended",...methods.map(([m])=>m)],keys.map(id=>{
      const q=view.methods.C4.cases[id];
      return [id,fraction(q.actual,q.intended),...methods.map(([,v])=>caseText(v.cases[id]))];
    }),"case-table");
  const changeRows=entries(view.changes).flatMap(([pair,v])=>Object.keys(v.counts).map(key=>
    [pair,caps(key),v.counts[key],list(v[key])]));
  html+='<h3>Paired changes</h3>'+note("Each row compares the same queries. A new wrong link was previously correct or unknown. A changed wrong link selects a different rival.")+
    table("Paired changes by query",["Methods","Transition","Count","Visits"],changeRows,"change-table")+
    details("Show every transition count",table("Transition counts",["Methods","From and to","Queries"],
      entries(view.changes).flatMap(([pair,v])=>entries(v.matrix).map(([name,n])=>[pair,name,n]))));
  if(name.startsWith("fold_")) html+=fitInfo(r.folds[name.split("_")[1]]);
  fill("replay",html);
}

function pairInfo(r) {
  if (r.pairs) {
    const p=r.pairs;
    const pool=r.views.full.methods.C4M.complete_gallery?"all 15 starts":"the reduced gallery";
    return "<h2>Ten historical collisions</h2>"+
      note(p.reproduced+" reproduced · "+p.assessable+" assessable · "+p.both_unique+" split and repeated with both uniquely correct against "+pool+".")+
      table("Pair classifications",["Pair","Classification","Both uniquely correct after split"],
        entries(p.items).map(([k,v])=>[k,words(v.category),v.category==="split_and_repeated"?v.both_unique?"Yes":"No":"—"]),"pair-table")+
      table("All seven classifications",["Classification","All historical pairs","Assessable collisions"],
        entries(p.counts).map(([k,n])=>[caps(k),fraction(n,p.planned),k in p.assessable_counts&&p.assessable?
          fraction(p.assessable_counts[k],p.assessable):"—"]))+
      "<h3>Former singletons</h3>"+table("Retrospective controls",["Slot","C4","C4M"],
        entries(r.former_singletons).map(([s,v])=>[s,...[v.C4,v.C4M].map(c=>c.outcome+" · "+words(c.reason)+
          (c.comparison==="reduced"?" · reduced":""))]))+
      note("New baseline collisions — "+list(r.new_collisions.map(pair=>pair.join("/"))));
  }
  const rows=entries(r.differences).flatMap(([q,others])=>entries(others).map(([ref,fields])=>{
    const names=value=>list(Object.keys(r.availability).filter(k=>fields[k]===value));
    return [q,ref,ref===q.split("-")[0]?"Own":"Rival",names("different"),names("unavailable")];
  }));
  return "<h2>Safari component differences</h2>"+note("Every private return against all six starts. A dash means no component with that status.")+
    table("Full-gallery Safari differences",["Return","Start","Role","Changed","Unavailable"],rows,"differences");
}

function evidence(r) {
  const s=r.stability, components=Object.keys(r.availability);
  const indicators=[...components,"environment","display","hardware","region","C4",...(r.pairs?["C4M"]:[])];
  const rows=indicators.flatMap(k=>["R","P"].map(step=>{
    const v=s[step][k];
    return [caps(k),"S → "+step,v.same,v.different,v.unavailable,rate(v.same_planned),rate(v.same_comparable)];
  }));
  const split=["environment","display","hardware","region"].flatMap((k,i)=>["R","P"].map(step=>{
    const v=s[step][k];
    return [caps(k),"S → "+step,componentsForGroup[i],v.first_only,v.second_only,v.both];
  }));
  return "<h2>Enrollment</h2>"+note("Singletons are shown over planned starts. Counts describe enrollment only. An incomplete class cannot establish a perfect-repeat ceiling.")+
    table("Enrollment classes",["Rule","Complete","Classes","Singletons","Ambiguous","Largest","Equal pairs","Comparable pairs","Planned pairs"],
      entries(r.enrollment).map(([m,v])=>[m,fraction(v.complete,v.planned),v.classes,fraction(v.singletons,v.planned),
        v.ambiguous,v.largest,v.equal_pairs,v.comparable_pairs,v.planned_pairs]))+pairInfo(r)+
    "<h2>What stayed the same</h2>"+note("S is the start, R the same-tab reload and P the fresh private return. Missing components count as unavailable. Groups count once.")+
    table("Within-booking stability",["Component or key","Visits","Same","Different","Unavailable","Same / planned","Same / comparable"],rows)+
    "<h3>Which part changed</h3>"+table("Component splits",["Group","Visits","First / second","First only","Second only","Both"],split)+
    table("Component availability",["Component","All positions by status"],entries(r.availability).map(([k,v])=>[k,tally(v)]))+
    "<h2>Every planned position</h2>"+note("Simulated only. Time bands cover elapsed seconds from the start to the private return.")+
    table("Synthetic dispositions",["Visit","Issued","Attempted","Disposition","Phase","Visibility","Band","Version option","Missing fields"],
      planned(r.panel).map(({id})=>{
        const v=r.positions[id], missing={...v.missing};
        if(!r.pairs) delete missing.androidMajor;
        return [id,stage(v.issued),stage(v.attempted),words(v.status),words(v.phase||"—"),v.visibility||"—",v.band||"—",words(v.option),
          list(entries(missing).map(([k,v])=>k+" · "+v))];
      }),"sim-positions");
}
const componentsForGroup=["platform / vendor","resolution / depth","touch / processors","languages / timezone"];
function synthetic() {
  const result=data.examples[byId("scenario").value];
  const names=["full","chronological","remove_own","enrollment_removal",
    ...Object.keys(result.views).filter(k=>k.startsWith("pair")||k.startsWith("fold")||k==="withheld"),
    "30–299","300–600","unbanded"];
  const previous=byId("scope").value;
  options("scope",Object.fromEntries(names.map(n=>[n,labels[n]||caps(n)])));
  if (previous && !names.includes(previous)) {
    const absent = new Option((labels[previous]||caps(previous))+" · unavailable",previous);
    absent.disabled=true;
    byId("scope").add(absent);
  }
  if(previous) byId("scope").value=previous;
  fill("interpretation",interpretations(result));
  fill("evidence",evidence(result));
  replay();
}

const tabs=Array.from(document.querySelectorAll('[role="tab"]'));
function show(tab, focus) {
  for(const other of tabs) {
    const active=tab===other;
    other.tabIndex=active?0:-1;
    other.setAttribute("aria-selected",String(active));
    byId(other.getAttribute("aria-controls")).hidden=!active;
  }
  if(focus) {
    tab.focus();
    history.replaceState(null,"","#"+tab.getAttribute("aria-controls"));
  }
}
function fromHash() {
  show(tabs.find(tab=>tab.getAttribute("aria-controls")===location.hash.slice(1))||tabs[0],false);
}
tabs.forEach((tab,i)=>{
  tab.addEventListener("click",()=>show(tab,true));
  tab.addEventListener("keydown",event=>{
    const index={ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,
      Home:0,End:tabs.length-1}[event.key];
    if(index!==undefined) {
      event.preventDefault();
      show(tabs[index],true);
    }
  });
});
window.addEventListener("hashchange",fromHash);
options("scenario",scenarios);
options("panel",panelNames);
byId("panel").addEventListener("change",supervised);
byId("step").addEventListener("change",supervised);
byId("scenario").addEventListener("change",synthetic);
byId("scope").addEventListener("change",replay);
fill("panels",table("Supervised work",["Panel","Bookings planned","Observed / planned visits","Status"],
  entries(panelNames).map(([p,title])=>[title,data.supervised[p].schedule.length,
    fraction(data.supervised[p].observed,planned(p).length),data.supervised[p].status])));
historical();
synthetic();
supervised();
fromHash();
