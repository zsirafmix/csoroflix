# CSOROFLIX – Teljes magyar nyelvű telepítési útmutató

Ez az útmutató lépésről lépésre bemutatja a rendszer teljes beüzemelését nulla forintos havi költséggel, Ubuntu Linux munkaállomás segítségével.

---

## 1. GitHub-fiók és tároló létrehozása

1. Nyissa meg a [github.com](https://github.com) oldalt, és kattintson a **Sign up** gombra (ha még nincs fiókja).
2. Bejelentkezés után kattintson a jobb felső sarokban a **+** ikonra → **New repository**.
3. Adja meg a tároló nevét, például: `CSOROFLIX`.
4. Válassza a **Public** (nyilvános) beállítást, hogy a GitHub Pages és a GitHub Actions ingyenesen működjön.
5. Kattintson a **Create repository** gombra.

## 2. Projekt feltöltése a GitHubra

Ubuntu Linux terminálban a `CSOROFLIX` mappában:

```bash
git init -b main
git add .
git commit -m "CSOROFLIX kezdeti verzió"
git remote add origin https://github.com/FELHASZNALONEV/CSOROFLIX.git
git push -u origin main
```

## 3. TMDB API-hozzáférés igénylése

1. Hozzon létre ingyenes fiókot a [themoviedb.org](https://www.themoviedb.org/) oldalon.
2. Lépjen be → **Settings** → **API** → **Request an API Key** → válassza a **Developer** (ingyenes) csomagot.
3. Fogadja el a felhasználási feltételeket, és másolja ki a **TMDB API Key (v3 auth)** kulcsot.

## 4. GitHub Secrets beállítása

**Soha ne írja be az API-kulcsokat a forráskódba vagy a JSON-fájlokba!**

1. A GitHub-tároló oldalán nyissa meg a **Settings** fület.
2. Bal oldalon válassza: **Secrets and variables** → **Actions**.
3. Kattintson a **New repository secret** gombra, és vegye fel a következő titkokat:
   - `TMDB_API_KEY`: a TMDB v3 API-kulcsa (**kötelező** az éles adatbázis-gazdagításhoz).
   - `YOUTUBE_API_KEY`: opcionális YouTube Data API v3 kulcs (szabványos `@TE_MOZID` csatorna- és hosszúfilm-kereséshez; enélkül VideoCentrum + hivatalos YouTube `oEmbed` működik).
   - `VIDEA_OPENAPI_KEY`: opcionális Videa OpenAPI kulcs (a `videa.hu/developers` oldalon igényelhető).
   - `VIDEA_ALLOWED_ORIGIN`: az OpenAPI kulcshoz a Videán engedélyezett webhely URL-je (pl. `https://felhasznalonev.github.io`).

## 5. GitHub Pages és GitHub Actions engedélyezése

1. Nyissa meg a tároló **Settings** → **Pages** menüpontját.
2. A **Source** alatt válassza a **GitHub Actions** lehetőséget.
3. Nyissa meg az **Actions** fület, és szükség esetén engedélyezze a munkafolyamatokat (**I understand my workflows, go ahead and enable them**).
4. A **Settings** → **Actions** → **General** → **Workflow permissions** résznél ellenőrizze, hogy a **Read and write permissions** be legyen kapcsolva (ez szükséges ahhoz, hogy a napi frissítő robot elmentse a `database/` módosításait).

## 6. Első adatbázis-frissítés indítása

1. Lépjen az **Actions** fülre → válassza a **Napi filmadatbázis-frissítés** (`daily-update.yml`) munkafolyamatot.
2. Kattintson a **Run workflow** gombra, válassza az `incremental` módot, majd indítsa el.
3. Sikeres futás után a **GitHub Pages publikálás** (`deploy-pages.yml`) automatikusan közzéteszi a katalógust.

## 7. Online katalógus URL-jének beállítása

A közzététel után az online katalógus címe általában:
`https://FELHASZNALONEV.github.io/CSOROFLIX/database/`

Ezt a címet kell megadni a TV alkalmazásban a **Beállítások** → **GitHub Pages katalógus URL** mezőben, majd kattintani a **Mentés és adatbázis újratöltése** gombra.

---

## 8. LG webOS fejlesztői környezet telepítése Ubuntu Linuxra

1. Telepítse a Node.js (v18+ vagy v20+) és az `ares-cli` eszközt:
   ```bash
   sudo apt update
   sudo apt install -y nodejs npm python3 python3-pip
   npm install -g @webosose/ares-cli
   ```
2. Ellenőrizze a telepítést:
   ```bash
   ares-package --version
   ```

## 9. LG Developer Mode alkalmazás beállítása a televízión

1. Nyissa meg az LG Smart TV-n az **LG Content Store / Apps** áruházat.
2. Keresse meg és telepítse a **Developer Mode** alkalmazást.
3. Indítsa el a Developer Mode-ot, és lépjen be egy ingyenes LG Developer fiókkal.
4. Kapcsolja be a **Dev Mode Status** opciót (a TV újraindul).
5. Indítsa el újra a Developer Mode alkalmazást, és kapcsolja be a **Key Server** opciót. Jegyezze fel a kijelzett:
   - **IP-címet** (pl. `192.168.1.50`)
   - **Passphrase** kódot (pl. `A1B2C3`).

## 10. Televízió csatlakoztatása Ubuntu Linuxról

```bash
ares-setup-device
```
Válassza az `add` lehetőséget:
- Device Name: `lgtv`
- IP Address: a TV IP-címe
- Port: `9922`
- Username: `prisoner`
- Authentication: `password` (vagy SSH kulcs letöltése `ares-novacom --device lgtv --getkey` paranccsal)

Kulcs letöltése és kapcsolat ellenőrzése:
```bash
ares-novacom --device lgtv --getkey
# Adja meg a TV képernyőjén látható Passphrase kódot
ares-device-info --device lgtv
```

## 11. IPK-csomag elkészítése és telepítése

1. Először futtassa az ellenőrző buildet és csomagolást:
   ```bash
   cd CSOROFLIX
   chmod +x scripts/*.sh
   ./scripts/build.sh
   ./scripts/package.sh
   ```
   Ez elkészíti a két csomagot a `dist/` mappában:
   - `dist/hu.csoroflix.compattest_1.0.0_all.ipk` (első lépésként ajánlott Videa-kompatibilitási tesztalkalmazás)
   - `dist/hu.csoroflix.tv_1.0.0_all.ipk` (teljes CSOROFLIX alkalmazás)

2. Telepítés a televízióra:
   ```bash
   ./scripts/install.sh lgtv dist/hu.csoroflix.compattest_1.0.0_all.ipk
   # A kompatibilitási teszt sikere után:
   ./scripts/install.sh lgtv dist/hu.csoroflix.tv_1.0.0_all.ipk
   ```

## 12. Alkalmazás frissítése

Módosítás után egyszerűen futtassa újra:
```bash
./scripts/build.sh && ./scripts/package.sh && ./scripts/install.sh lgtv
```
Az újabb telepítés megtartja a TV-n a `localStorage`-ban tárolt helyi adatokat (kedvencek, profilok, beállítások), amíg az `appinfo.json` fájlban az `"id": "hu.csoroflix.tv"` változatlan marad.

## 13. Fejlesztői mód érvényességének kezelése

Az LG webOS Developer Mode munkamenete jellemzően ~1000 óráig aktív. A lejárat előtt nyissa meg a TV-n a Developer Mode alkalmazást, és kattintson az **Extend** gombra (vagy időzítsen egy havi emlékeztetőt). Ha lejár, a fejlesztői alkalmazások elrejtőznek, amíg újra be nem kapcsolja a Dev Mode-ot.

## 14. Hibakeresés

- **TV-alkalmazás távoli konzolja (Web Inspector):**
  ```bash
  ares-inspect --device lgtv --app hu.csoroflix.tv --open
  ```
- **Telepített alkalmazások listázása:**
  ```bash
  ares-install --device lgtv --list
  ```
- **Ha a PlayerAPI nem indul `file://` originről:** a `CSOROFLIX` automatikusan átvált a szabványos, API-kulcs nélküli hivatalos Videa beágyazásra (`https://videa.hu/player?v=...`), és elrejti a nem támogatott API-gombokat.
