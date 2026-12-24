#!/bin/bash
# Сборка APK без Android Studio. Нужны: apt install aapt apksigner zipalign dalvik-exchange, JDK.
# ANDROID_JAR — android.jar или org.robolectric:android-all (Maven Central). KEYSTORE — файл подписи (в git не класть).
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_JAR:?}" "${KEYSTORE:?}"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
mkdir "$W"/{gen,cls,t}
aapt2 compile --dir res -o "$W/res.zip"
aapt2 link -I "$ANDROID_JAR" --manifest AndroidManifest.xml --java "$W/gen" -0 arsc -o "$W/a.apk" "$W/res.zip"
javac -encoding UTF-8 -nowarn -source 8 -target 8 -d "$W/t" src/kz/pricewidget/OrderParser.java test/ParserTest.java
java -cp "$W/t" ParserTest
javac -encoding UTF-8 -nowarn -source 8 -target 8 -classpath "$ANDROID_JAR" -d "$W/cls" $(find src "$W/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=26 --output="$W/classes.dex" "$W/cls"
(cd "$W" && zip -q a.apk classes.dex)
zipalign -f 4 "$W/a.apk" "$W/b.apk"
apksigner sign --ks "$KEYSTORE" --ks-pass env:KS_PASS --min-sdk-version 26 --out cena-go.apk "$W/b.apk"
apksigner verify --verbose --min-sdk-version 26 cena-go.apk
