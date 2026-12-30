# Dedicated iOS community leaderboard client

Source-only overlay for the iOS build, independent of Steam and OpenBonk's
Android leaderboard. Install **after** the existing runtime skin overlay:

```sh
python3 tools/ios-features/leaderboard/test_client_patch.py -v
python3 tools/ios-features/leaderboard/apply_leaderboard_patch.py \
  "$ASSEMBLY_CSHARP_DIR" --endpoint "${LEADERBOARD_ENDPOINT:-}"
```

`LEADERBOARD_ENDPOINT` is the HTTPS **origin** of the operator's own dedicated
Worker, e.g. `https://your-board.your-account.workers.dev`. Leave empty for
an offline build; neither score submissions nor ranking reads will occur.
This is public configuration compiled into the IPA, never an API secret.
External Steam, OpenBonk and leaderboard.gg endpoints are explicitly rejected.

## Settings and submission

The launcher must write
`Documents/MegabonkIOS/leaderboard-settings.json` (Unity's persistent data path):

```json
{"enabled":false,"playerName":""}
```

Opt-in is false by default. A score is considered only if enabled and a
valid 1–24 character nickname is present both when the run begins and when
it ends. The sender checks again before network transmission. The nickname
supports ASCII letters/digits/spaces/underscore/hyphen/period (no leading
or trailing spaces). A random local UUID is created at first eligible
submission, independent of device or platform account identifiers. Each
run has a separate random ID. No manual score entry, save upload, IP
collection in client code, or automatic upload at launch. The source
records the selected character, kills, actual character level,
`MyTime.runTimer` and whether the active player renderer used a cosmetic
skin. No game assets or arbitrary telemetry are sent. The game may send a
best-effort HTTPS request only after (A_GameOver), including death or
victory completion. No persistent offline queue or automatic retries:
network failure cannot block or alter the game.

On iOS the inactive Steam preview is hidden. A dedicated safe-area
Leaderboards button on the main menu opens a separate rankings panel: weekly/all-time, normal/modded, character filter, six rows
per page and refresh. It shows name, character, kills, level and time.
Merely viewing the board sends a read request with ranking filters, not
player name or local player ID. All scores are shown as community,
not independently verified. Client-reported game statistics are **not**
tamper-proof.

## Validation and remaining device checks

The patch requires exact source anchors after the proven runtime skin
overlay. Core source was audited at
`4d66eed8090a63bdc9bdab89f041afe734e63120`; the tested skin overlay at
`474fccbc3dabfa056ff2cf42cb2f278a7a5ea683` is applied first. No data or
assets are included. Linux preflight should run the test script and apply
the patch in both build stages. On a device after successful Unity/Xcode
build, verify:

- Default opt-out: game can play offline; no score upload even after run.
- Opt in with valid nickname, complete a normal run: one POST and one result.
- Repeat with applied cosmetic skin: separate modded results.
- Check weekly/all-time, character filter, paging, close, back and rotation.
- Check bad/missing endpoint or offline mode: visible status, no crashes.
- Disable submission: subsequent completed runs send nothing.
- Death and final victory create one score each; stage portals do not.

No deployed service, Unity compilation or physical iPhone test is claimed
by the source patch.
