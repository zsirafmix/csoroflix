# CSOROFLIX – LG webOS Smart TV filmnéző alkalmazás

Teljesen magyar nyelvű, nulla forintos üzemeltetési költségű, alacsony hardverigényű, Netflix-inspirálta filmnéző alkalmazás LG webOS Smart TV készülékekhez.

## Fő jellemzők

- **Teljesen magyar nyelvű televíziós felület**: nagy kontrasztú (≥ 4,5:1), antracitszürke/fekete háttér aranysárga és narancssárga kiemeléssel, három választható betű- és felületmérettel (`Normál`, `Nagy` [alapértelmezett], `Extra nagy`).
- **Nulla forintos felhős háttérrendszer**: GitHub + GitHub Actions + GitHub Pages alapú, előre feldolgozott, lapozott JSON-katalógus. Nincs szükség folyamatosan bekapcsolt otthoni számítógépre, fizetős VPS-re vagy fizetős adatbázisra.
- **Teljes távirányítós és Magic Remote vezérlés**: saját térbeli fókuszkezelő motor, látható fókuszkeret, fókuszvisszaállítás, magyar ékezetfüggetlen virtuális billentyűzet.
- **Jogszerű Videa-integráció és TMDB-adatbázis**: a TV kizárólag a kész JSON-katalógust jeleníti meg és a hivatalos Videa beágyazott lejátszót (`https://videa.hu/player?v=...`) illetve PlayerAPI-t használja.
- **Böngészős és beépített demó mód**: egyértelműen jelölt `[MINTA]` adatokkal azonnal kipróbálható bármilyen böngészőben vagy internetes URL beállítása nélkül is.

## Könyvtárstruktúra

- `webos-app/` – A TV és webes kezelőfelület forráskódja (`HTML5`, `CSS3`, natív ES5 `JavaScript`)
- `android-app/` – Natív **Android & Android TV / Google TV / Projektor** alkalmazás (`Kotlin`, `WebViewAssetLoader`, `Media3 ExoPlayer` teljes képernyős MP4/HLS lejátszáshoz és modern Chromium WebView Videa lejátszáshoz)
- `player-compat-test/` – Minimális Videa-lejátszási kompatibilitási tesztalkalmazás
- `indexer/` – Moduláris Python filmindexelő (Videa + Internet Archive + TMDB), duplikációszűrő és keresőindex-generáló
- `database/` – Lapozott JSON-adatbázis (`catalog.json`, `status.json`, `genres/`, `movies/`, `search/`)
- `admin/` – Asztali és mobilböngészőből használható statikus adminisztrációs áttekintő felület
- `.github/workflows/` – Napi automatikus frissítés (`daily-update.yml`), GitHub Pages közzététel (`deploy-pages.yml`) és hitelesített adminisztrátori műveletek (`admin-curate.yml`)
- `scripts/` – Ubuntu Linux build, Android APK, IPK-csomagoló és TV-telepítő szkriptek (`build.sh`, `build-android.sh`, `package.sh`, `install.sh`)
- `tests/` – Automatizált Python és szintaktikai/biztonsági tesztek
- `docs/` – Részletes magyar nyelvű telepítési, tesztelési és architektúra-dokumentáció

## Android / Android TV APK készítése

```bash
cd CSOROFLIX
chmod +x scripts/*.sh
./scripts/build-android.sh
```

A kész APK itt jön létre: `dist/CSOROFLIX-android-v1.0.0.apk` (telepíthető telefonra, tabletre, Android TV-re, Google TV stickre és projektorra `adb install -r dist/CSOROFLIX-android-v1.0.0.apk` paranccsal).

## Gyors kipróbálás böngészőben (Demó mód)

```bash
cd CSOROFLIX
python3 -m http.server 8080
```

Ezután nyissa meg böngészőben:
- TV alkalmazás demó: `http://localhost:8080/webos-app/index.html`
- Adminisztrációs felület: `http://localhost:8080/admin/index.html`
- Videa kompatibilitási teszt: `http://localhost:8080/player-compat-test/index.html`

## Dokumentációk

- [Részletes telepítési útmutató (GitHub + Ubuntu + LG TV)](docs/TELEPITES.md)
- [Tesztelési terv és ellenőrzőlista](docs/TESZTELES.md)
- [Rendszerarchitektúra, Videa API korlátok és továbbfejlesztés](docs/ARCHITEKTURA.md)

## Jogi és forrásmegjelölési nyilatkozat

- *Ez a termék a TMDB API-t használja, de a TMDB nem támogatja és nem tanúsítja.*
- *A videók közvetlenül a Videa.hu hivatalos, beágyazható lejátszóján keresztül jelennek meg; a rendszer nem tárol videófájlokat és nem kerül meg semmilyen műszaki védelmet.*
