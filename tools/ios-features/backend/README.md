# Megabonk iOS Community Leaderboard

Source-only Cloudflare Worker and D1 SQLite database. Independent of Steam,
OpenBonk, and leaderboard.gg. No game assets, cloud account secrets, or deployed
service are included. This is an **unverified community board**, not anti-cheat.

## Behavior

- The Unity client submits automatically after a completed run, only if the
  player enabled score sharing. There is no manual score entry in the client.
- An installation's random player ID is used for personal-best aggregation;
  no Steam login, email, device serial, IP address, or account password is
  stored by this Worker.
- The public board shows nickname, kills, level, survival seconds, character,
  game version, and whether the client reported a modded run. The raw player
  and run UUIDs are not returned by leaderboard reads. The deployer controls
  database access, cloud retention, moderation, and published privacy notice.
- Weekly means Monday 00:00 UTC through the next Monday (server receipt time).
  All-time rankings and each weekly board are version-specific.
- Each installation has at most one best run in a board; overall and
  character-specific boards, normal and modded, and weekly and all-time
  rankings are separate. Higher kills win; tied scores have deterministic
  earlier-receipt ordering.
- Run UUIDs make retrying the exact same normalized score idempotent. Reusing a
  run UUID with different data is rejected.
- Server accepts at most six new runs per player in a rolling minute and 100
  per rolling 24 hours. IDs are untrusted and can be rotated, so these are
  basic limits only. Numeric/type/range validation, a 2 KiB payload limit,
  database uniqueness, indexed reads, and prepared SQL protect the backend,
  not gameplay integrity. Modified clients can still forge scores and lie
  about their modded status. Do not present rankings as verified.
- No secret belongs in the app binary. Use Cloudflare account credentials
  only in the deployment environment. The game should continue offline if
  the backend is unavailable, disabled, or out of free-tier allowance.

## API (v1)

All responses are JSON. `GET /health` is a read-only D1 migration smoke check.

`POST /api/v1/score`, Content-Type application/json:

```json
{
  "runId": "b6b9b8058c7b4e5a90eebce229b7df1b",
  "playerId": "9fb3d5d5cf064bb1a50ca8f7d5670818",
  "playerName": "Example",
  "kills": 100,
  "level": 8,
  "durationSeconds": 600,
  "character": "SirOofie",
  "modded": false,
  "gameVersion": "1.0.69"
}
```

UUIDs accept dashed or 32-hex forms. Nicknames are 1–24 Unicode characters
(letters, marks, digits, normal spaces, or `_ . ' -`); no rich text. Character
is an enum name or nonnegative integer, normalized to text (up to 40 allowed
characters). Kills/level are integers 0–2,147,483,647; duration is integer
seconds 1–259,200. These are transport bounds, not evidence of legitimate
gameplay. Only the configured game version is accepted.

- 201: `{"ok":true,"duplicate":false}`
- 200: `{"ok":true,"duplicate":true}` (exact replay)
- 400: invalid input or game version. Do not retry.
- 409: run ID conflict. Do not retry.
- 413/415: oversized body or wrong Content-Type. Do not retry.
- 429: basic rate limit. Retry later with the same run UUID/payload or stop.
- 503: temporarily unavailable or paused. Retry later, or play offline.
- All other requests are rejected; error messages contain no private internals.

`GET /api/v1/leaderboard?period=weekly&modded=0&limit=50`: optional
`character=SirOofie`, `period=all|weekly`, `modded=0|1`, `limit=1..100`.
Defaults weekly, normal, top 50, all characters. Character matching uses the
same exact enum text submitted by the client. Response:

```json
{
  "entries": [
    {"rank":1,"playerName":"Example","kills":100,"level":8,"durationSeconds":600,
     "character":"SirOofie","modded":false,"gameVersion":"1.0.69"}
  ],
  "period": "weekly",
  "weekStart": 1798416000,
  "verified": false,
  "board": "Megabonk iOS Community"
}
```

`weekStart` is null on all-time boards, Unix seconds on weekly boards.

## Local tests (no account, credentials, or network)

Node 24:

```sh
npm test
```

Tests invoke the actual Worker request handler against real in-memory SQLite
using a D1-shaped adapter. They cover schema idempotency, exact replays,
conflicts, rate limits, best-score replacement, character filters, separate
modded scores, UTC weekly reset, version isolation, ranking and rate-limit
index use, validation, body limits, outage handling, and the health endpoint.

This does **not** substitute for a Wrangler/Cloudflare runtime smoke check.
For a local Worker simulation with Wrangler, use:

```sh
npx --yes wrangler@4.36.0 d1 migrations apply megabonk-ios-leaderboard --local
npx --yes wrangler@4.36.0 dev
```

## Cloudflare Free plan deployment (only after owner approval)

1. Sign in to your Cloudflare account on the **Workers Free** plan. Leave
   billing/paid upgrades off.
2. Create a D1 database named `megabonk-ios-leaderboard` and replace only
   the placeholder `database_id` in a deployment copy of `wrangler.json`.
   Keep the database binding `DB`.
3. In an authorized deployment job, provide an account-scoped restricted API
   token with Workers Scripts edit and D1 edit permission and account ID via
   GitHub Actions secrets or an authorized local Wrangler login. Never commit
   credentials or share them in issue reports.
4. Apply the idempotent migration and deploy the Worker. No paid binding is
   required. Ensure SQL files retain LF line endings:

```sh
npx --yes wrangler@4.36.0 d1 migrations apply megabonk-ios-leaderboard --remote
npx --yes wrangler@4.36.0 deploy
```

5. Verify only the real returned workers.dev URL with `GET /health` and
   `GET /api/v1/leaderboard?period=weekly&modded=0&limit=50`. Do not insert
   fake/test scores into the real community board. Enable client integration
   with the verified HTTPS URL only.

Current quotas are listed in the [Cloudflare Workers pricing docs](https://developers.cloudflare.com/workers/platform/pricing/)
and [D1 pricing docs](https://developers.cloudflare.com/d1/platform/pricing/).
A submission may write a receipt, up to four best records, and associated
indexes. Therefore 100,000 free API requests/day or 100,000 D1 rows written/day
do **not** mean 100,000 submissions. Free-tier failures return unavailable;
the game must not block the player from playing. Do not upgrade or create a
paid account without owner approval.

Changing `SUBMISSIONS_ENABLED` to string `false` and redeploying pauses
new scores while still serving ranked data. Changing `GAME_VERSION` starts
a separate version board; this doesn't delete prior data. As the database
grows, monitor usage, keep backup copies, and define a retention policy for
old weekly bests and run receipts. Do not automatically prune or reset
players' data without an agreed policy. Before public use establish a way for
players to request removal/moderation of their posted records.
