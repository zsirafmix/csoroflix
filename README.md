# CSOROFLIX – Magyar nyelvű Filmadatbázis és Streaming Kliens (Android, Android TV & Web)

Teljesen magyar nyelvű, nulla forintos üzemeltetési költségű filmkatalógus- és videólejátszó ökoszisztéma **Android telefonokra, tabletekre, Android TV / Google TV / projektor készülékekre, webböngészőkre (PWA) és Chrome/Edge bővítményekre**, előre feldolgozott titkosított JSON-háttérrel.

- **Élő Web / PWA alkalmazás**: [https://csoroflix.giraffeland.hu/](https://csoroflix.giraffeland.hu/) (`web-pwa` ág)
- **Változásnapló**: [CHANGELOG.md](CHANGELOG.md)

---

## Fő jellemzők és arculat

- **Egységes CSOROFLIX arculat**:
  - Színpaletta: `#0C111B` mély sötét háttér, `#202B3D` kártyák és panelek, `#FFB800` aranysárga gombok és kiemelések, piros **Támogatás** (PayPal QR + link) és kék **FB csoport** gomb, `#FFFFFF` magas kontrasztú szöveg és vonalas ikonok.
  - Napszemüveges csapó kabalalogó (SVG + Android adaptív/monokróm ikon + 16:9 Android TV banner).
  - Dedikált **Indítóképernyő (Splash Screen)** az alkalmazás betöltése alatt.
- **Minden kijelzőre arányosan skálázott TV, projektor és mobil UI (`hu.csoroflix.android` + Web PWA)**:
  - **Mobil & Tablet**: Rejthető bal oldali fiókmenü (drawer), 4 oszlopos kártyarács (legalább 8 borító 2+ sorban), natív érintőbillentyűzetes kereső, filmindításkor automatikus fekvő teljes képernyő.
  - **Android TV / Google TV / Projektor**: Leanback banner, `<supports-screens>` támogatás, dedikált `layout-television/` és `layout-xlarge/` `ConstraintLayout` nézetek **5%-os biztonsági overscan margóval**, középre igazított aránytartó `AspectRatioFrameLayout` videólejátszóval (`720p`, `1080p`, `4K`, `21:9`), teljes **D-pad / távirányító** támogatás, automatikusan változó Hero-ajánló és minden felbontáson min. 8 poszterkártya min. 2 sorban.
- **Legális WebView reklám- és felugró ablak blokkoló (`AdBlocker.kt`)**:
  - Kliensoldali (böngészőpajzs jellegű) szűrő az Android alkalmazásban: szűri az ismert harmadik feles reklám-/követődomaineket (`doubleclick.net`, `googlesyndication.com`, `adocean.pl`, `gemius.pl`, `adverticum.net`, `popads.net` stb.), letiltja az automatikus reklám felugró ablakokat (`onCreateWindow`) és főkeret-átirányításokat, miközben a lejátszókat és GDPR ablakokat működőképesen tartja (a *Beállítások* menüből bármikor kapcsolható).
- **Bal oldali menüből elérhető kényelmi, közösségi és szülői funkciók**:
  - **Támogatás & FB csoport**: közvetlen PayPal támogatói nézet söröskorsós/QR-kódos hivatkozással, valamint közösségi Facebook-csoport megnyitás.
  - **Elalvásidőzítő (`15–120 perc`)**: globális időzítő a menüsávból, lejáratkor automatikusan leállítja a filmet és elsötétíti a kijelzőt.
  - **Gyerek mód (PIN-záras)**: egy gombnyomásra csak a gyerekbarát műfajokat és `≤ 12` korhatárú filmeket engedi látszani; a kikapcsoláshoz 4 számjegyű PIN-kód szükséges (alapértelmezett: `0000`).
- **Teljes képernyős lejátszás, források és cím-tisztítás**:
  - Támogatott források: **Videa.hu**, **VideaKid.hu** (teljes főoldal + animáció/mese/természet/báb kategóriák), **Indavideo.hu**, valamint **YouTube (`@TE_MOZID`, YouTube Data API v3 + hivatalos `oEmbed`)** és **VideoCentrum (`videocentrum.hu`)** nyilvános beágyazható források (magyar szinkronos és magyar feliratos teljes mozifilmek), illetve opcionális közvetlen `.mp4`/`.m3u8` streamek (**az Internet Archive forrás az Android verzióból ki lett véve**).
  - Automatikus álcázott karakter- és zajtisztítás a filmcímekben (`videa.py`: pl. kötőjeles/számos zavarjelek és szimbolikus helyettesítések javítása).
  - Beépített harmadik feles sütikezelés (`CookieManager`), aránytartó konténer és `3,5 mp` után automatikusan eltűnő `iframe-mode` felső gyorsmenü, továbbá indításkor automatikus teljes képernyő a beágyazott lejátszásnál és natív **Media3 ExoPlayer** esetén is.
- **Teljes link- és adattitkosítás (`AES-256-CTR + HMAC-SHA256` & `AndroidKeyStore`)**:
  - Minden filmforrás (`watch_url`, `embed_url`, `vcode`, borítólinkek) a `database/` és `demo-bundle.js` állományokban, a helyi `localStorage` adatok, valamint az Android natív beállítások/frissítési adatok is titkosítva tárolódnak (`CSRX1` és `AndroidKeyStore` `AES-256-GCM`).
- **Automatikus Android frissítés Google Drive-ról + telepítő-takarítás**:
  - Induláskor (és a *Névjegy* képernyőről kézzel is) ellenőrzi a kijelölt Google Drive frissítési mappát (`csoroflix-update.json` / `.apk`), letölti a fájlt (Drive vírusfigyelmeztető oldal `confirm=t` / `download-form` kezeléssel és SHA-256 ellenőrzéssel), majd Android **`PackageInstaller.Session`** segítségével telepíti, sikeres telepítés után pedig automatikusan törli a letöltött `.apk` és `.part` telepítőfájlokat (`UpdateManager.cleanupStaleInstallers()`).
- **Webes & Admin statisztikai központ (`api/stats.php`)**:
  - Online / napi aktív eszközök, platform- és verziómegoszlás, valamint részletes IP- és GeoIP/ISP/eszköz-analitika (ország, régió, város, GPS, időzóna, ISP, mobilhálózat/VPN-proxy jelzés, OS, böngésző, IP-nkénti legutóbbi filmek és keresések).
- **Nulla forintos felhős háttérrendszer**: GitHub Actions (`daily-update.yml`) + GitHub Pages (`database/`) + TMDB gazdagítás.

---

## Dokumentáció operációs rendszerek szerint

| Platform / OS | Útmutató | Tartalom |
|---|---|---|
| **Android (Telefon & Tablet)** | [docs/ANDROID_MOBIL.md](docs/ANDROID_MOBIL.md) | APK telepítés (LocalSend / ADB), mobil drawer, érintőfelület, teljes képernyős lejátszás |
| **Android TV / Google TV / Projektor** | [docs/ANDROID_TV.md](docs/ANDROID_TV.md) | Leanback banner, távirányító gombkiosztás, több soros TV nézet, hálózati ADB |
| **Linux (Ubuntu / Debian)** | [docs/LINUX_FEJLESZTES.md](docs/LINUX_FEJLESZTES.md) | Fordítás (`./scripts/build.sh`, `./scripts/build-android.sh`), tesztek, emulátor, indexer |
| **Windows / macOS / Web** | [docs/WINDOWS_MACOS_WEB.md](docs/WINDOWS_MACOS_WEB.md) | Webes használat (GitHub Pages / localhost), Gradle build Win/Mac alatt, telepítés telefonra |
| **LG webOS Smart TV (Legacy)** | [docs/WEBOS_LEGACY.md](docs/WEBOS_LEGACY.md) | Eredeti webOS IPK állapot, dokumentált Chrome 53 korlátok |

### További műszaki dokumentumok
- [Rendszerarchitektúra és API-korlátok](docs/ARCHITEKTURA.md)
- [Teljes telepítési és GitHub beüzemelési útmutató](docs/TELEPITES.md)
- [Tesztelési terv és ellenőrzőlista](docs/TESZTELES.md)

---

## Könyvtárstruktúra

- `android-app/` – Natív **Android & Android TV** alkalmazás (`Kotlin`, `ConstraintLayout`, `AspectRatioFrameLayout`, `WebViewAssetLoader`, `Media3 ExoPlayer`, `CryptoVault`, `UpdateManager`, `FileProvider`, `tv_banner`)
- `webos-app/` – Megosztott reszponzív felületi és PWA réteg (`HTML5`, `CSS3`, ES5 `JavaScript` + `crypto.js`, `api/stats.php`, `sw.js`, `manifest.webmanifest`)
- `indexer/` – Moduláris Python filmindexelő (`videa.py`, `indavideo.py`, `youtube_source.py`, `okru.py`, `doctor.py`, `live_channels.py`, `crypto_vault.py`), VideaKid/OK.ru kurzorokkal, cím-deobfuszkálással, TMDB-gazdagítóval és keresőindex-generálóval
- `database/` – Titkosított, lapozott JSON-adatbázis (`catalog.json`, `status.json`, `live_tv.json`, `doctor_report.json`, `genres/`, `movies/`, `search/`)
- `dist/` – Lefordított Android APK (`CSOROFLIX-android-v1.0.22.apk`), Chrome/Microsoft Edge kiegészítő csomagok (`CSOROFLIX-chrome-extension-v1.0.19.zip`, `CSOROFLIX-edge-extension-v1.0.19.zip`), webes PWA tárhely csomag (`CSOROFLIX-web-site-v1.0.22.zip`), Google Drive OTA leíró (`csoroflix-update.json`) és webOS IPK-k
- `chrome-extension/` & `edge-extension/` – Manifest V3 böngésző-kiegészítők (gyorskereső, napi kiemelt ajánló, videólink-felismerés, Side Panel, `declarativeNetRequest` AdBlock, Támogatás & FB csoport link)
- `admin/` – Böngészős adminisztrációs áttekintő felület
- `.github/workflows/` – Napi automatikus frissítés (`daily-update.yml`), GitHub Pages publikálás (`deploy-pages.yml`)
- `scripts/` – Linux build és csomagoló szkriptek (`build.sh`, `build-android.sh`, `build-web.sh` a `web-pwa` ágon, `package-chrome.sh`, `package.sh`, `install.sh`)
- `tests/` – Automatizált Python és ES5 szintaktikai/biztonsági tesztek (`33` teszt)
- `docs/` – Operációs rendszerenkénti és fejlesztői dokumentációk

---

## Gyors indítás (Linux)

```bash
cd CSOROFLIX
chmod +x scripts/*.sh
./scripts/build.sh
./scripts/build-android.sh
```

A kész APK helye: `dist/CSOROFLIX-android-v1.0.22.apk` (a Google Drive OTA leíróval együtt: `dist/csoroflix-update.json`), a Chrome/Edge kiegészítők pedig a `chrome-extension/` / `edge-extension/` mappákból vagy a `dist/CSOROFLIX-*-extension-v1.0.19.zip` fájlokból telepíthetők (a böngészőbővítmények fagyasztva a v1.0.19 kiadásnál).

Önálló Indavideo.hu, YouTube/VideoCentrum és OK.ru teljes film indexelés futtatása:
```bash
python3 indexer/indavideo.py --limit 10 --min-minutes 50
python3 indexer/youtube_source.py --limit 10 --min-minutes 50
python3 indexer/okru.py --limit 10 --min-minutes 50
```

Meglévő katalógus + demó csomag újratitkosítása (`AES-256-CTR + HMAC-SHA256`):
```bash
python3 indexer/main.py --reseal-only
```

Asztali grafikus indexelő-figyelő indítása Linuxon (`PySide6`):
```bash
./scripts/run-monitor.sh
```

---

## Jogi és forrásmegjelölési nyilatkozat

- *Ez a termék a TMDB API-t használja, de a TMDB nem támogatja és nem tanúsítja.*
- *A videók közvetlenül a Videa.hu és az Indavideo.hu nyilvános, beágyazható lejátszóin keresztül jelennek meg; a rendszer nem tárol videófájlokat és nem kerül meg semmilyen műszaki védelmet.*
