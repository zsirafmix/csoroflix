# CSOROFLIX – Rendszerarchitektúra, API-korlátok és továbbfejlesztés

## 1. Háromrétegű felépítés

1. **Online filmindexelő (`indexer/`)**: GitHub Actions környezetben fut naponta egyszer magyar idő szerint hajnali ~03:00 órakor (`Europe/Budapest`, téli/nyári óraátállítással és cron-késésvédelemmel). Kizárólag szerveroldalon használja a `TMDB_API_KEY` és opcionális `VIDEA_OPENAPI_KEY` titkokat.
2. **Online filmkatalógus (`database/`)**: A GitHub Pages által HTTPS-en kiszolgált, lapozott (max. 24 elem/oldal), kis méretű JSON-fájlok gyűjteménye (`catalog.json`, `status.json`, `featured.json`, `latest.json`, `popular.json`, `genres.json`, `genres/<slug>/page-NNN.json`, `movies/<id>.json`, `search/index.json` + `search/chunks/*.json`).
3. **LG webOS alkalmazás (`webos-app/`)**: Kizárólag megjelenítésért, távirányítós navigációért, helyi profilokért (`localStorage`) és a hivatalos Videa beágyazott lejátszó vezérléséért felel. Nem végez webes feltérképezést.

## 2. Videa API és technikai korlátok dokumentációja

A `https://videa.hu/developers` hivatalos dokumentáció és a `player_api_v1.0.3.js` / `open_api_v1.0.2.js` alapján az alábbi tények és korlátok érvényesek:

1. **Videa OpenAPI (`open_api_v1.0.2.js`)**:
   - A `getCategoryVideos`, `getUserVideos` és `getProfileData` metódusok már nem támogatottak (*"API method no longer supported"*).
   - Működő végpontok: `video_data`, `search`, `channel_videos`, `tag_videos`, amelyekhez regisztrált OpenAPI kulcs és engedélyezett webhely-origin szükséges.
   - **Jogszerű alternatíva**: Az indexelő támogatja a hivatalos `robots.txt` szabályokat tiszteletben tartó nyilvános kategória/sitemap/oEmbed lekérdezést, valamint a kézzel vagy adminisztrátori GitHub Actions munkafolyamattal bővíthető `indexer/curated_links.json` listát.
2. **Videa PlayerAPI (`player_api_v1.0.3.js`) és webOS 4.x (`Chrome 53`) korlátozás**:
   - A `postMessage`-alapú vezérléshez (`playVideo`, `pauseVideo`, `seekTo`, `getCurrentTime`, `getDuration`, `getVersions`, `changeVersion`, `mute`/`unMute`) regisztrált `PlayerAPI` kulcs és a kulcshoz rendelt HTTPS domain szükséges.
   - **Fizikai készüléken igazolt korlátozás (`webOS TV Lite 4.4.3` / `linux/chrome 53.0.2785.34`)**: A Videa.hu beágyazott lejátszója (`https://videa.hu/player?v=...`) szerver/lejátszó oldalon elutasítja a `Chrome 53` motort (*„Az általad használt böngészőt [linux/chrome 53.0.2785.34] a Videa nem támogatja”*). A beépített `WebAppMgr` böngészőmotor a TV firmware részét képezi, külső alkalmazásból nem frissíthető, és a projekt biztonsági elvei alapján nem alkalmazunk User-Agent hamisítást vagy korlátozás-megkerülést.
   - **Megvalósított működő megoldás**:
     - Régebbi (`Chrome < 68`) TV-motor észlelésekor a `player.js` egyértelmű magyar nyelvű tájékoztatást jelenít meg, felajánlja a TV rendszerböngészőjében történő megnyitást (`com.webos.app.browser`) vagy a modern böngészős URL (`https://zsirafmix.github.io/csoroflix/webos-app/index.html`) használatát (PC-ről, telefonról, Android TV-ről, HDMI-ről vagy újabb webOS 5+/6+/22+ TV-ről).
     - Közvetlen MP4/HLS/WebM videóforrásokhoz (pl. saját NAS, Jellyfin, Internet Archive) a `player.js` natív HTML5 `<video>` lejátszást is támogat teljes egyéni távirányítós kezelőfelülettel, amely webOS 4.x alatt is közvetlenül működik.
     - Ha a PlayerAPI kulcs nincs megadva vagy az origin nem engedélyezett, az alkalmazás automatikusan elrejti a nem támogatott API-vezérlőgombokat (nincsenek működésképtelen gombok).

## 3. Továbbfejlesztési lehetőségek (moduláris bővítés)

A rendszer szétválasztott JSON-sémája miatt az alábbi bővítések az alapalkalmazás átírása nélkül hozzáadhatók:

- **Új videóforrások (Indavideo.hu, YouTube `@TE_MOZID`, VideoCentrum.hu, saját NAS/Jellyfin)**:
  - Az `indexer/` mappába illesztett `indavideo.py` (magyar szinkronos és magyar feliratos teljes filmek `robots.txt` / `Crawl-Delay: 10` betartásával) és `youtube_source.py` (hivatalos **YouTube Data API v3** `@TE_MOZID` csatornákhoz + **YouTube `oEmbed`** + szabályos **VideoCentrum** `browse-*.html` felfedezés, YouTube `/results` és `/feeds` scraping nélkül) adapterek ugyanazt a `sources[]` objektumsémát (`embed_url`, `stream_type`, `quality`, `language`, `subtitles`, `status`) állítják elő.
  - A `webos-app/js/player.js` a `sources[i].stream_type` és `provider` alapján eldönti, hogy Videa PlayerAPI-t, szabványos `iframe`-et (`https://embed.indavideo.hu/player/video/...` vagy `https://www.youtube.com/embed/...` `referrerpolicy="strict-origin-when-cross-origin"` beállítással, az Error 153 elkerüléséhez) vagy natív HTML5 `<video>` elemet indít. Az Internet Archive adaptert (`archive.py`) az Android/web kliensek már nem használják.
- **Android TV / Projektor / Web PWA reszponzivitás, `AspectRatioFrameLayout` & AdBlocker**:
  - Az `android-app/` natív Kotlin rétege (`MainActivity.kt`, `NativeVideoActivity.kt`, `AdBlocker.kt`) százalékos `ConstraintLayout` `Guideline`-okkal (`res/layout-television/`, `res/layout-xlarge/`, `5%` overscan biztonsági margó) és középre igazított `androidx.media3.ui.AspectRatioFrameLayout` (`resize_mode="fit"`) videókonténerrel biztosítja a levágás nélküli, aránytartó képet `720p`, `1080p`, `4K` és `21:9` megjelenítőkön.
  - A webes/PWA réteg (`webos-app/css/style.css`, `js/app.js`, `js/settings.js`) `clamp()` / `vw` / `vh` méretezéssel és 4 oszlopos mobilráccsal garantálja, hogy minden képernyőméreten legalább 8 filmborító jelenjen meg minimum 2 sorban; a `csoroflix.giraffeland.hu/api/stats.php` pedig cache-elt GeoIP, ISP, OS/böngésző és látogatói analitikát szolgál ki.
  - A beépített, szabványos **kliensoldali tartalom- és felugróablak-szűrő (`AdBlocker.kt`)** a `shouldInterceptRequest`, `shouldOverrideUrlLoading` és `onCreateWindow` WebView-kezelőkben blokkolja a harmadik feles reklám-/követődomaineket (`doubleclick.net`, `googlesyndication.com`, `adocean.pl`, `gemius.pl`, `adverticum.net`, `popads.net` stb.) és az engedély nélküli popup-átirányításokat fejléc- vagy identitáshamisítás nélkül, miközben a lejátszódomaineket és CMP GDPR ablakokat engedélyezi (a *Beállítások* nézetben kapcsolható).
- **Titkosítási réteg (`CSRX1` & `AndroidKeyStore`)**:
  - `indexer/crypto_vault.py`, `webos-app/js/crypto.js` (tiszta ES5) és `android-app/.../CryptoVault.kt` közös **AES-256-CTR + HMAC-SHA256** csomagformátummal (`CSRX1:<iv>:<hmac>:<ct>`) védi a `database/movies/*.json` forrásokat (`enc_payload`), a kártyalinkeket (`enc_links`), a `demo-bundle.js`-t és a `localStorage` felhasználói adatait.
  - Az Android kliens natív tárolását hardver/kulcstár-alapú `AndroidKeyStore` **AES-256-GCM** egészíti ki.
- **Google Drive OTA automatikus frissítő (`UpdateManager.kt`) & Telepítőfájl-takarítás**:
  - Az Android alkalmazás induláskor és a *Névjegy* képernyőről is lekérdezi a titkosított Drive mappa (`1sb6fTBsNjdBmaJqBX0ezabYxKYKdoADA`) publikus `embeddedfolderview` listáját és a `csoroflix-update.json` (`apkFileId`) leírót, áthidalja a Drive nagy fájlos vírusellenőrző figyelmeztetését (`confirm=t` / `download-form`), ellenőrzi a verziószámot, `PK` fejlécet és SHA-256 lenyomatot, majd Android **`PackageInstaller.Session`** (+ `FileProvider` tartalék és Samsung One UI `onResume` engedélyfolytatás) segítségével indítja a telepítést, sikeres frissítés után és induláskor pedig automatikusan törli a letöltött `.apk` / `.part` fájlokat (`cleanupStaleInstallers`).
- **Bal oldali menüs kényelmi és szülői vezérlők**:
  - Az **Elalvásidőzítő** globálisan is elérhető a főmenüből (lejáratkor bezárja a lejátszót és elsötétíti a képernyőt), a **Gyerek mód** pedig `≤ 12` korhatárra és gyerekbarát műfajokra szűr, kikapcsolása 4 jegyű PIN-kódhoz kötött.
- **Mobiltelefonos távvezérlés és QR-kódos párosítás**:
  - Opcionális WebSocket / Peer-to-Peer jelzőcsatornával bővíthető, amely a `CsoroflixNav` billentyű-eseményeit továbbítja anélkül, hogy az alapalkalmazás működéséhez külső szervert tenne kötelezővé.
- **Opcionális Supabase-szinkronizálás több TV között**:
  - A `webos-app/js/storage.js` rétege mögé opcionális szinkronizáló adapter kapcsolható (a helyi `localStorage` marad az elsődleges gyors tároló).
