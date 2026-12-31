# Megabonk iOS features
These overlays are included in the main device-tested build.

## Features
- Native fullscreen rendering, with HUD elements constrained to the device safe area.
- Polished startup launcher with settings, save backup/restore and diagnostic export.
- Optional community leaderboard: automatic run scores, weekly/all-time ranking, character filters, and separate normal and cosmetic-modified runs.
- Borderless launcher with cached backgrounds, mod renaming/notes, filtering/sorting and a compact mod library.
- Independent skin ZIPs, supported native-host gameplay packages and bounded Lua hooks. The Linux converter includes a **Keep compatible parts** option; the [mod guide](mod-expansion/README.md) describes supported formats and tested cases. Compatible converter improvements do not require a new IPA.

The leaderboard is optional and disabled by default. No leaderboard traffic is sent before the player enables it. This is a community board: validation, rate limits and duplicate protection reduce abuse, but a client-controlled score cannot establish cheat-proof competitive integrity.

No game assets, binaries, user data or service credentials belong in source control. Builds and new features still require on-device validation.

## Use the main workflow

1. Copy the public single-ZIP workflow into a private personal build repository. Select **Build Megabonk iOS** and choose `main`.
2. For leaderboard deployment, create a Cloudflare Free account and enable a free workers.dev subdomain in Workers & Pages. Create a scoped custom API token with Account / Workers Scripts / Edit and Account / D1 / Edit permissions limited to the account. Add `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` as Actions secrets. Do not paste these into workflow inputs or logs.
3. Run with `operation: deploy-leaderboard`. This is a Linux-only deployment; it creates or reuses a dedicated D1 database, applies schema migrations, deploys a Worker, and verifies health and rankings through read-only requests. Copy the public origin shown in the run summary. Never use a live fake score to test.
4. Run with `operation: build-ipa`, the default ARM Mac host, and `leaderboard_api_url` set to that origin (or repository variable `LEADERBOARD_API_URL`). If blank, leaderboard networking is disabled. Existing game and Unity secrets are unchanged.
5. Install the private feature-update IPA artifact in your own signing environment. The player must choose a username and opt into score sharing in launcher Settings. The rankings panel is accessed from the game's Leaderboards menu; the original menu unlock logic is retained.

The deployment only targets the dedicated Cloudflare Worker and DB. It does not upgrade a plan or configure a paid domain. On the Free plan, limits can interrupt submissions/reads; gameplay remains offline-capable.

## Test checklist
- In both landscape orientations, verify that the HUD/minimap avoids the cutout, native screen area remains filled, and custom touch layout, haptics and connected-controller auto-hide still work.
- Confirm Play dismisses the launcher and Mods remains compatible with existing converted ZIPs.
- Export a backup to Files; using a disposable test profile, stage a restore and relaunch. Verify progress, then restore the original backup if needed. The backup includes stats/progression only; settings, mods and leaderboard identity are excluded.
- Export the sanitized diagnostic file after relaunch; it covers the previous and current session without including raw log text.
- With score upload disabled, confirm no score is submitted. With it enabled, complete a run; verify normal and cosmetic-modded rankings are separate. Test unavailable network without interrupting gameplay.
