#!/usr/bin/env bash
set -euo pipefail
src="$(cd "$1" && pwd)"
mode="$2"
out="$3"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
digest=2335b6c582a52654f94612bf10d2f4672805d05329aa6568b1d8cd9e5c6fb8e6
if command -v sha256sum >/dev/null; then
  (cd "$src"; printf '%s  lua-5.4.9.tar.gz\n' "$digest" | sha256sum -c -)
else
  (cd "$src"; printf '%s  lua-5.4.9.tar.gz\n' "$digest" | shasum -a 256 -c -)
fi
tar -xzf "$src/lua-5.4.9.tar.gz" -C "$tmp"
lua="$tmp/lua-5.4.9/src"
sources=()
for p in "$lua"/*.c; do
  case "${p##*/}" in lua.c|luac.c|loslib.c|liolib.c|loadlib.c|ldblib.c|lcorolib.c|linit.c) continue;; esac
  sources+=("$p")
done
verify_symbols() {
  local file="$1" prefix="$2"
  for symbol in megabonk_lua_eval megabonk_lua_eval_values megabonk_lua_session_create megabonk_lua_session_weapon_attack megabonk_lua_session_destroy megabonk_lua_session_event megabonk_lua_session_tick_actions megabonk_lua_session_tick_context_v2 megabonk_lua_session_tick_context_v3 megabonk_lua_session_map_enemy megabonk_lua_session_pre_attack megabonk_lua_session_on_hit megabonk_lua_session_on_hit_actions megabonk_lua_session_enemy_killed megabonk_lua_session_enemy_killed_actions_v2 megabonk_lua_session_player_damage; do
    grep -E " [Tt] ${prefix}${symbol}$" "$file" >/dev/null
  done
  echo IOS_LUA_ALL_16_EXPORTS_OK
}
if [[ "$mode" == smoke ]]; then
  cc -O2 -I"$lua" "$src/megabonk_lua.c" "$src/smoke.c" "${sources[@]}" -lm -o "$tmp/smoke"
  "$tmp/smoke"
  nm -g --defined-only "$tmp/smoke" > "$tmp/symbols"
  verify_symbols "$tmp/symbols" ""
elif [[ "$mode" == ios ]]; then
  mkdir -p "$(dirname "$out")"
  sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
  objects=()
  for p in "$src/megabonk_lua.c" "${sources[@]}"; do
    obj="$tmp/${p##*/}.o"
    xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=15.0 -isysroot "$sdk" -O2 -fvisibility=hidden -I"$lua" -c "$p" -o "$obj"
    objects+=("$obj")
  done
  xcrun --sdk iphoneos libtool -static -o "$out" "${objects[@]}"
  xcrun --sdk iphoneos nm -gU "$out" > "$tmp/symbols"
  verify_symbols "$tmp/symbols" "_"
  # Link all static objects against the real iPhone SDK before any game download.
  # The temporary dylib is a linker proof only and is never packaged in the IPA.
  xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=15.0 -isysroot "$sdk" \
    -dynamiclib "-Wl,-force_load,$out" -Wl,-undefined,error -o "$tmp/link-proof.dylib"
  test -s "$tmp/link-proof.dylib"
  echo IOS_LUA_ARM64_ARCHIVE_AND_LINK_OK
else
  echo "Unknown Lua build mode" >&2; exit 1
fi
