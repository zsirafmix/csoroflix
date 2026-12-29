# CSOROFLIX – Változásnapló (Changelog)

## [1.0.26] – 2026-12-29

- **„Belső kurzor” azonnali aktiválása és HUD-eltüntetés javítása ([player.js](webos-app/js/player.js), [MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt))**:
  - Javítva a `btnTopIframe.onclick` hibája (`showHud()` azonnal visszanyitotta a HUD-ot a kurzor aktiválása után), így a **Belső kurzor** gombra kattintva a HUD azonnal eltűnik, és akadálytalanul megjelenik a virtuális mutató.
  - Videa iframe indításakor TV/Androidon alapból a kiemelt **Belső kurzor** gomb kapja a fókuszt (az alsó `SZÜNET` helyett is **Belső kurzor** felirat szerepel nem-YouTube iframe módban), rejtett HUD-nál (`hud-hidden`) pedig a Bal/Jobb/Le/OK gombok nem töltik újra az iframe-et (`seekDelta`), hanem közvetlenül bekapcsolják a **Belső kurzort** Androidon (Felfelé: HUD megnyitása).
  - A `VirtualCursorOverlayView` `ConstraintLayout` kényszerekkel (`elevation = 200f`), nyíl alakú mutatóval + arany gyűrűvel, pontosan a `lejátszó indítása` gomb fölötti kezdőpozícióval (`0.44, 0.635`) és túlpásztázás-biztos felső információs csíkkal frissítve.

## [1.0.25] – 2026-12-28

- **Natív „Belső kurzor” (Virtuális D-pad mutató) Android TV-re és projektorra ([MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt), [player.js](webos-app/js/player.js), [index.html](webos-app/index.html))**: A Videa korhatáros/nyugalom megzavarására figyelmeztető belső gombjai (`lejátszó indítása`, `következő tartalomra`) `<a class="disturbing-content-panel-button">` elemek `href` és `tabindex` nélkül, ezért „keypad” módban az Android WebView alapból nem tud rájuk lépni. Mostantól a lejátszóban a **Belső kurzor** megnyitásakor natív arany virtuális mutató (`VirtualCursorOverlayView`) jelenik meg középtájt, amely távirányító nyilaival mozgatható, **`OK`** gombjával valódi érintéses kattintást küld (`MotionEvent`) az iframe gombjaira, a **Vissza** gombbal pedig visszatér a HUD-ba.
- **Kompakt lejátszó vezérlősáv és jelzőszöveg ([style.css](webos-app/css/style.css), [player.js](webos-app/js/player.js))**: Iframe módban a felső és alsó gombsorok kompaktabbak lettek (nem csúszik le alul a `LEÁLLÍTÁS` gomb projektoron), és a filmcímsor jelzi a *„Belső gombokhoz: Belső kurzor”* lehetőséget.

## [1.0.24] – 2026-12-27

- **Oldalsáv, Beállítások és Filmadatlap D-pad navigáció javítása ([navigation.js](webos-app/js/navigation.js), [app.js](webos-app/js/app.js))**:
  - Az oldalsávban (`Kezdőlap`–`Kilépés`) a Fel/Le nyilak többé nem ugranak át alul/felül a jobb oldali filmkártyákra, a tartalmi részen pedig Fel/Le irányba nem ugrik vissza véletlenül a bal oldali menübe (pl. a `Filmnézési statisztikák` blokk felett).
  - A **Beállítások** megnyitásakor a fókusz azonnal átkerül a jobb oldali vezérlőkre (`Fő profil`), a szövegbeviteli mezőkön (`Új profil neve...` stb.) pedig nem nyílik meg automatikusan az androidos képernyő-billentyűzet puszta áthaladáskor – csak az `OK`/`Enter` gomb lenyomására.
  - A filmadatlapon és a beállítási sorokban sor- és fedésalapú térbeli súlyozás javítja a Jobbra/Balra és Fel/Le lépést (pl. `FOLYTATÁS` után Jobbra lépve nem ugrik le az alatta lévő szélesebb gombra).
- **Lejátszó felső gyorsmenü és Videa belső vezérlés javítása ([player.js](webos-app/js/player.js), [MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt))**:
  - Iframe-es lejátszás közben eltávolítva a rejtő `.hidden` osztály a `#playerTopQuickActions` sávról, így a távirányítóval Felfelé lépve közvetlenül elérhető a `Nagyítás: Alap`, `Belső vezérlés`, `Keresés Videa-n`, `Böngészőben` és a `✕ Bezárás` gomb is.
  - A **Belső vezérlés** aktiválásakor a HUD elrejtőzik, az Android `WebView` + `iframe` megkapja a valós D-pad fókuszt (pl. a Videa 18+ „Figyelem! / lejátszás indítása” gombjának megnyomásához távirányítóval is), a **Vissza** gomb elsőre visszahozza a lejátszó HUD-ot, másodjára pedig kilép a főmenübe.

## [1.0.23] – 2026-12-25

- **Törölt Videa / VideaKid („Törölt videó! (1000)”) források pontos felismerése és szűrése ([validator.py](indexer/validator.py), [catalog_generator.py](indexer/catalog_generator.py), [main.py](indexer/main.py), [daily-update.yml](.github/workflows/daily-update.yml))**: A Videa beágyazó `/player?v=` URL törölt videók esetén is HTTP `200`-zal válaszol hibaszöveg nélkül (a `"Törölt videó! (1000)"` csak kliensoldalon a `/player/xml` válaszból derül ki), így a korábbi ellenőrző nem vette észre a törölt feltöltéseket. Mostantól a validátor a nyilvános `/videok/` oldalt (`watch_url`) és teljes HTML-t is ellenőrzi (`A keresett videó nem található a rendszerünkben.` / `<title>Videó feltöltés` meta-hiány), azonnal inaktiválja a törölt forrásokat, a katalógusgenerátor pedig kiszűri az `unavailable` tükröket az aktív adatlapokról; napi ellenőrzési keret `60 → 250`.
- **Élő adatbázis-takarítás és lejátszóoldali „Keresés Videa-n” vészgomb ([player.js](webos-app/js/player.js), [index.html](webos-app/index.html), [AdBlocker.kt](android-app/app/src/main/java/hu/csoroflix/android/AdBlocker.kt))**: Mind a 3 492 forrás átvizsgálásával kiszűrve 213 törölt/hibás Videa és VideaKid forrás (`3 031` aktív működő film), a kliens automatikusan átugorja az `unavailable` forrásokat, Androidon a `videakid.hu` is engedélyezett hoszt az `AdBlocker`-ben, a lejátszó HUD/hiba képernyőjén pedig közvetlen **Keresés Videa-n** gomb nyit új vagy élő feltöltést az adott film címére.

## [1.0.22] – 2026-12-18

- **OK.ru magyar nyelvű filmek integrációja ([okru.py](indexer/okru.py), [main.py](indexer/main.py), [validator.py](indexer/validator.py), [doctor.py](indexer/doctor.py))**: Új modul az `ok.ru/video/<id>` OpenGraph/metaadat-kinyerésére és tartós kurzorral (`okru_cursor.json`) vezérelt ajánló-bejárására (BFS *snowball crawling*), szigorú magyar nyelvű/feliratos és `>= 50` perces filmhossz-szűréssel, valamint törölt/blokkolt `ok.ru/videoembed/<id>` ellenőrzéssel.
- **OK.ru lejátszó és Android WebView AdBlocker támogatás ([player.js](webos-app/js/player.js), [app.js](webos-app/js/app.js), [AdBlocker.kt](android-app/app/src/main/java/hu/csoroflix/android/AdBlocker.kt))**: Az `ok.ru/videoembed/<id>` források beágyazott `iframe` módban játszhatók le (`autoplay=1`), az Android `AdBlocker` engedélyezi az `ok.ru`, `okcdn.ru`, `mycdn.me`, `odnoklassniki.ru` és `cdn-vk.ru` CDN-hosztokat miközben szűri a külső hirdetési tracker-eket, az Admin statisztikákban pedig külön `OK.ru` forrásnévként jelenik meg.

## [1.0.21] – 2026-12-17

- **Facebook csoport gomb cseréje Discord csatornára ([index.html](webos-app/index.html), [style.css](webos-app/css/style.css), [app.js](webos-app/js/app.js), [MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt))**: A régi FB csoport gomb helyett mostantól közvetlenül a Discord csatorna (`https://discord.com/invite/Y4k8C3bYBf`) nyílik meg az oldalsávból Discord-ikonnal és arculattal, Androidon a rendszerböngészőben/Discord alkalmazásban.
- **Frissítési értesítő (`csoroflix-update.json`)**: A Google Drive frissítési felugró ablakban közvetlenül jelzi, hogy a Facebook csoportot megszüntették/kinyírták, de a közösség már a Discord csatornán érhető el.

## [1.0.20] – 2026-12-13

- **Műfajok nézet jobb oldali oszlop darabszám javítása ([app.js](webos-app/js/app.js), [style.css](webos-app/css/style.css))**: A Műfajok oldalon a régi 136px-es `.movies-grid` + fix `min-width: 320px` gombok helyett reszponzív `.genres-btn-grid` rács és külön `.genre-hub-count` jelvény (`db`) került be, így böngészőben, Android TV-n és mobilon egyaránt minden oszlopban teljes egészében látszik a filmek darabszáma vágás nélkül.
- **Telefonos TV-távirányító „TV-n indítás” javítása ([player.js](webos-app/js/player.js), [app.js](webos-app/js/app.js), [remote.js](webos-app/js/remote.js), [RemoteControlServer.kt](android-app/app/src/main/java/hu/csoroflix/android/RemoteControlServer.kt))**: Javítva a hiányzó `CsoroflixPlayer.closePlayer()` metódus (amely miatt a telefonról küldött filmindítás, TV-keresés és főmenübe váltás meghiúsult, miközben az irány/OK/hangerő gombok működtek), hozzáadva a néma lejátszó-bezárás filmváltáskor, a `togglePlayPause` szünet/indítás támogatása, a böngészős `fetch` + CORS támogatás és a keresési visszajelzés.

## [1.0.19] – 2026-12-12

- **TV kereső OK-gomb, billentyűzet-elrendezés és KERESÉS gomb ([navigation.js](webos-app/js/navigation.js), [search.js](webos-app/js/search.js), [style.css](webos-app/css/style.css))**: A TV-s keresőben az `OK`/`Enter` lenyomása többé nem dob vissza a főmenübe (a `Kezdőlap` oldalsáv gomb helyett a `#viewContainer`-en belüli fókusz marad aktív, az `<input>` mezőn az `Enter` elindítja a keresést). A képernyő-billentyűzet 12 oszlopos fix rácsba rendeződött (`vk-grid` + `vk-actions-grid`) szétcsúszás nélkül, közvetlen **KERESÉS** gombbal a keresőmező mellett és a billentyűzet műveleti sorában.
- **Teljes képernyős, káva-nélküli videólejátszás TV-n és projektoron ([MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt), [style.css](webos-app/css/style.css))**: Az Android TV `0.05..0.95` overscan biztonsági margó immár csak a menü- és katalógusnézetekre vonatkozik; videólejátszás közben (`isPlayerOverlayActive || isPlayerFullscreenActive`) dinamikusan `0.0..1.0` teljes képernyőre nyílik, megszüntetve a körkörös fekete kávát.
- **Távirányító (D-pad) átvétel, nagyítás és beletekerés lejátszás közben ([MainActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/MainActivity.kt), [player.js](webos-app/js/player.js), [index.html](webos-app/index.html))**: Lejátszás közben az Android `dispatchKeyEvent` továbbítja a nyilakat és az `OK` gombot a lejátszó HUD-jának a kereszt-domain `iframe`-ek helyett (szükség esetén a „Belső vezérlés” kapcsolóval átadható a fókusz), működik az alsó vezérlősáv `iframe-mode` esetén is (`-30 mp` / `-10 mp` / `+10 mp` / `+30 mp` tekerés), valamint elérhető a 3 fokozatú **Nagyítás** (`Alap` / `Közepes` / `Teljes`).

## [1.0.18] – 2026-12-10

- **Kezelőfelület méretezés & Chrome 66 kompatibilitás**: A `--ui-scale` (`0.85` / `1.0` / `1.2`) szorzó minden TV, projektor és mobil felületi elemre (`nav-item`, gombok, borítók, fejlécek, kereső) kiterjesztve Chrome 66+ kompatibilis `calc()` formulákkal; ellenőrizve a Beállítások menü minden eleme (automatikus elsötétítés időzítő azonnali frissítése, üres profilnév visszajelzés, energiatakarékos hero-megállítás, oldalsáv témázása).
- **Wanbo Dali 1 (Chrome 66) & külső böngészős indítás**: Ha a beágyazott motor nem támogatja a lejátszást (pl. Chrome < 68 vagy lejátszási hiba), hibaüzenet helyett közvetlenül böngészőben nyílik a film linkje, és lezárul a háttérlejátszó.
- **Vissza gomb, film vége és megszakítás → Főmenü**: Minden eszközön (Android TV, projektor, mobil, web/PWA, Natív ExoPlayer) film vége, leállítás vagy Vissza gomb (`KEYCODE_BACK`, `ESCAPE`, `BUTTON_B`, `NAVIGATE_PREVIOUS`) esetén közvetlenül a főmenübe tér vissza az alkalmazás.

## [1.0.17] – 2026-12-09

### Android TV, Projektor és Többképernyős Megjelenítés
- **Aránytartó videólejátszó konténer**: A natív `PlayerView` ([activity_native_video.xml](android-app/app/src/main/res/layout/activity_native_video.xml)) és a beágyazott HTML5 fullscreen videó ([activity_main.xml](android-app/app/src/main/res/layout/activity_main.xml)) középre igazított `androidx.media3.ui.AspectRatioFrameLayout` (`resize_mode="fit"`) alá került; [NativeVideoActivity.kt](android-app/app/src/main/java/hu/csoroflix/android/NativeVideoActivity.kt) az `onVideoSizeChanged` eseményre állítja a forrás képarányát. A webes lejátszóban a `.player-frame-host` flex központosítást, `object-fit: contain`-t és 16:9 aránytartást kapott.
- **Százalékos elrendezés és TV-specifikus layoutok**: A fix `dp`/`px` méretek és erőltetett `1920x1080` viewport helyett százalékos `ConstraintLayout` `Guideline`-ok (`layout-television/`, `layout-xlarge/`) és viewport-arányos CSS léptek életbe.
- **5%-os biztonsági overscan margó és TV/projektor detektálás**: TV-n és projektoron (`0.05` / `0.95` ConstraintLayout irányvonalak, illetve weben `body.tv-mode:not(.android-app) .app-shell { padding: 2.5vh 2.5vw; }`) a felület szélei nem lógnak le a képernyőről.
- **Minimum 8 borító 2+ sorban minden felbontáson**: Igazolva `1280×720` (720p), `1920×1080` (1080p), `2560×1080` (21:9), `3840×2160` (4K) és `390×844` (mobil) nézeteken vágás és vízszintes túlcsordulás nélkül.

### Katalógus, Indexelés és Címjavítás
- **Teljes VideaKid.hu visszatöltés**: Beépítettük a `videakid.hu/` főoldalt, a `.video-item` kártyaszelektálást és a forgó oldalkurzort (`indexer/state/videakid_cursor.json`). Több száz kategóriaoldal feldolgozásával **407 új VideaKid film** került be (köztük több Scooby-Doo! film is; összesen 2 580 aktív film, ebből 930 VideaKid-forrás).
- **Álcázott filmcímek tisztítása**: Javított `NOISE_PATTERNS` szóhatárok (`Hush`, `Hulla-jó`) és bővített karakternormalizálás (`_deobfuscate_hyphen_and_digit_word()`, `normalize_obfuscated_text()` – pl. `D-ó0r-a, k-a1l-a2n-d3r-a f-e4l` → `Dóra, kalandra fel`), több mint 100 meglévő cím helyreállításával.

### Admin Analitika és Android OTA Takarítás
- **Bővített IP- és eszközanalitika ([stats.php](webos-app/api/stats.php), [app.js](webos-app/js/app.js))**: Cache-elt GeoIP lekérdezés (ország, régió, város, GPS, időzóna, ISP/AS, mobilnet/VPN-proxy/hosting), `User-Agent` (OS, böngésző, modell) és `Accept-Language` elemzés, valamint IP-nkénti legutóbbi filmindítások és keresések.
- **Telepítőfájl törlése telepítés után ([UpdateManager.kt](android-app/app/src/main/java/hu/csoroflix/android/UpdateManager.kt))**: A `PackageInstaller.STATUS_SUCCESS` után és induláskor automatikusan törli a letöltött `.apk` / `.part` telepítőfájlokat.

---

## [1.0.16] – 2026-12-08

- **Piros Támogatás gomb és részletes támogatói nézet** PayPal linkkel + QR-kóddal közvetlenül a Kezdőlap gomb alatt.
- **Kék FB csoport gomb** a CSOROFLIX Facebook közösség közvetlen megnyitásához.
- **Egyszerűsített oldalsáv**: felesleges menüpontok kivezetése.
- **Admin statisztikai nézet & IP-alhálózat elemzés** (`api/stats.php` és `renderAdminView`).
- **Továbbfejlesztett VideaKid indexelés** és többképernyős reszponzív igazítások.
- **Drive OTA frissítő** pontos APK-fájlnév egyezés és `apkFileId` támogatás.

---

## [1.0.15] – 2026-12-07

- **VideaKid.hu** gyerek- és családi filmek integrálása.
- **Támogatás** nézet PayPal QR-kóddal.
- **Web / PWA verzió (`web-pwa` ág)** élesítése a `csoroflix.giraffeland.hu` domainen.

---

## [1.0.14] – 2026-12-06

- **Android TV / Mobil / Web / Chrome & Edge bővítmény** egyesített kiadás (LIVE 10 csatorna, Wi-Fi TV távirányító, Doctor minőségjelzés, Gyerekzár, AdBlock, `CSRX1` titkosítás).
