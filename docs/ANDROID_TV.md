# CSOROFLIX – Android TV / Google TV / Projektor Útmutató

Ez a dokumentáció a **CSOROFLIX** Android TV-s (televíziók, Chromecast with Google TV, Xiaomi Mi Box / TV Stick, Nvidia Shield, Android TV boxok és okosprojektorok) használatát és optimalizálásait ismerteti.

---

## 1. Platformjellemzők Android TV-n

- **Leanback támogatás**: A `AndroidManifest.xml` tartalmazza a `LEANBACK_LAUNCHER` intent szűrőt és az 16:9 arányú `tv_banner` erőforrást (`res/drawable/tv_banner.png`), így az alkalmazás megjelenik a TV főképernyőjén.
- **Automatikus TV felismerés**: A `MainActivity.kt` automatikusan TV módba kapcsolja az UI-t, ha az eszköz `UI_MODE_TYPE_TELEVISION` módban fut, **vagy** ha nincs érintőképernyője (`!FEATURE_TOUCHSCREEN`, pl. AOSP TV-boxok és projektorok esetén).
- **1920×1080-as TV elrendezés**: Állandó, áttekinthető bal oldali menü (`290px`, az aktív menüpont `#FFB800` kapszulában), kompaktabb Hero-carousel és optimális méretű poszterkártyák, hogy a filmek több sorban is jól láthatók és könnyen olvashatók legyenek a kanapéról.

---

## 2. Telepítés Android TV-re

### A) Hálózati ADB paranccsal (ajánlott fejlesztőknek)
1. A TV-n engedélyezze: *Beállítások → Rendszer → Névjegy → Build-szám* (7-szer megnyomva aktiválódik a fejlesztői mód), majd a *Fejlesztői beállítások* között a **Hálózati / ADB hibakeresést**.
2. Csatlakozzon a TV IP-címére és telepítse az APK-t:
   ```bash
   adb connect <TV_IP_CIME>:5555
   adb install -r dist/CSOROFLIX-android-v1.0.7.apk
   ```

### B) Fájlátvitellel (pl. Send Files to TV / LocalSend / USB pendrive)
1. Küldje át a `dist/CSOROFLIX-android-v1.0.7.apk` fájlt a TV-re.
2. Nyissa meg a TV-n egy fájlkezelőből (pl. *File Commander*, *X-plore*), és engedélyezze az ismeretlen alkalmazások telepítését.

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

---

## 4. Teljes képernyős lejátszás TV-n

- **Videa filmek**: A beépített modern Android System WebView teljes képernyőn jeleníti meg a filmet immersive (rendszersáv-mentes) módban; az alkalmazás saját felső/alsó vezérlősávja néhány másodperc után elhalványul.
- **Saját közvetlen videók (NAS / Jellyfin MP4/HLS)**: Ha a *Film hozzáadása* menüben közvetlen streamet ad meg, a hardveres gyorsítású **Media3 ExoPlayer** (`NativeVideoActivity`) játsza le teljes képernyőn.
- **Internet Archive forrás nélkül**: Az Android verzióban az Internet Archive kategória és források ki vannak kapcsolva.
