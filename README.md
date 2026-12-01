# GIRAFFE CINEMA – LG webOS Smart TV filmnéző alkalmazás

Teljesen magyar nyelvű, nulla forintos üzemeltetési költségű, alacsony hardverigényű, Netflix-inspirálta filmnéző alkalmazás LG webOS Smart TV készülékekhez.

## Fő jellemzők

- **Teljesen magyar nyelvű televíziós felület**: nagy kontrasztú (≥ 4,5:1), antracitszürke/fekete háttér aranysárga és narancssárga kiemeléssel, három választható betű- és felületmérettel (`Normál`, `Nagy` [alapértelmezett], `Extra nagy`).
- **Nulla forintos felhős háttérrendszer**: GitHub + GitHub Actions + GitHub Pages alapú, előre feldolgozott, lapozott JSON-katalógus. Nincs szükség folyamatosan bekapcsolt otthoni számítógépre, fizetős VPS-re vagy fizetős adatbázisra.
- **Teljes távirányítós és Magic Remote vezérlés**: saját térbeli fókuszkezelő motor, látható fókuszkeret, fókuszvisszaállítás, magyar ékezetfüggetlen virtuális billentyűzet.
- **Jogszerű Videa-integráció és TMDB-adatbázis**: a TV kizárólag a kész JSON-katalógust jeleníti meg és a hivatalos Videa beágyazott lejátszót (`https://videa.hu/player?v=...`) illetve PlayerAPI-t használja.
- **Böngészős és beépített demó mód**: egyértelműen jelölt `[MINTA]` adatokkal azonnal kipróbálható bármilyen böngészőben vagy internetes URL beállítása nélkül is.

## Könyvtárstruktúra

- `webos-app/` – Az LG webOS Smart TV alkalmazás forráskódja (`HTML5`, `CSS3`, natív ES5 `JavaScript`)
- `player-compat-test/` – Első lépésként elkészített minimális Videa-lejátszási kompatibilitási tesztalkalmazás
- `indexer/` – Moduláris Python filmindexelő, TMDB-azonosító, duplikációszűrő és keresőindex-generáló
- `database/` – Lapozott JSON-adatbázis (`catalog.json`, `status.json`, `genres/`, `movies/`, `search/`)
- `admin/` – Asztali és mobilböngészőből használható statikus adminisztrációs áttekintő felület
- `.github/workflows/` – Napi automatikus frissítés (`daily-update.yml`), GitHub Pages közzététel (`deploy-pages.yml`) és hitelesített adminisztrátori műveletek (`admin-curate.yml`)
- `scripts/` – Ubuntu Linux build, IPK-csomagoló és TV-telepítő szkriptek (`build.sh`, `package.sh`, `install.sh`)
- `tests/` – Automatizált Python és szintaktikai/biztonsági tesztek
- `docs/` – Részletes magyar nyelvű telepítési, tesztelési és architektúra-dokumentáció

## Gyors kipróbálás böngészőben (Demó mód)

```bash
cd Giraffe-Cinema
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
