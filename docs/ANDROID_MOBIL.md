# CSOROFLIX – Android (Mobiltelefon és Tablet) Útmutató

Ez a dokumentáció a **CSOROFLIX** alkalmazás Android okostelefonokra és tabletekre vonatkozó telepítését, arculatát és használatát foglalja össze.

---

## 1. Rendszerkövetelmények

- **Operációs rendszer**: Android 7.0 (`API 24`) vagy újabb (ajánlott: Android 10–15).
- **Csomagazonosító**: `hu.csoroflix.android`
- **Hálózati kapcsolat**: Aktív internetkapcsolat a GitHub Pages katalógushoz (`https://zsirafmix.github.io/csoroflix/database/`), TMDB borítókhoz és a Videa beágyazott videófolyamokhoz.

---

## 2. Telepítés telefonra / tabletre

### A) LocalSend segítségével (vezeték nélkül, helyi hálózaton)
1. Telepítse a **LocalSend** alkalmazást a telefonra/tabletre (Google Play / F-Droid).
2. Küldje át a `dist/CSOROFLIX-android-v1.0.3.apk` fájlt a számítógépről a telefon IP-címére.
3. Nyissa meg a beérkezett APK fájlt, és szükség esetén engedélyezze az *Ismeretlen forrásból származó alkalmazások telepítését* a LocalSend számára.

### B) ADB segítségével (USB kábellel)
1. Engedélyezze a telefonon a *Fejlesztői beállítások → USB hibakeresés* opciót.
2. Csatlakoztassa a készüléket a géphez, majd futtassa:
   ```bash
   adb install -r dist/CSOROFLIX-android-v1.0.3.apk
   ```

---

## 3. Arculat és mobil kezelőfelület

- **Adaptív és monokróm appikon**: Támogatja a kerek (`round`), lekerekített négyzetes (`squircle`) és Android 13+ témázott monokróm ikonmegjelenítést.
- **Indítóképernyő (Splash Screen)**: `#0C111B` mély sötét háttér a CSOROFLIX kabalafigurával, arany filmszalag-motívummal és töltésjelzővel.
- **Rejthető oldalsáv (Drawer)**: Alapértelmezetten nem takarja a képernyőt; a bal felső menügomb megérintésével csúszik ki.
- **Keresés és navigáció**: Mobilon közvetlenül a telefon saját érintőbillentyűzete nyílik meg a keresőmezőben.
- **Többszörös kiemelés**: A Kezdőlapon a Hero-carousel pöttyökkel lapozható a kiemelt filmek között, alatta több vízszintes műfaj- és ajánlósor görgethető.

---

## 4. Teljes képernyős videólejátszás és adatforrások

- **Kizárólag Videa / saját közvetlen streamek**: Az Android alkalmazásból az Internet Archive forrás és kategória el lett távolítva; a nyilvános katalógusból a Videa-forrású filmek érhetők el (igény esetén a *Film hozzáadása* menüben saját helyi NAS/Jellyfin `.mp4` / `.m3u8` URL is felvehető).
- **Automatikus teljes képernyő**: Film indításakor (`▶ LEJÁTSZÁS`) az alkalmazás automatikusan fekvő (`sensorLandscape`) tájolásra vált, elrejti a rendszer állapotsávjait (notch-területet is kihasználva), és a Videa beágyazott lejátszót teljes viewportra feszíti.
- **Visszalépés**: A lejátszó bezárásakor vagy a telefon *Vissza* gombjával az app visszaáll normál tájolásra a filmadatlapra.
- **Beépített ExoPlayer (`NativeVideoActivity`)**: Saját hozzáadott `.mp4` / `.m3u8` közvetlen videókhoz hardveres gyorsítással, pozíciómentéssel és elalvásidőzítővel.
