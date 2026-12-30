import test from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import fs from "node:fs";
import Worker, {handle,utcWeekStart} from "../src/worker.mjs";

const schema=fs.readFileSync(new URL("../migrations/0001_init.sql",import.meta.url),"utf8");
const NOW=Date.UTC(2026,11,28,12)/1000; // Monday
function store(){
  const db=new DatabaseSync(":memory:");
  db.exec(schema);
  db.exec(schema); // migration should be idempotent for local recovery
  const env={GAME_VERSION:"1.0.69",DB:{
    prepare(sql){
      const statement=db.prepare(sql);
      return {bind(...args){
        return {
          async run(){return {success:true,meta:{changes:statement.run(...args).changes}};},
          async first(){return statement.get(...args)??null;},
          async all(){return {success:true,results:statement.all(...args)};}
        };
      }};
    }
  }};
  return {env,db};
}
const id=n=>n.toString(16).padStart(32,"0");
function score(run,player,patch={}){
  return {runId:id(run),playerId:id(player),playerName:"Player "+player,kills:100,
    level:0,durationSeconds:600,character:"SirOofie",modded:false,gameVersion:"1.0.69",...patch};
}
function post(env,value,now=NOW){
  return handle(new Request("https://leaderboard.invalid/api/v1/score",{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(value)
  }),env,now);
}
function get(env,query="",now=NOW){
  return handle(new Request("https://leaderboard.invalid/api/v1/leaderboard"+query),env,now);
}
async function expectStatus(p,status){const r=await p;const b=await r.json();assert.equal(r.status,status,JSON.stringify(b));return b;}

test("health through default Worker fetch",async()=>{
  const {env}=store();
  const body=await expectStatus(Worker.fetch(new Request("https://leaderboard.invalid/health"),env),200);
  assert.equal(body.verified,false);
  assert.equal(body.gameVersion,"1.0.69");
  await expectStatus(Worker.fetch(new Request("https://leaderboard.invalid/health"),{}),503);
});
test("atomic accepted run and exact idempotent duplicate",async()=>{
  const {env,db}=store();
  const s=score(1,101);
  assert.deepEqual(await expectStatus(post(env,s),201),{ok:true,duplicate:false});
  assert.deepEqual(await expectStatus(post(env,s),200),{ok:true,duplicate:true});
  assert.equal((await expectStatus(post(env,{...s,kills:999}),409)).error,"run_id_conflict");
  assert.equal(db.prepare("SELECT COUNT(*) n FROM runs").get().n,1);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM best_scores").get().n,4);
  const rows=(await expectStatus(get(env,"?period=all"),200)).entries;
  assert.deepEqual(rows,[{rank:1,playerName:"Player 101",kills:100,level:0,durationSeconds:600,
    character:"SirOofie",modded:false,gameVersion:"1.0.69"}]);
  assert(!Object.hasOwn(rows[0],"playerId"));assert(!Object.hasOwn(rows[0],"runId"));
});
test("stronger run replaces only matching board; modded separated, character filter, rank",async()=>{
  const {env}=store();
  for (const s of [
    score(1,111,{kills:200}),
    score(2,111,{kills:100,playerName:"Lower"}),
    score(3,111,{kills:300,character:"Fox"}),
    score(4,112,{kills:300,character:"Fox"}),
    score(5,112,{kills:999,modded:true}),
    score(6,113,{kills:250,character:"SirOofie"})
  ]) await expectStatus(post(env,s),201);
  const all=(await expectStatus(get(env,"?period=all&modded=0"),200)).entries;
  assert.deepEqual(all.map(x=>[x.playerName,x.kills,x.rank]),[["Player 111",300,1],["Player 112",300,2],["Player 113",250,3]]);
  const char=(await expectStatus(get(env,"?period=all&character=SirOofie&modded=0"),200)).entries;
  assert.deepEqual(char.map(x=>x.kills),[250,200]);
  const mod=(await expectStatus(get(env,"?period=all&modded=1"),200)).entries;
  assert.deepEqual(mod.map(x=>x.kills),[999]);
  assert.equal(mod[0].modded,true);
  assert.equal((await expectStatus(get(env,"?period=all&limit=1"),200)).entries.length,1);
});
test("UTC Monday reset, all-time remains and game version isolation",async()=>{
  const {env}=store();
  const monday=Date.UTC(2026,11,28)/1000;
  assert.equal(utcWeekStart(NOW),monday);
  assert.equal(utcWeekStart(monday-1),monday-7*86400);
  await expectStatus(post(env,score(1,111,{kills:700}),monday-1),201);
  await expectStatus(post(env,score(2,111,{kills:400}),monday),201);
  assert.equal((await expectStatus(get(env,"?period=weekly",monday),200)).entries[0].kills,400);
  assert.equal((await expectStatus(get(env,"?period=all",monday),200)).entries[0].kills,700);
  env.GAME_VERSION="1.0.70";
  assert.equal((await expectStatus(get(env,"?period=all",monday),200)).entries.length,0);
  await expectStatus(post(env,score(3,111),monday),400);
  await expectStatus(post(env,score(3,111,{gameVersion:"1.0.70"}),monday),201);
  assert.equal((await expectStatus(get(env,"?period=all",monday),200)).entries[0].gameVersion,"1.0.70");
});
test("rolling per-install rate limits allow exact retries and separate players",async()=>{
  const {env,db}=store();
  for(let i=1;i<=6;i++) await expectStatus(post(env,score(i,111)),201);
  await expectStatus(post(env,score(7,111)),429);
  await expectStatus(post(env,score(1,111)),200);
  await expectStatus(post(env,score(7,112)),201);
  await expectStatus(post(env,score(8,111),NOW+61),201);
  for(let i=0;i<93;i++) await expectStatus(post(env,score(100+i,111),NOW+122+i*61),201);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM runs WHERE player_id=?").get(id(111)).n,100);
  await expectStatus(post(env,score(500,111),NOW+7000),429);
  await expectStatus(post(env,score(500,111),NOW+86401),201);
});
test("strict payload and filter validation, SQL and rich-text injection rejected",async()=>{
  const {env,db}=store();
  for(const patch of [
    {runId:"bogus"},{playerId:"x"},
    {playerName:"<b>Name</b>"},{playerName:"\n"},{playerName:"a".repeat(25)},
    {kills:-1},{kills:1.5},{kills:2147483648},{level:-1},
    {durationSeconds:0},{durationSeconds:259201},{modded:"false"},
    {character:"*"}, {character:"Fox' OR 1=1"},{gameVersion:"1.0.70"},{extra:"field"}
  ]) await expectStatus(post(env,score(1,111,patch)),400);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM runs").get().n,0);
  await expectStatus(post(env,score(1,111,{playerName:"ਅਲਫ਼ੈਜ਼",character:2})),201);
  for(const q of ["?limit=0","?limit=101","?limit=01","?modded=true","?period=monthly","?character=*","?limit=2&limit=3","?other=x"])
    await expectStatus(get(env,q),400);
  await expectStatus(get(env,"?period=all&character=2"),200);
});
test("oversized streamed body, unsupported content type and method",async()=>{
  const {env}=store();
  await expectStatus(handle(new Request("https://leaderboard.invalid/api/v1/score",{method:"POST",
    headers:{"Content-Type":"application/json"},body:" ".repeat(2049)}),env,NOW),413);
  await expectStatus(handle(new Request("https://leaderboard.invalid/api/v1/score",{method:"POST",
    headers:{"Content-Type":"application/json"},body:"{"}),env,NOW),400);
  await expectStatus(handle(new Request("https://leaderboard.invalid/api/v1/score",{method:"POST",body:"test"}),env,NOW),415);
  await expectStatus(handle(new Request("https://leaderboard.invalid/api/v1/score"),env,NOW),405);
  await expectStatus(handle(new Request("https://leaderboard.invalid/unknown"),env,NOW),404);
});
test("disable submissions and database failure honestly",async()=>{
  const {env}=store();
  env.SUBMISSIONS_ENABLED="false";
  await expectStatus(post(env,score(1,111)),503);
  await expectStatus(get(env),200);
  env.DB={prepare(){throw new Error("simulated internal failure");}};
  await expectStatus(Worker.fetch(new Request("https://leaderboard.invalid/health"),env),503);
  const e=await expectStatus(get(env),503);
  assert.deepEqual(e,{ok:false,error:"service_unavailable"});
});
test("rank and rate queries use matching indexes",()=>{
  const {db}=store();
  const rankPlan=db.prepare("EXPLAIN QUERY PLAN SELECT player_name,kills FROM best_scores "+
    "WHERE game_version=? AND period_start=? AND board_character=? AND modded=? ORDER BY kills DESC,submitted_at ASC,player_id ASC LIMIT ?")
    .all("1.0.69",0,"*",0,50).map(r=>r.detail).join(" ");
  assert.match(rankPlan,/best_scores_rank/);assert.doesNotMatch(rankPlan,/TEMP B-TREE/);
  const ratePlan=db.prepare("EXPLAIN QUERY PLAN SELECT COUNT(*) FROM runs WHERE player_id=? AND submitted_at>=?")
    .all(id(111),NOW).map(r=>r.detail).join(" ");
  assert.match(ratePlan,/runs_player_time/);
});
