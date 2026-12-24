#!/usr/bin/env bash
# Signs the APK from build.sh for a release. The key stays on the computer of whoever makes the release.
#   KEYS=<folder with site-tally.p12 and parola.txt> APKSIGNER=<apksigner.jar> android/sign.sh <unsigned.apk> <signed.apk>
set -euo pipefail
java -jar "$APKSIGNER" sign --ks "$KEYS/site-tally.p12" --ks-key-alias site-tally --ks-pass "file:$KEYS/parola.txt" \
    --v1-signing-enabled false --v2-signing-enabled true --v3-signing-enabled true --out "$2" "$1"
rm -f "$2.idsig"
java -jar "$APKSIGNER" verify --print-certs --min-sdk-version 26 "$2"
