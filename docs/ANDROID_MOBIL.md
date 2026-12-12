# CSOROFLIX – Android (Mobiltelefon és Tablet) Útmutató

Ez a dokumentáció a **CSOROFLIX** alkalmazás Android okostelefonokra és tabletekre vonatkozó telepítését, arculatát és használatát foglalja össze.

---

## 1. Rendszerkövetelmények

- **Operációs rendszer**: Android 7.0 (`API 24`) vagy újabb (ajánlott: Android 10–15).
- **Csomagazonosító**: `hu.csoroflix.android`
- **Hálózati kapcsolat**: Aktív internetkapcsolat a GitHub Pages katalógushoz (`https://zsirafmix.github.io/csoroflix/database/`), TMDB borítókhoz, valamint a **Videa.hu** és **Indavideo.hu** beágyazott videófolyamokhoz (és a Google Drive frissítésekhez).

---

## 2. Telepítés telefonra / tabletre és automatikus frissítés

### A) LocalSend segítségével (vezeték nélkül, helyi hálózaton)
1. Telepítse a **LocalSend** alkalmazást a telefonra/tabletre (Google Play / F-Droid).
2. Küldje át a `dist/CSOROFLIX-android-v1.0.19.apk` fájlt a számítógépről a telefon IP-címére.
3. Nyissa meg a beérkezett APK fájlt, és szükség esetén engedélyezze az *Ismeretlen forrásból szármózó alkalmazások telepítését* a LocalSend számára.

### B) ADB segítségével (USB kábellel)
1. Engedélyezze a telefonon a *Fejlesztői beállítások → USB hibakeresés* opciót.
2. Csatlakoztassa a készüléket a géphez, majd futtassa:
   ```bash
   adb install -r dist/CSOROFLIX-android-v1.0.19.apk
   ```

### C) Automatikus frissítés Google Drive-ról (`UpdateManager.kt`)
- Az alkalmazás minden induláskor (valamint a **Névjegy → Frissítés ellenőrzése (Google Drive)** gombbal kézzel is) ellenőrzi a megadott nyilvános Google Drive frissítési mappát (`csoroflix-update.json` / `.apk`).
- Újabb verzió esetén letölti az APK-t, ellenőrzi az SHA-256 lenyomatot, majd `PackageInstaller.Session` / `FileProvider` segítségével elindítja az Android telepítőjét. Sikeres frissítés után automatikusan törli a letöltött `.apk` és `.part` telepítőfájlokat (`cleanupStaleInstallers`).

---

## 3. Arculat, mobil kezelőfelület és oldalsó menü

- **Adaptív és monokróm appikon**: Támogatja a kerek (`round`), lekerekített négyzetes (`squircle`) és Android 13+ témázott monokróm ikonmegjelenítést.
- **Indítóképernyő (Splash Screen)**: `#0C111B` mély sötét háttér a CSOROFLIX kabalafigurával, arany filmszalag-motívummal és töltésjelzővel.
- **Rejthető oldalsáv (Drawer) Elalvásidőzítővel és Gyerek móddal**: Alapértelmezetten nem takarja a képernyőt; a bal felső menügomb megérintésével csúszik ki. Közvetlenül tartalmazza:
  - **Elalvásidőzítő** (`Kikapcsolva`, `15–120 perc`): az aktív visszaszámlálás látszik a menügomb címkéjén és a felső sávban; lejáratkor leállítja a lejátszást és elsötétíti a képernyőt.
  - **Gyerek mód (PIN-zárral)**: egy kattintással bekapcsolható (zöld kiemeléssel jelzi az aktív állapotot), korlátozza a megjelenítést `≤ 12` korhatárra és kiszűri a felnőtt műfajokat. A kikapcsolásához kéri a 4 számjegyű PIN-kódot (alapértelmezett: `0000`).
- **Keresés és navigáció**: Mobilon közvetlenül a telefon saját érintőbillentyűzete nyílik meg a keresőmezőben.
- **Többszörös kiemelés**: A Kezdőlapon a Hero-carousel pöttyökkel lapozható a kiemelt filmek között, alatta több vízszintes műfaj- és ajánlósor görgethető.

---

## 4. Teljes képernyős videólejátszás, GDPR-kezelés és biztonság

- **Videa.hu, Indavideo.hu és saját közvetlen streamek**: Az Android alkalmazásból az Internet Archive forrás és kategória el lett távolítva; a nyilvános katalógusból a Videa és az Indavideo (magyar hangos / magyar feliratos) források érhetők el (igény esetén a *Film hozzáadása* menüben saját helyi NAS/Jellyfin `.mp4` / `.m3u8` URL is felvehető).
- **GDPR-felugró ablak kattinthatósága**: A `MainActivity.kt` engedélyezi a normál és harmadik feles sütiket (`CookieManager.setAcceptThirdPartyCookies`), a beágyazott lejátszó pedig `iframe-mode` módban elrejti az alsó HUD-sávot és csak a jobb felső sarokban tart kompakt `Forrás`, `Böngészőben` és `✕ Bezárás` gombokat — így a beleegyező ablakok minden gombja gond nélkül érinthető.
- **Titkosítás (`AES-256-CTR + HMAC-SHA256` & `AndroidKeyStore`)**: Minden katalóguslink, `demo-bundle.js`, helyi előzmény/kedvenc/beállítás (`localStorage`) és natív frissítési metaadat titkosítva tárolódik az eszközön.
- **Automatikus teljes képernyő**: Film indításakor (`▶ LEJÁTSZÁS`) az alkalmazás automatikusan fekvő (`sensorLandscape`) tájolásra vált, elrejti a rendszer állapotsávjait (notch-területet is kihasználva), és a beágyazott lejátszót teljes viewportra feszíti.
- **Visszalépés**: A lejátszó bezárásakor vagy a telefon *Vissza* gombjával az app visszaáll normál tájolásra a filmadatlapra.
- **Beépített ExoPlayer (`NativeVideoActivity`)**: Saját hozzáadott `.mp4` / `.m3u8` közvetlen videókhoz hardveres gyorsítással, pozíciómentéssel és elalvásidőzítővel.
