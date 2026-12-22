#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
BUILD_TOOLS="${BUILD_TOOLS:-$SDK_DIR/build-tools/35.0.0}"
PLATFORM_JAR="${PLATFORM_JAR:-$SDK_DIR/platforms/android-36/android.jar}"

AAPT2="$BUILD_TOOLS/aapt2"
D8="$BUILD_TOOLS/d8"
ZIPALIGN="$BUILD_TOOLS/zipalign"
APKSIGNER="$BUILD_TOOLS/apksigner"

for tool in "$AAPT2" "$D8" "$ZIPALIGN" "$APKSIGNER" "$PLATFORM_JAR"; do
    if [ ! -e "$tool" ]; then
        echo "Missing required Android SDK artifact: $tool" >&2
        exit 1
    fi
done

BUILD_DIR="$ROOT_DIR/build"
DIST_DIR="$ROOT_DIR/dist"
KEYSTORE="$BUILD_DIR/debug.keystore"
KEY_ALIAS="tanzanite-torch-hook"
KEY_PASS="android"

rm -rf "$BUILD_DIR/classes" "$BUILD_DIR/stubs" "$BUILD_DIR/test" "$BUILD_DIR/dex" "$BUILD_DIR/res_flat" "$BUILD_DIR/apk"
mkdir -p "$BUILD_DIR/classes" "$BUILD_DIR/stubs" "$BUILD_DIR/test" "$BUILD_DIR/dex" "$BUILD_DIR/res_flat" "$BUILD_DIR/apk" "$DIST_DIR"

# 1. Compile compile-only Xposed API stubs (NOT bundled into DEX).
javac --release 11 \
    -cp "$PLATFORM_JAR" \
    -d "$BUILD_DIR/stubs" \
    $(find "$ROOT_DIR/stubs" -name '*.java' | sort)

# 2. Compile module sources.
javac --release 11 \
    -cp "$PLATFORM_JAR:$BUILD_DIR/stubs" \
    -d "$BUILD_DIR/classes" \
    $(find "$ROOT_DIR/src" -name '*.java' | sort)

# 3. Compile and run host JVM unit tests for SysfsTorchBridge.
javac --release 11 \
    -cp "$BUILD_DIR/classes" \
    -d "$BUILD_DIR/test" \
    $(find "$ROOT_DIR/test" -name '*.java' | sort)
java -cp "$BUILD_DIR/classes:$BUILD_DIR/test" com.iprjkt.tanzanite.torchhook.SysfsTorchBridgeTest

# 4. Dex module classes only (never Xposed stubs).
"$D8" --min-api 33 --lib "$PLATFORM_JAR" --output "$BUILD_DIR/dex" \
    $(find "$BUILD_DIR/classes" -name '*.class' | sort)

# 5. Compile resources and link base APK with aapt2.
"$AAPT2" compile --dir "$ROOT_DIR/res" -o "$BUILD_DIR/res_flat/resources.zip"
"$AAPT2" link \
    -I "$PLATFORM_JAR" \
    --manifest "$ROOT_DIR/AndroidManifest.xml" \
    -A "$ROOT_DIR/assets" \
    --min-sdk-version 33 \
    --target-sdk-version 36 \
    -o "$BUILD_DIR/apk/unaligned.apk" \
    "$BUILD_DIR/res_flat/resources.zip"

# 6. Inject classes.dex into APK.
(cd "$BUILD_DIR/dex" && zip -q -u "$BUILD_DIR/apk/unaligned.apk" classes.dex)

# 7. Align APK.
"$ZIPALIGN" -f -p 4 "$BUILD_DIR/apk/unaligned.apk" "$BUILD_DIR/apk/aligned.apk"

# 8. Generate local signing key once (reused across rebuilds for seamless adb install -r).
if [ ! -f "$KEYSTORE" ]; then
    keytool -genkeypair -noprompt \
        -keystore "$KEYSTORE" \
        -storepass "$KEY_PASS" \
        -keypass "$KEY_PASS" \
        -alias "$KEY_ALIAS" \
        -keyalg RSA -keysize 2048 -validity 10000 \
        -dname "CN=TanzaniteTorchHook, OU=iprjkt, O=iprjkt, L=ID, S=ID, C=ID" >/dev/null 2>&1
fi

OUT_APK="$DIST_DIR/tanzanite-torch-lsposed.apk"
"$APKSIGNER" sign \
    --v4-signing-enabled false \
    --ks "$KEYSTORE" \
    --ks-key-alias "$KEY_ALIAS" \
    --ks-pass "pass:$KEY_PASS" \
    --key-pass "pass:$KEY_PASS" \
    --out "$OUT_APK" \
    "$BUILD_DIR/apk/aligned.apk"

"$APKSIGNER" verify "$OUT_APK"
(cd "$DIST_DIR" && sha256sum "$(basename "$OUT_APK")" > "$(basename "$OUT_APK").sha256")
echo "Built: $OUT_APK"
cat "$OUT_APK.sha256"
