# CSOROFLIX – Android TV / Google TV / Projektor Útmutató

Ez a dokumentáció a **CSOROFLIX** Android TV-s (televíziók, Chromecast with Google TV, Xiaomi Mi Box / TV Stick, Nvidia Shield, Android TV boxok és okosprojektorok) használatát és optimalizálásait ismerteti.

---

## 1. Platformjellemzők Android TV-n

- **Leanback és többképernyős manifest támogatás**: A `AndroidManifest.xml` tartalmazza a `LEANBACK_LAUNCHER` intent szűrőt, a 16:9 arányú `tv_banner` erőforrást (`res/drawable/tv_banner.png`), `<supports-screens>` képernyőméret-minősítőket (`small`/`normal`/`large`/`xlargeScreens`, `anyDensity="true"`), valamint `resizeableActivity="true"` és `faketouch required="false"` beállításokat.
- **Automatikus TV és projektor felismerés**: A `MainActivity.kt` automatikusan TV módba kapcsolja az UI-t, ha az eszköz `UI_MODE_TYPE_TELEVISION` módban fut, nincs érintőképernyője (`!FEATURE_TOUCHSCREEN`), vagy nagy fekvő HDMI/projektor kijelzőként azonosítható.
- **Aránytartó `AspectRatioFrameLayout` és `ConstraintLayout` + 5%-os overscan margó**: A `res/layout-television/` és `res/layout-xlarge/` nézetek százalékos `ConstraintLayout` `Guideline`-okkal (`0.05` / `0.95`) tartják a képszélektől távol az UI-t, a HTML5 és natív videólejátszó pedig középre igazított `AspectRatioFrameLayout` (`resize_mode="fit"`) konténerben jelenik meg (`720p`, `1080p`, `4K`, `21:9` felbontásokon is levágás nélkül).
- **Reszponzív több soros TV elrendezés**: Állandó, arányosan skálázódó bal oldali menü (az aktív menüpont `#FFB800` kapszulában), kompakt Hero-carousel és viewport-arányos poszterkártyák (`clamp()`), így minden képernyőméreten legalább **8 filmborító látható minimum 2 sorban** egyidejűleg.

---

## 2. Telepítés Android TV-re

### A) Hálózati ADB paranccsal (ajánlott fejlesztőknek)
1. A TV-n engedélyezze: *Beállítások → Rendszer → Névjegy → Build-szám* (7-szer megnyomva aktiválódik a fejlesztői mód), majd a *Fejlesztői beállítások* között a **Hálózati / ADB hibakeresést**.
2. Csatlakozzon a TV IP-címére és telepítse az APK-t:
   ```bash
   adb connect <TV_IP_CIME>:5555
   adb install -r dist/CSOROFLIX-android-v1.0.19.apk
   ```

### B) Fájlátvitellel (pl. Send Files to TV / LocalSend / USB pendrive)
1. Küldje át a `dist/CSOROFLIX-android-v1.0.19.apk` fájlt a TV-re.
2. Nyissa meg a TV-n egy fájlkezelőből (pl. *File Commander*, *X-plore*), és engedélyezze az ismeretlen alkalmazások telepítését.

### C) Automatikus Google Drive frissítés TV-n és takarítás
- A TV verzió is induláskor (valamint a **Névjegy → Frissítés ellenőrzése (Google Drive)** gombbal) ellenőrzi a Drive frissítési mappát, és újabb verzió esetén párbeszédablakban felajánlja a letöltést és telepítést távirányítóval is kezelhetően. Sikeres telepítés után (`UpdateManager.kt`) automatikusan törli a letöltött `.apk` telepítőfájlt.

---

## 3. Távirányítós kezelés és gombkiosztás

A térbeli fókuszkezelő motor (`navigation.js`) és az Android `MainActivity.kt` minden szabványos távirányító-billentyűt kezel:

| Távirányító gomb | Működés |
|---|---|
| **Fel / Le / Balra / Jobbra (D-pad)** | Lépkedés a bal oldali menü, Hero-gombok, carousel-pöttyök és több soros filmkártyák között; automatikus görgetés |
| **OK / Enter / Középső gomb** | Kijelölt film vagy menüpont megnyitása, lejátszás indítása |
| **Vissza (Back / Escape)** | Kilépés a teljes képernyős lejátszóból, modál bezárása, visszalépés az előző képernyőre (kezdőlapon kilépési megerősítés) |
| **Lejátszás / Szünet (Media Play/Pause)** | Natív lejátszóban lejátszás/szünet kapcsolása |
| **Előre- / Visszatekerés** | Natív ExoPlayerben ±30 mp ugrás (`Bal/Jobb` D-pad: ±10 mp) OSD visszajelzéssel |
| **Stop** | Lejátszás azonnali leállítása és pozíció mentése |
| **Színes gombok (Piros/Zöld/Sárga/Kék)** | Gyorshivatkozás: Keresés / Műfajok / Véletlen film / Kedvenceim |

- **Bal oldali menüs gyorsfunkciók**: Az **Elalvásidőzítő** (`15–120 perc`) és a **Gyerek mód** (`≤ 12` korhatár + felnőtt műfajszűrés, kikapcsoláshoz PIN-kód) közvetlenül a bal oldali TV-menüből is kapcsolható D-paddal.

---

## 4. Teljes képernyős lejátszás és adatvédelem TV-n

- **Videa és Indavideo filmek**: A beépített modern Android System WebView teljes képernyőn jeleníti meg a filmet immersive módban, harmadik feles sütikezeléssel (`CookieManager`) és átengedő `iframe-mode` felső gyorsgombokkal (`Forrás`, `Böngészőben`, `✕ Bezárás`).
- **Saját közvetlen videók (NAS / Jellyfin MP4/HLS)**: Ha a *Film hozzáadása* menüben közvetlen streamet ad meg, a hardveres gyorsítású **Media3 ExoPlayer** (`NativeVideoActivity`) játsza le teljes képernyőn.
- **Titkosítás és forrásszűrés**: Minden videólink és helyi felhasználói adat `AES-256-CTR + HMAC-SHA256` / `AndroidKeyStore` titkosítással tárolódik; az Android verzióban az Internet Archive kategória és források ki vannak kapcsolva.
