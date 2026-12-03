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
  - **Android TV / Google TV / Projektor**: Leanback banner, állandó bal oldali menü kapszulás aktív kijelöléssel, teljes **D-pad / távirányító** támogatás, Hero-carousel több kiemelt filmmel és egyszerre több sorban megjelenő poszterkártyák.
- **Teljes képernyős lejátszás**:
  - Az Android alkalmazás kizárólag a **Videa.hu** forrásokra (és opcionális saját hozzáadott MP4/HLS linkekre) támaszkodik — **az Internet Archive forrás ki lett véve az Android appból**.
  - Indításkor automatikus teljes képernyő (`enterPlayerFullscreen()`, fekvő tájolás és elrejtett rendszersávok) Videa beágyazásnál és natív **Media3 ExoPlayer** esetén is.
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

- `android-app/` – Natív **Android & Android TV** alkalmazás (`Kotlin`, `WebViewAssetLoader`, `Media3 ExoPlayer`, adaptív/monokróm ikonok, `tv_banner`)
- `webos-app/` – Megosztott felületi réteg (`HTML5`, `CSS3`, ES5 `JavaScript`, SVG logó és demó csomag)
- `indexer/` – Moduláris Python filmindexelő, TMDB-gazdagító, duplikációszűrő és keresőindex-generáló
- `database/` – Lapozott JSON-adatbázis (`catalog.json`, `status.json`, `genres/`, `movies/`, `search/`)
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

A kész APK helye: `dist/CSOROFLIX-android-v1.0.5.apk`.

Önálló Indavideo.hu (magyar hangos és magyar feliratos teljes filmek) indexelés futtatása:
```bash
python3 indexer/indavideo.py --limit 10 --min-minutes 50
```

Asztali grafikus indexelő-figyelő indítása Linuxon (`PySide6`):
```bash
./scripts/run-monitor.sh
```

---

## Jogi és forrásmegjelölési nyilatkozat

- *Ez a termék a TMDB API-t használja, de a TMDB nem támogatja és nem tanúsítja.*
- *A videók közvetlenül a Videa.hu hivatalos, beágyazható lejátszóján keresztül jelennek meg; a rendszer nem tárol videófájlokat és nem kerül meg semmilyen műszaki védelmet.*
