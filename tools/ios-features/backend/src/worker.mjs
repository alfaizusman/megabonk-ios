// Cloudflare Worker, no external backend account or network dependency beyond bound D1.
// Community rankings: all submitted gameplay values are unverified client data.
const API_VERSION = "v1";
const MINUTE_LIMIT = 6;
const DAY_LIMIT = 100;
const MAX_BYTES = 2048;
const MAX_INT = 2147483647;
const MAX_DURATION = 3 * 24 * 60 * 60;
const DAY = 86400;
const GUID = /^(?:[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i;
const CHARACTER = /^[A-Za-z0-9_][A-Za-z0-9_. -]{0,39}$/;
const NAME = /^[\p{L}\p{M}\p{N} _.'-]+$/u;
const BODY_FIELDS = ["runId","playerId","playerName","kills","level","durationSeconds","character","modded","gameVersion"];

class ApiError extends Error {
  constructor(status, code) { super(code); this.status=status; this.code=code; }
}

function response(body, status=200, extra={}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "no-store",
      ...extra
    }
  });
}
function fail(status, code) { throw new ApiError(status, code); }
function requireInteger(value, min, max) {
  if (!Number.isInteger(value) || value < min || value > max) fail(400,"invalid_score");
  return value;
}
function normalizeId(id) {
  if (typeof id !== "string" || !GUID.test(id)) fail(400,"invalid_id");
  return id.replace(/-/g,"").toLowerCase();
}
function normalizeName(name) {
  if (typeof name !== "string") fail(400,"invalid_player_name");
  const normalized = name.normalize("NFC").trim();
  if (!normalized || Array.from(normalized).length > 24 || !NAME.test(normalized)
      || !/[\p{L}\p{N}]/u.test(normalized)) fail(400,"invalid_player_name");
  return normalized;
}
function normalizeCharacter(character) {
  if (Number.isInteger(character) && character >= 0 && character <= MAX_INT) character=String(character);
  if (typeof character !== "string" || !CHARACTER.test(character) || character.trim() !== character)
    fail(400,"invalid_character");
  return character;
}
function activeVersion(env) {
  const version=env.GAME_VERSION || "1.0.69";
  if (typeof version !== "string" || !/^\d{1,3}\.\d{1,4}\.\d{1,4}$/.test(version))
    fail(503,"service_unavailable");
  return version;
}
function normalizeScore(payload, env) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload) ||
      Object.keys(payload).some(k=>!BODY_FIELDS.includes(k)) ||
      BODY_FIELDS.some(k=>!Object.hasOwn(payload,k))) fail(400,"invalid_payload");
  if (payload.gameVersion !== activeVersion(env)) fail(400,"unsupported_game_version");
  if (typeof payload.modded !== "boolean") fail(400,"invalid_modded");
  return {
    runId:normalizeId(payload.runId),
    playerId:normalizeId(payload.playerId),
    playerName:normalizeName(payload.playerName),
    kills:requireInteger(payload.kills,0,MAX_INT),
    level:requireInteger(payload.level,0,MAX_INT),
    durationSeconds:requireInteger(payload.durationSeconds,1,MAX_DURATION),
    character:normalizeCharacter(payload.character),
    modded:payload.modded ? 1 : 0,
    gameVersion:payload.gameVersion
  };
}

// A content-length check is not sufficient: cap streamed bodies as well.
async function jsonBody(request) {
  const type=(request.headers.get("Content-Type")||"").split(";")[0].trim().toLowerCase();
  if (type !== "application/json") fail(415,"application_json_required");
  const length=request.headers.get("Content-Length");
  if (length !== null && (!/^\d+$/.test(length) || Number(length)>MAX_BYTES))
    fail(413,"payload_too_large");
  if (!request.body) fail(400,"invalid_payload");
  const reader=request.body.getReader();
  const buffer=new Uint8Array(MAX_BYTES);
  let size=0;
  try {
    while (true) {
      const {value,done}=await reader.read();
      if (done) break;
      if (size+value.byteLength>MAX_BYTES) {
        await reader.cancel().catch(()=>{});
        fail(413,"payload_too_large");
      }
      buffer.set(value,size);
      size+=value.byteLength;
    }
  } finally { reader.releaseLock(); }
  try { return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(buffer.subarray(0,size))); }
  catch { fail(400,"invalid_json"); }
}

export function utcWeekStart(epochSeconds) {
  const d=new Date(epochSeconds*1000);
  const dayOffset=(d.getUTCDay()+6)%7;
  d.setUTCHours(0,0,0,0);
  d.setUTCDate(d.getUTCDate()-dayOffset);
  return Math.floor(d.getTime()/1000);
}

const INSERT_SCORE = "INSERT INTO runs " +
  "(run_id,player_id,player_name,kills,level,duration_seconds,character,modded,game_version,submitted_at,week_start) " +
  "SELECT ?,?,?,?,?,?,?,?,?,?,? " +
  "WHERE (SELECT COUNT(*) FROM runs WHERE player_id=? AND submitted_at>=?) < ? " +
  "AND (SELECT COUNT(*) FROM runs WHERE player_id=? AND submitted_at>=?) < ? " +
  "ON CONFLICT(run_id) DO NOTHING";

const FIND_RUN = "SELECT player_id,player_name,kills,level,duration_seconds,character,modded,game_version " +
  "FROM runs WHERE run_id=?";

function isSameRun(row, score) {
  return row.player_id===score.playerId && row.player_name===score.playerName &&
    row.kills===score.kills && row.level===score.level && row.duration_seconds===score.durationSeconds &&
    row.character===score.character && row.modded===score.modded && row.game_version===score.gameVersion;
}

async function submit(request, env, now) {
  if (env.SUBMISSIONS_ENABLED === "false") fail(503,"submissions_paused");
  const s=normalizeScore(await jsonBody(request),env);
  const result=await env.DB.prepare(INSERT_SCORE).bind(
    s.runId,s.playerId,s.playerName,s.kills,s.level,s.durationSeconds,s.character,s.modded,s.gameVersion,
    now,utcWeekStart(now), s.playerId,now-60,MINUTE_LIMIT,s.playerId,now-DAY,DAY_LIMIT
  ).run();
  if (result.success===false) fail(503,"service_unavailable");
  if (result.meta?.changes>0) return response({ok:true,duplicate:false},201);
  // Both replay and rate-limit conditions cause a no-op. Return the correct result.
  const existing=await env.DB.prepare(FIND_RUN).bind(s.runId).first();
  if (existing) {
    if (!isSameRun(existing,s)) fail(409,"run_id_conflict");
    return response({ok:true,duplicate:true});
  }
  return response({ok:false,error:"rate_limited"},429,{"Retry-After":"60"});
}

const SELECT_BOARD = "SELECT player_name AS playerName,kills,level,duration_seconds AS durationSeconds," +
  "character,modded,game_version AS gameVersion FROM best_scores " +
  "WHERE game_version=? AND period_start=? AND board_character=? AND modded=? " +
  "ORDER BY kills DESC,submitted_at ASC,player_id ASC LIMIT ?";

async function leaderboard(url, env, now) {
  const q=url.searchParams;
  const allowed=["period","character","modded","limit"];
  for (const k of q.keys()) if (!allowed.includes(k) || q.getAll(k).length!==1) fail(400,"invalid_filter");
  const period=q.get("period")??"weekly";
  if (period!=="weekly" && period!=="all") fail(400,"invalid_period");
  const character=q.has("character")?normalizeCharacter(q.get("character")):"*";
  const modded=q.get("modded")??"0";
  if (modded!=="0" && modded!=="1") fail(400,"invalid_modded");
  const limitText=q.get("limit")??"50";
  if (!/^[1-9]\d{0,2}$/.test(limitText)) fail(400,"invalid_limit");
  const limit=Number(limitText);
  if (limit>100) fail(400,"invalid_limit");
  const periodStart=period==="all"?0:utcWeekStart(now);
  const result=await env.DB.prepare(SELECT_BOARD).bind(activeVersion(env),periodStart,character,Number(modded),limit).all();
  if (result.success===false || !Array.isArray(result.results)) fail(503,"service_unavailable");
  const entries=result.results.map((row,i)=>({
    rank:i+1,playerName:row.playerName,kills:row.kills,level:row.level,
    durationSeconds:row.durationSeconds,character:row.character,modded:row.modded===1,gameVersion:row.gameVersion
  }));
  return response({
    entries,period,weekStart:periodStart||null,verified:false,board:"Megabonk iOS Community"
  },200,{"Cache-Control":"public, max-age=15"});
}

export async function handle(request, env, now=Math.floor(Date.now()/1000)) {
  try {
    const url=new URL(request.url);
    if (!env.DB) fail(503,"service_unavailable");
    if (url.pathname==="/health" && request.method==="GET") {
      // A read-only smoke probe detects a missing D1 binding or migration.
      await env.DB.prepare("SELECT 1 FROM best_scores LIMIT 1").bind().first();
      return response({ok:true,apiVersion:API_VERSION,gameVersion:activeVersion(env),verified:false});
    }
    if (url.pathname==="/api/v1/score") {
      if (request.method!=="POST") return response({error:"method_not_allowed"},405,{"Allow":"POST"});
      if (url.search) fail(400,"invalid_filter");
      return await submit(request,env,now);
    }
    if (url.pathname==="/api/v1/leaderboard") {
      if (request.method!=="GET") return response({error:"method_not_allowed"},405,{"Allow":"GET"});
      return await leaderboard(url,env,now);
    }
    fail(404,"not_found");
  } catch (error) {
    if (error instanceof ApiError)
      return response({ok:false,error:error.code},error.status);
    // Never log player payloads, IPs, secrets, run IDs, or database internals.
    return response({ok:false,error:"service_unavailable"},503,{"Retry-After":"60"});
  }
}
export default {fetch(request,env) {return handle(request,env);}};
