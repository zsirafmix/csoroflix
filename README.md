# CSOROFLIX – Magyar nyelvű Filmadatbázis és Streaming Kliens (Android, Android TV & Web)

Teljesen magyar nyelvű, nulla forintos üzemeltetési költségű filmkatalógus- és videólejátszó ökoszisztéma **Android telefonokra, tabletekre, Android TV / Google TV készülékekre és webböngészőkre**, előre feldolgozott GitHub Pages JSON-háttérrel.

---

## Fő jellemzők és arculat

- **Egységes CSOROFLIX arculat**:
  - Színpaletta: `#0C111B` mély sötét háttér, `#202B3D` kártyák és panelek, `#FFB800` aranysárga gombok és kiemelések, `#FFFFFF` magas kontrasztú szöveg és vonalas ikonok.
  - Napszemüveges csapó kabalalogó (SVG + Android adaptív/monokróm ikon + 16:9 Android TV banner).
  - Dedikált **Indítóképernyő (Splash Screen)** az alkalmazás betöltése alatt.
- **Két platformra optimalizált Android app (`hu.csoroflix.android`)**:
  - **Mobil & Tablet**: Rejthető bal oldali fiókmenü (drawer), kompakt tipográfia, natív érintőbillentyűzetes kereső, filmindításkor automatikus fekvő teljes képernyő.
  - **Android TV / Google TV / Projektor**: Leanback banner, állandó bal oldali menü kapszulás aktív kijelöléssel, teljes **D-pad / távirányító** támogatás, indulásonként/automatikusan változó Hero-ajánló és egyszerre több sorban megjelenő poszterkártyák.
- **Legális WebView reklám- és felugró ablak blokkoló (`AdBlocker.kt`)**:
  - Kliensoldali (böngészőpajzs jellegű) szűrő az Android alkalmazásban: szűri az ismert harmadik feles reklám-/követődomaineket (`doubleclick.net`, `googlesyndication.com`, `adocean.pl`, `gemius.pl`, `adverticum.net`, `popads.net` stb.), letiltja az automatikus reklám felugró ablakokat (`onCreateWindow`) és főkeret-átirányításokat, miközben a lejátszókat és GDPR ablakokat működőképesen tartja (a *Beállítások* menüből bármikor kapcsolható).
- **Bal oldali menüből elérhető kényelmi és szülői funkciók**:
  - **Elalvásidőzítő (`15–120 perc`)**: globális időzítő a menüsávból, lejáratkor automatikusan leállítja a filmet és elsötétíti a kijelzőt.
  - **Gyerek mód (PIN-záras)**: egy gombnyomásra csak a gyerekbarát műfajokat és `≤ 12` korhatárú filmeket engedi látszani; a kikapcsoláshoz 4 számjegyű PIN-kód szükséges (alapértelmezett: `0000`).
- **Teljes képernyős lejátszás és GDPR-javítás**:
  - A rendszer a **Videa.hu**, az **Indavideo.hu**, valamint a **YouTube (`@TE_MOZID`, YouTube Data API v3 + hivatalos `oEmbed`)** és a **VideoCentrum (`videocentrum.hu`)** nyilvános beágyazható forrásait (magyar szinkronos és magyar feliratos teljes mozifilmek), illetve opcionális közvetlen `.mp4`/`.m3u8` streameket támogatja (**az Internet Archive forrás az Android verzióból ki lett véve**).
  - Beépített harmadik feles sütikezelés (`CookieManager`) és `3,5 mp` után automatikusan eltűnő, nem blokkoló `iframe-mode` felső gyorsmenü (külső böngészőben nyitás + azonnali bezárás, felső füllel bármikor visszahívható), így telefonon is kattinthatóak a videószolgáltatók GDPR-ablakai, utána pedig teljes a videókép.
  - Indításkor automatikus teljes képernyő (`enterPlayerFullscreen()`, fekvő tájolás és elrejtett rendszersávok) beágyazott lejátszásnál és natív **Media3 ExoPlayer** esetén is.
- **Teljes link- és adattitkosítás (`AES-256-CTR + HMAC-SHA256` & `AndroidKeyStore`)**:
  - Minden filmforrás (`watch_url`, `embed_url`, `vcode`, borítólinkek) a `database/` és `demo-bundle.js` állományokban, a helyi `localStorage` adatok, valamint az Android natív beállítások/frissítési adatok is titkosítva tárolódnak (`CSRX1` és `AndroidKeyStore` `AES-256-GCM`).
- **Automatikus Android frissítés Google Drive-ról**:
  - Induláskor (és a *Névjegy* képernyőről kézzel is) ellenőrzi a kijelölt Google Drive frissítési mappát (`csoroflix-update.json` / `.apk`), letölti a fájlt (Drive vírusfigyelmeztető oldal `confirm=t` / `download-form` kezeléssel és SHA-256 ellenőrzéssel), majd Android **`PackageInstaller.Session`** segítségével (Samsung One UI-barát módon, `Unknown App Sources` engedély után automatikus folytatással) telepíti.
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

- `android-app/` – Natív **Android & Android TV** alkalmazás (`Kotlin`, `WebViewAssetLoader`, `Media3 ExoPlayer`, `CryptoVault`, `UpdateManager`, `FileProvider`, `tv_banner`)
- `webos-app/` – Megosztott felületi réteg (`HTML5`, `CSS3`, ES5 `JavaScript` + `crypto.js`, SVG logó és titkosított demó csomag)
- `indexer/` – Moduláris Python filmindexelő (`videa.py`, `indavideo.py`, `youtube_source.py`, `doctor.py`, `live_channels.py`, `crypto_vault.py`), TMDB-gazdagító, duplikációszűrő és keresőindex-generáló
- `database/` – Titkosított, lapozott JSON-adatbázis (`catalog.json`, `status.json`, `live_tv.json`, `doctor_report.json`, `genres/`, `movies/`, `search/`)
- `dist/` – Lefordított Android APK (`CSOROFLIX-android-v1.0.14.apk`), Microsoft Edge kiegészítő csomag (`CSOROFLIX-edge-extension-v1.0.14.zip`), Google Drive OTA leíró (`csoroflix-update.json`) és webOS IPK-k
- `edge-extension/` – Microsoft Edge (Manifest V3) böngésző-kiegészítő (gyorskereső, napi kiemelt ajánló, videólink-felismerés, Side Panel, `declarativeNetRequest` AdBlock)
- `admin/` – Böngészős adminisztrációs áttekintő felület
- `.github/workflows/` – Napi automatikus frissítés (`daily-update.yml`), GitHub Pages publikálás (`deploy-pages.yml`)
- `scripts/` – Linux build és csomagoló szkriptek (`build.sh`, `build-android.sh`, `package.sh`, `install.sh`)
- `tests/` – Automatizált Python és ES5 szintaktikai/biztonsági tesztek
- `docs/` – Operációs rendszerenkénti és fejlesztői dokumentációk

---

## Gyors indítás (Linux)

```bash
cd CSOROFLIX
chmod +x scripts/*.sh
./scripts/build.sh
./scripts/build-android.sh
```

A kész APK helye: `dist/CSOROFLIX-android-v1.0.14.apk` (a Google Drive OTA leíróval együtt: `dist/csoroflix-update.json`), az Edge kiegészítő pedig az `edge-extension/` mappából vagy a `dist/CSOROFLIX-edge-extension-v1.0.14.zip` fájlból telepíthető.

Önálló Indavideo.hu és YouTube/VideoCentrum teljes film indexelés futtatása:
```bash
python3 indexer/indavideo.py --limit 10 --min-minutes 50
python3 indexer/youtube_source.py --limit 10 --min-minutes 50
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
