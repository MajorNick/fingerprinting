import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtemp, readdir, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { test, expect } from "vitest";
import { Log, LogLevel, Miniflare } from "miniflare";
import { release } from "../ops/bundle-v6.mjs";
import { fields, stores } from "../web/v6/types";

// This crosses two independent runtimes. No mock network provider, service binding,
// D1 schema, signature or CLI export shape is substituted for the implementation.
test("synthetic B01 and B05 cross HTTP and D1, clear the original intake and gate B02", async () => {
  const home = await mkdtemp(join(tmpdir(), "fieldbook-operator-"));
  const {host, build, module} = await release("fieldbook-v6.example.workers.dev");
  const origin = "https://"+host;
  const environment = {...process.env, FIELDBOOK_V6_HOME:home, PYTHONDONTWRITEBYTECODE:"1"};
  const run = (args:string[], input:unknown) =>
    spawnSync("python3",args,{input:JSON.stringify(input),encoding:"utf8",env:environment});
  const invoke = (args:string[], input:unknown={}) => {
    const result = run(args,input);
    const privateOutput = /[0-9a-f]{32}|"(records|issues|rows|observation|classes|views|pairs|stability)"\s*:/;
    if (result.status !== 0 || result.stderr || privateOutput.test(result.stdout)) {
      throw Error("Private CLI failed or printed sensitive material at " + args.at(-1));
    }
    return result.stdout ? JSON.parse(result.stdout) : undefined;
  };
  const cli = (action:string,input:unknown={}) => invoke(["-m","ops.v6",action], input);
  const expectBlocked = (action:string,input:unknown={}) => {
    const result=run(["-m","ops.v6",action],input);
    expect(result.status,action+" must be refused").toBe(2);
    expect(!result.stdout && result.stderr.startsWith("V6 stopped.") && !/[0-9a-f]{32}/.test(result.stderr)).toBe(true);
  };
  const expectBlinded = async () => {
    expectBlocked("evaluate");
    const files=await readdir(home);
    expect(files).not.toContain("analysis.json");
    expect(files).not.toContain("diagnostics.json");
  };
  const read = async (file:string) => JSON.parse(await readFile(join(home,file),"utf8"));
  let harness:Miniflare | undefined;
  try {
    invoke(["-c", "from ops.v6.ledger import operate; import json,os,sys,pathlib; p=json.load(sys.stdin); "+
      "operate(pathlib.Path(os.environ['FIELDBOOK_V6_HOME']), 'prepare', p, mock_release=p.pop('release'))"],
      {release:build,panel:"android",origin,authorized:false,encrypted:true,dedicated:true,deadline:null});
    const {key,nonce} = await read("ledger.json");
    const local = harness = new Miniflare({host:"127.0.0.1",port:0,cf:false,logRequests:false,
      log:new Log(LogLevel.NONE),enableDevRegistry:false,unsafeLocalExplorer:false,telemetry:{enabled:false},
      workers:[{config:{name:"v6-booking",compatibilityDate:"2026-12-01",
        manifest:{mainModule:"index.mjs",modules:{"index.mjs":{type:"esm",contents:module}}},
        env:{V6_DB:{type:"d1",id:"v6-panel"},OTHER_DB:{type:"d1",id:"v6-other"},
          V6_KEY:{type:"text",value:key},V6_NONCE:{type:"text",value:nonce}}},
        dev:{outboundService:{type:"fetcher",handler:()=>{throw Error("Network disabled");}}}}]});
    const db=await local.getD1Database("V6_DB");
    const other=await local.getD1Database("OTHER_DB");
    const migration=await readFile("worker/v6/migrations/0001.sql","utf8");
    for (const source of [db,other]) {
      await source.batch(migration.split(/;\s*\n\s*\n/).filter(s=>s.trim()).map(s=>source.prepare(s)));
    }
    const statement=async (kind:string,source=db)=>{
      invoke(["-m","ops.v6","sql","--kind",kind]);
      return source.prepare(await readFile(join(home,"operation.sql"),"utf8"));
    };
    const audit=async(source=db)=>JSON.parse((await (await statement("audit",source)).first<string>("snapshot"))!);
    const post=(path:string,body:object)=>local.dispatchFetch(origin+"/v6/"+path,
      {method:"POST",headers:{Origin:origin,"Content-Type":"application/json"},body:JSON.stringify(body)});
    const cleanup=async (phase:"cleanup"|"withdrawing"|"retiring")=>{
      // Both snapshots use the current ledger proof. Only the enrolled D1 can establish deletion.
      const wrong=await audit(other);
      expect(wrong.counts).toEqual([0,0,0,0,0]);
      expectBlocked("verify-cleanup",{snapshot:wrong});
      expect(cli("status").phase).toBe(phase);
      if(phase==="cleanup"){
        const live=await audit();
        expect(live.counts).toEqual([3,3,3,3,3]);
        expect(live.rows).toEqual([]);
        expectBlocked("verify-cleanup",{snapshot:live});
      }
      await (await statement("cleanup")).run();
      const zero=await audit();
      expect(zero.counts).toEqual([0,0,0,0,0]);
      return cli("verify-cleanup",{snapshot:zero});
    };
    const launch={no_sim:true,sharing_off:true,native:true,origin_verified:true,
      persistence_off:true,private_closed:true,launch_failures:[]};
    const bookings=[
      {slot:"B01",model:"Samsung Galaxy S25",browser:"Chrome",version:"15.0"},
      {slot:"B05",model:"Samsung Galaxy S23",browser:"Chrome",version:"13.0"},
    ];
    const next={...launch,slot:"B02",model:"Google Pixel 9",browser:"Chrome",version:"15.0"};
    expectBlocked("begin",{...launch,...bookings[0]});
    cli("verify-intake",{snapshot:await audit()});
    const elapsed=new Map<string,number>();
    let lastPost=0;
    for (const {slot,...device} of bookings) {
      cli("begin",{...launch,slot,...device});
      const tokens=Object.fromEntries(fields.map(f=>[f,{status:"available",token:randomBytes(32).toString("hex")}]));
      let started=0;
      for (const step of ["S","R","P"]) {
        // Space real Worker acceptances across whole seconds, including between bookings.
        const wait=Math.max(lastPost+1100,step==="P"?started+31000:0)-Date.now();
        if(wait>0)await delay(wait);
        const issued=cli("issue");
        expect(issued.ticket_remaining_seconds).toBe(900);
        expect(issued.retention_remaining_seconds).toBeGreaterThan(issued.ticket_remaining_seconds);
        if (step==="P") {
          expect(issued.return_window.state).toBe("open");
          expect(issued.return_window.estimated_remaining_seconds).toBeLessThanOrEqual(570);
        }
        await (await statement("issue")).run();
        cli("verify-issue",{snapshot:await audit()});
        const {code:ticket}=await read("ledger.json");
        const profile=await (await post("check",{ticket})).json() as {marker:string};
        expect(profile.marker).toBe(step==="R"?"reload":"fresh");
        const storage=Object.fromEntries(stores.map(k=>[k,"empty"]));
        if(step==="R")storage.cookies="expected_marker_only";
        const response=await post("visits",{ticket,build,consent:{revision:"study-v6",accepted:true,androidMajor:true},
          quality:{phase:"complete",marker:profile.marker,storage},observation:{version:6,fields:tokens}});
        expect(response.status).toBe(201);
        lastPost=Date.now();
        if(step==="S")started=lastPost;
        let receipt=null;
        if(step==="R"){
          // Lose the confirmation without inspecting the receipt or retrying the POST.
          await response.body?.cancel();
          expect(cli("uncertain").phase).toBe("uncertain");
          expectBlocked("issue");
        } else {
          receipt=(await response.json() as {receipt:string}).receipt;
        }
        cli("reconcile",{status:"accepted",snapshot:await audit(),receipt,
          context:{...device,continuity:true,teardown:true,mode:step==="P"?"private":"normal"},
          delivery:step==="R"?"lost":"confirmed"});
      }
      const snapshot=await audit();
      expect(snapshot.counts).toEqual([3,3,3,3,3]);
      const gap=await db.prepare("SELECT max(accepted_at)-min(accepted_at) AS gap FROM redemptions").first<number>("gap");
      expect(gap).toBeGreaterThanOrEqual(30);
      expect(gap).toBeLessThan(300);
      elapsed.set(slot,gap!);
      cli("import-booking",{snapshot,marker_cleanup:"removed",contexts_closed:true,catalog:true});
      expect(cli("status")).toMatchObject({phase:"cleanup",checkpoint_bookings:null,primary_still_possible:null});
      expectBlocked("checkpoint",{verified:true});
      expect((await cleanup("cleanup")).phase).toBe("idle");
    }

    expect(cli("status")).toMatchObject({checkpoint_due:true,checkpoint_bookings:2,blocked:true,
      finalized_positions:6,strict_core_comparable:6,strict_enhanced_comparable:6,
      max_possible_enhanced:48,primary_still_possible:true,
      next:"B02-S",finished_bookings:2,reconciled:6,outstanding:0,qualification:"blocked",serving_enabled:false});
    expectBlocked("begin",next);
    expectBlocked("checkpoint",{verified:false});
    await expectBlinded();
    expect(cli("checkpoint",{verified:true})).toMatchObject({checkpoint_due:false,blocked:false,next:"B02-S"});
    await expectBlinded();

    // Finish this rehearsal at the checkpoint. The remaining 42 positions are unattempted.
    cli("close",{incomplete:true});
    expect(cli("evaluate").complete).toBe(false);
    const summary=await read("analysis.json");
    const diagnostics=await read("diagnostics.json");
    expect(diagnostics.procedure).toEqual(summary.procedure);
    expect(diagnostics.procedure).toMatchObject({operation:"synthetic",choices:"synthetic",
      digest:cli("status").procedure.digest});
    expect(diagnostics).toMatchObject({revision:"android-diagnostics-1",complete:false,
      qualification:"blocked",serving_enabled:false,lookalikes:{planned:4,distinct_queries:3}});
    expect(diagnostics.language.scopes.full.available).toBe(0);
    expect(diagnostics.language.scopes.chronological.available).toBe(2);
    expect(diagnostics).not.toHaveProperty("decision");
    expect(/[0-9a-f]{32}/.test(JSON.stringify(summary))).toBe(false);
    expect(summary.source).toBe("synthetic");
    expect(summary.live).toBe("not_run");
    expect(summary.qualification).toBe("blocked");
    expect(summary.serving_enabled).toBe(false);
    expect(summary.recommendation).toBe("simulation_only");
    expect(summary.coverage).toMatchObject({planned:48,issued:6,attempted:6,comparable:6,
      dispositions:{accepted:6,not_attempted:42}});
    expect(summary.ordered).toBe(true);
    for(const {slot,version} of bookings){
      expect(summary.booking_review[slot]).toMatchObject({cleared:true,actual_version:version,elapsed_seconds:elapsed.get(slot)});
      expect(summary.positions[slot+"-P"].band).toBe("30–299");
    }
    expect(summary.stability.P.C4.same).toBe(2);
    expect(summary.stability.R.C4.same).toBe(2);

    cli("withdraw",{slot:"B01"});
    await expectBlinded();
    await cleanup("withdrawing");
    expectBlocked("begin",next);
    cli("close",{incomplete:true});
    cli("evaluate");
    const revised=await read("analysis.json");
    expect(revised.coverage).toMatchObject({planned:48,comparable:3,dispositions:{withdrawn:3,accepted:3,not_attempted:42}});
    for(const step of ["S","R","P"]){
      expect(revised.positions["B01-"+step].status).toBe("withdrawn");
      expect(revised.positions["B05-"+step].status).toBe("accepted");
    }
    cli("retire");
    expect((await cleanup("retiring")).retired).toBe(true);
    expect(await readdir(home)).toEqual(["guard.json"]);
  } finally {
    await harness?.dispose();
    await rm(home,{recursive:true,force:true});
  }
}, 150000);
