#!/usr/bin/env bash
# Builds the Android app with the tools of the Android SDK and a JDK; there is no Gradle and nothing to download.
#   ANDROID_HOME=… android/build.sh [build number]
# Writes android/build/site-tally-unsigned.apk, and site-tally-test.apk, which can be inspected and is signed with a throwaway key.
set -euo pipefail
cd "$(dirname "$0")"
tools="${ANDROID_HOME:?the folder of the Android SDK}/build-tools/36.1.0"
platform="$ANDROID_HOME/platforms/android-36/android.jar"
build="${1:-local}"
version=$(sed -n "s/^export const VERSION = '\(.*\)';/\1/p" ../app/js/config.js)
major=${version%%.*}; minor=${version#"$major"}; minor=${minor#.}
code=$((10#$major * 100 + 10#${minor:-0})) # 01.1 → 101, 02 → 200: it must grow with every release

rm -rf build
mkdir -p build/assets build/java build/classes
cp -r ../app build/assets/app
rm build/assets/app/sw.js # keeps web pages on a device; here the files are on it already
sed -i "s/__BUILD__/$build/" build/assets/app/js/config.js
sed -i 's|<p id="stuck">[^<]*</p>|<p id="stuck">Uygulama açılamadı. Play Store'"'"'da "Chrome" ve "Android System WebView" uygulamalarını güncelleyin. Kayıtlarınız durur.</p>|' build/assets/app/index.html
grep -q 'Android System WebView' build/assets/app/index.html

"$tools/aapt2" compile --dir res -o build/res.zip
link() { "$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -A build/assets --version-code "$code" --version-name "$version" "$@" build/res.zip; }
link -o build/plain.apk --java build/java
link -o build/debug.apk --debug-mode
find src build/java -name '*.java' -print0 | xargs -0 javac -Xlint:all -Werror --release 17 -classpath "$platform" -d build/classes
find build/classes -name '*.class' -print0 | xargs -0 "$tools/d8" --release --min-api 26 --lib "$platform" --output build
for kind in plain debug; do (cd build && zip -q "$kind.apk" classes.dex); done
"$tools/zipalign" -f 4 build/plain.apk build/site-tally-unsigned.apk
"$tools/zipalign" -f 4 build/debug.apk build/site-tally-test.apk
keytool -genkeypair -keystore build/throwaway.p12 -storepass throwaway -alias test -keyalg RSA -keysize 2048 -validity 30 -dname CN=test 2> /dev/null
"$tools/apksigner" sign --ks build/throwaway.p12 --ks-pass pass:throwaway build/site-tally-test.apk
echo "site-tally $version ($code), build $build: $(stat -c %s build/site-tally-unsigned.apk) bytes"
"$tools/aapt2" dump badging build/site-tally-unsigned.apk | grep -E "^(package|sdkVersion|targetSdkVersion|uses-permission|application-label:)"
