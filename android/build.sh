#!/usr/bin/env bash
# Compila l'APK senza Gradle: aapt2 + javac + d8 + apksigner.
# Uso: ANDROID_HOME=/percorso/sdk KS_PASS=password_chiave ./build.sh
#      (servono platforms;android-34 e build-tools;34.0.0 dell'SDK Android)
# La chiave di firma sta in keystore/verifica-ta.jks e NON va caricata su git.
# Per aggiornare l'app già installata serve la STESSA chiave: se manca ne viene
# creata una nuova, e l'APK risultante va installato dopo aver disinstallato il vecchio.
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:?imposta ANDROID_HOME}"
PASS="${KS_PASS:?imposta KS_PASS con la password della chiave di firma}"
BT="$SDK/build-tools/34.0.0"; JAR="$SDK/platforms/android-34/android.jar"
APP=app; OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/gen" "$OUT/classes" "$OUT/dex"

# L'interfaccia è la stessa della web app: copia i file da ../docs negli assets
rm -rf "$APP/assets"; mkdir -p "$APP/assets/icons"
cp ../docs/index.html ../docs/app.css ../docs/app.js ../docs/logic.js "$APP/assets/"
cp ../docs/icons/favicon.svg "$APP/assets/icons/"

"$BT/aapt2" compile --dir "$APP/res" -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/base.apk" -I "$JAR" --manifest "$APP/AndroidManifest.xml" \
  -A "$APP/assets" --java "$OUT/gen" "$OUT/res.zip" \
  --min-sdk-version 21 --target-sdk-version 34 --version-code 3 --version-name 1.2
javac -nowarn -source 8 -target 8 -bootclasspath "$JAR" -d "$OUT/classes" \
  $(find "$APP/src" "$OUT/gen" -name '*.java') 2>&1 | grep -v "warning" || true
"$BT/d8" --min-api 21 --lib "$JAR" --output "$OUT/dex" $(find "$OUT/classes" -name '*.class')
cp "$OUT/base.apk" "$OUT/unsigned.apk"
(cd "$OUT/dex" && zip -q -j ../unsigned.apk classes.dex)
"$BT/zipalign" -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

KS=keystore/verifica-ta.jks
if [ ! -f "$KS" ]; then
  mkdir -p keystore
  keytool -genkeypair -keystore "$KS" -alias verificata -keyalg RSA -keysize 2048 \
    -validity 10000 -storepass "$PASS" -keypass "$PASS" -dname "CN=Verifica TA CCI" >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$KS" --ks-pass env:KS_PASS --key-pass env:KS_PASS \
  --out VerificaTA-CCI.apk "$OUT/aligned.apk"
"$BT/apksigner" verify VerificaTA-CCI.apk && echo "OK -> $(pwd)/VerificaTA-CCI.apk"
