#!/usr/bin/env bash
# Builds the app for the computer it runs on. Needs Rust and Node (https://v2.tauri.app/start/prerequisites/).
#   desktop/build.sh [build number]
# Windows: an installer in desktop/target/release/bundle/nsis/. Linux: the bare program, which flatpak/pack.sh packs.
set -euo pipefail
cd "$(dirname "$0")"
build="${1:-local}"
version=$(sed -n "s/^export const VERSION = '\(.*\)';/\1/p" ../app/js/config.js)
major=${version%%.*}; minor=${version#"$major"}; minor=${minor#.}
number="$((10#$major)).$((10#${minor:-0})).0" # 01.1 → 1.1.0

rm -rf build
mkdir build
cp -r ../app build/app
rm build/app/sw.js # keeps web pages on a device; here the files are on it already
sed -i "s/__BUILD__/$build/" build/app/js/config.js
sed -i 's|<p id="stuck">[^<]*</p>|<p id="stuck">Uygulama açılamadı. Kapatıp yeniden açın. Kayıtlarınız durur.</p>|' build/app/index.html
sed -i "s|default-src 'none';|default-src 'none'; connect-src ipc: https://ipc.localhost;|" build/app/index.html # to src/main.rs, not to the network
[ "$(grep -c -e 'Kapatıp yeniden açın' -e 'connect-src ipc:' build/app/index.html)" = 2 ]

echo "{\"version\":\"$number\"}" > build/version.json
node licences.mjs build/licences.txt
case "$(uname -s)" in Linux) bundle=--no-bundle ;; *) bundle=--ci ;; esac
npx --yes @tauri-apps/cli@2.13.1 build "$bundle" --config build/version.json -- --locked
echo "site-tally $version ($number), build $build"
