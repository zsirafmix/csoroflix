# CSOROFLIX – Linux (Ubuntu / Debian) Fejlesztői és Üzemeltetői Útmutató

Ez a dokumentáció a teljes projekt Linux alatti fordítását, tesztelését, indexelését, emulátoros ellenőrzését és eszközökre történő telepítését írja le.

---

## 1. Szükséges eszközök telepítése (Ubuntu / Debian)

```bash
sudo apt update
sudo apt install -y git python3 python3-pip nodejs npm openjdk-17-jdk imagemagick python3-pil
```

Android buildhez állítsa be az Android SDK-t (`android-app/local.properties` fájlban `sdk.dir=/utvonal/Android/Sdk`), és győződjön meg róla, hogy a Java 17 elérhető (a `scripts/build-android.sh` és az `android-app/gradle.properties` alapértelmezésben `/usr/lib/jvm/java-17-openjdk-amd64`-et használ).

---

## 2. Webes ellenőrzés és Python tesztek

A gyökérkönyvtárból futtatva:
```bash
./scripts/build.sh
```
Ez végrehajtja:
- Az összes `webos-app/js/*.js` és `admin/*.js` fájl szintaktikai ellenőrzését (`node --check`).
- A teljes Python tesztkészletet (`unittest discover -s tests`), beleértve az adatbázis-érvényességet, lapozási limitet (≤ 30 elem/oldal), titok-/kulcsmentességi vizsgálatot és indexelő egységteszteket.

---

## 3. Android & Android TV APK fordítása

```bash
./scripts/build-android.sh
```
A szkript lépései:
1. Szinkronizálja a `webos-app/` tartalmát az `android-app/app/src/main/assets/www/` mappába.
2. Lefuttatja a Gradle egységteszteket és debug APK fordítást (`./gradlew testDebugUnitTest assembleDebug`).
3. Kimásolja a kész csomagot ide: `dist/CSOROFLIX-android-v1.0.14.apk`, és legenerálja mellé a Google Drive OTA frissítési leírót (`dist/csoroflix-update.json` SHA-256 ellenőrzőösszeggel).

---

## 4. Python filmindexelő helyi futtatása

```bash
cd indexer
pip install -r requirements.txt
export TMDB_API_KEY="sajat_tmdb_kulcs"
python3 main.py --incremental
# Csak a meglévő adatbázis + demo-bundle.js újratitkosítása (AES-256-CTR + HMAC-SHA256):
python3 main.py --reseal-only
```
*Fontos:* API-kulcsokat kizárólag környezeti változóból vagy GitHub Secrets-ből olvassunk be, soha ne tegyük bele a forráskódba vagy a `database/` fájlokba! A `database/` filmadatai és linkjei (`CSRX1`) a `crypto_vault.py` segítségével titkosítva kerülnek kiírásra.

---

## 5. Tesztelés Android emulátorban és átküldés telefonra Linuxról

### Fej nélküli (headless) emulátor + képernyőkép
```bash
ANDROID_HOME=~/Android/Sdk ~/Android/Sdk/emulator/emulator -avd Pixel_8_Pro -no-snapshot -no-window -no-audio -gpu swiftshader_indirect &
~/Android/Sdk/platform-tools/adb wait-for-device
~/Android/Sdk/platform-tools/adb install -r dist/CSOROFLIX-android-v1.0.14.apk
~/Android/Sdk/platform-tools/adb shell am start -n hu.csoroflix.android/.MainActivity
~/Android/Sdk/platform-tools/adb exec-out screencap -p > screenshot.png
```

### Átküldés LocalSend CLI / HTTP v2 segítségével
Ha ugyanazon a Wi-Fi/LAN hálózaton van a telefon vagy Android TV (pl. `192.168.0.220:53317`), a helyi LocalSend Snap kliens tanúsítványával (`~/snap/localsend/43/.local/share/org.localsend.localsend_app/shared_preferences.json` `ls_security_context`) közvetlenül feltölthető a `dist/CSOROFLIX-android-v1.0.14.apk` proxy megkerülésével (`trust_env=False`).

### Google Drive OTA mappa frissítése (`gdrive` CLI)
```bash
gdrive mutate upload dist/CSOROFLIX-android-v1.0.14.apk --parent 1sb6fTBsNjdBmaJqBX0ezabYxKYKdoADA
gdrive mutate update <UPDATE_JSON_FILE_ID> dist/csoroflix-update.json
```

---

## 6. Helyi HTTP tesztelés böngészőben

```bash
python3 -m http.server 8080
```
- Alkalmazás: `http://localhost:8080/webos-app/index.html`
- Admin áttekintő: `http://localhost:8080/admin/index.html`

---

## 7. Asztali grafikus Indexelő Figyelő (PySide6 Monitor)

A helyi és GitHub Actions indexelő minden adatát, élő konzolját, futási naplóit, a teljes film-/forrásadatbázist, műfajstatisztikát és egy élő *száraz teszt* (Videa.hu kategóriaoldal-előnézet) nézetet kínáló grafikus alkalmazás indítása:

```bash
./scripts/run-monitor.sh
# vagy közvetlenül:
python3 indexer/monitor_gui.py
```

Előfeltétel: `PySide6` (`pip install PySide6`).

---

## 8. Indavideo.hu és YouTube (`@TE_MOZID`) / VideoCentrum filmindexelők

Az Indavideo nyilvános címkeoldalai (`teljes_film`, `magyar_szinkron`, `magyarul`, `magyar_film`, `magyar_feliratos`, `magyar_felirat`, `feliratos`, `hunsub`, `robots.txt` `Crawl-Delay: 10`), valamint a **YouTube Data API v3 / hivatalos `oEmbed`** és a **VideoCentrum** (`browse-*.html`, YouTube `/results` és `/feeds` scraping nélkül) segítségével automatikusan gyűjti az 50 percnél hosszabb magyar szinkronos/nyelvű és magyar feliratos mozifilmeket:

```bash
# Önálló teszt/futtatás:
python3 indexer/indavideo.py --limit 10 --min-minutes 50
python3 indexer/youtube_source.py --limit 10 --min-minutes 50

# Vagy a fő indexelő részeként:
python3 indexer/main.py --incremental --indavideo-limit 12 --youtube-limit 10
```
