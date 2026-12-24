#!/usr/bin/env bash
# Packs the program that ../build.sh made on Linux into one file that software centres can open.
# Needs flatpak with org.gnome.Platform//51 from Flathub, and appstreamcli with its compose part.
set -euo pipefail
cd "$(dirname "$0")"
id=io.github.site-tally
app=../build/flatpak
rm -rf "$app" ../build/repo
flatpak build-init "$app" "$id" org.gnome.Platform org.gnome.Platform 51
install -Dm755 ../target/release/site-tally "$app/files/bin/site-tally"
install -Dm644 "$id.desktop" "$app/files/share/applications/$id.desktop"
install -Dm644 "$id.metainfo.xml" "$app/files/share/metainfo/$id.metainfo.xml"
install -Dm644 ../../app/icons/icon.svg "$app/files/share/icons/hicolor/scalable/apps/$id.svg"
install -Dm644 ../../app/icons/icon-512.png "$app/files/share/icons/hicolor/512x512/apps/$id.png"
install -Dm644 ../../LICENSE "$app/files/share/licenses/$id/LICENSE"
install -Dm644 ../build/licences.txt "$app/files/share/licenses/$id/licences.txt"
# Name, picture and description for the software centre
appstreamcli compose --prefix=/ --origin="$id" --result-root="$app/files" --data-dir="$app/files/share/app-info/xmls" \
    --icons-dir="$app/files/share/app-info/icons/flatpak" --components="$id" "$app/files"
# A window and nothing else: no network, no files, no devices but the graphics card
flatpak build-finish "$app" --command=site-tally --socket=wayland --socket=fallback-x11 --share=ipc --device=dri
flatpak build-export ../build/repo "$app"
flatpak build-bundle ../build/repo ../build/site-tally.flatpak "$id" --runtime-repo=https://flathub.org/repo/flathub.flatpakrepo
grep -A9 '^\[Context\]' "$app/metadata"
if grep -q network "$app/metadata"; then echo "The app must not reach the network" >&2; exit 1; fi
