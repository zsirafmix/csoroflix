# CSOROFLIX – Tesztelési útmutató és ellenőrzőlista

## 1. Automatikus tesztek futtatása

```bash
cd CSOROFLIX
./scripts/build.sh
```

A szkript automatikusan ellenőrzi (`33` Python/JS teszt + szintaxis-vizsgálat):
- Minden `webos-app/js/*.js` és `admin/*.js` fájl ES5/JS szintaxisát (`node --check`).
- A Videa.hu és VideaKid.hu URL/vcode kinyerést, `.video-item` kártyaszelektálást, cím-tisztítást és álcázott karakterek normalizálását, előzetes/klip szűrést (`indexer/videa.py`).
- Az **Indavideo.hu** nyilvános címke-/kategória-szűrését (`magyar_hang` / `magyar_felirat`), `≥ 50` perces hossz-ellenőrzést és halott beágyazó-felismerést (`indexer/indavideo.py`, `validator.py`).
- A **YouTube (`@TE_MOZID`, `oEmbed`, API v3)** és **VideoCentrum** kártyafeldolgozást, cím-tisztítást, előzetesszűrést és élő `oEmbed` validációt (`indexer/youtube_source.py`, `validator.py`).
- Az **`AES-256-CTR + HMAC-SHA256`** titkosítási és manipuláció-észlelési teszteket, valamint hogy a `database/movies/*.json` és a `demo-bundle.js` nem tartalmaz titkosítatlan videólinkeket (`TestCryptoVault`, `test_movie_payloads_and_bundle_are_encrypted`).
- A TV/projektor `ConstraintLayout` százalékos `Guideline`, `AspectRatioFrameLayout`, `AndroidManifest.xml` `<supports-screens>`, `UpdateManager` APK takarítás és `stats.php` GeoIP/UA analitikai szabályokat (`test_tv_projector_aspect_ratio_overscan_and_installer_cleanup`).
- A műfaj- és speciális gyűjtemény-besorolást (`indexer/classifier.py`).
- A duplikáció-összevonást és több videóváltozat kezelését (`indexer/deduplicator.py`).
- Az ékezetfüggetlen keresési indexet (`halál` ↔ `halal`) és lapozott JSON-határokat (≤ 30 elem/oldal).
- A biztonsági szabályt: nincs API-kulcs, titkos belépőkód vagy GitHub token a nyilvános fájlokban.

Android oldali egységtesztek és APK fordítás:
```bash
./scripts/build-android.sh
```
Ellenőrzi a `PlayerUtilsTest` és a `SecurityAndUpdateTest` (Drive mappa `CSRX1` dekódolás, szemantikus verzió-összehasonlítás, `RemoteControlServer` OTP/pairing URI, `AdBlocker` hoszt- és átirányítás-szűrési tesztek) teszteket, és legyártja a `dist/CSOROFLIX-android-v1.0.19.apk` + `dist/csoroflix-update.json` csomagot.

## 2. Első fejlesztési lépés: Videa-lejátszási kompatibilitási teszt a TV-n

**Fontos:** Egyetlen funkciót se tekintsünk működőnek a célkészüléken való tényleges tesztelés előtt!

1. Telepítse a `dist/hu.csoroflix.compattest_1.0.0_all.ipk` csomagot a televízióra.
2. Indítsa el a TV-n, és ellenőrizze a diagnosztikai sávon:
   - `postMessage`, `Promise`, `localStorage`, `XMLHttpRequest`, `webOS TV` támogatottság.
3. Kattintson a **Normál Iframe Betöltése** gombra, és ellenőrizze, hogy a Videa beágyazott lejátszó elindul-e.
4. Nyomja meg a távirányító nyilait, az **OK**, **VISSZA**, **Play**, **Pause**, **Stop**, **Tekerés** gombokat, és figyelje a megjelenő `keyCode` értékeket a naplóban.

## 3. Manuális televíziós ellenőrzőlista

| Ellenőrzendő terület | Elvárt viselkedés | Állapot |
|---|---|---|
| **Katalógus betöltése** | Demó módban és GitHub Pages URL-lel is csak az aktuális oldalak töltődnek le, nem az egész DB egyszerre | [ ] |
| **Műfajok közötti navigáció** | Minden engedélyezett kategória vízszintes sorban és a Műfajok nézetben is megnyitható | [ ] |
| **Távirányítós fókuszkezelés** | Minden elem elérhető kizárólag D-paddal; aranysárga keret + nagyítás mindig látható; Vissza gombbal visszatér az előző pozícióba | [ ] |
| **Magic Remote** | Mutatóval történő rámutatás és kattintás szinkronban marad a fókusszal | [ ] |
| **Keresés** | Virtuális billentyűzettel a `halal` keresés megtalálja a `halál` szót is; szűrők működnek | [ ] |
| **Kedvencek & Előzmények** | Film hozzáadása/eltávolítása megmarad újraindítás után is; előzményből folytatás felajánlása | [ ] |
| **Lejátszás & Hibás forrás** | Lejátszás indul; hiba esetén nagy hibaüzenet + forrásváltás / újrapróbálkozás / vissza | [ ] |
| **Napi automatikus frissítés** | GitHub Actions `daily-update.yml` lefut hibamentesen és naplót készít | [ ] |
| **Hálózati hibák** | Internet kikapcsolásakor jól olvasható magyar hibaüzenet és cache-elt elemek böngészhetősége | [ ] |
| **Memóriahasználat** | Képek késleltetett betöltése, filmnézés közben nincs háttér-előbetöltés (`ares-inspect`) | [ ] |
| **Régebbi webOS-kompatibilitás** | Nincs ES6+ szintaxishiba régebbi WebKit/Chromium motoron | [ ] |
| **Full HD és 4K megjelenítés** | 5%-os biztonsági margó, éles plakátok, megfelelő arányok | [ ] |
| **Nagy / Extra nagy betűméret** | 3–5 méter távolságból a kanapéról is kényelmesen olvasható minden szöveg | [ ] |
| **Alvásidőzítő & OLED mód** | Időzítő a bal oldali menüből és lejátszóból is kapcsolható, lejáratkor leállítja a filmet és elsötétít | [ ] |
| **Gyerek mód (PIN)** | Bal oldali menüből kapcsolható; felnőtt műfajok rejtve maradnak; kikapcsolása PIN-t kér (`0000`) | [ ] |
| **GDPR & teljes képernyő** | Mobilon tekerés után felugró GDPR gombjai (`Elfogadom`) érinthetők; `Böngészőben` és `✕ Bezárás` gomb működik | [ ] |
| **Drive OTA frissítő** | Induláskor és Névjegy nézetből ellenőrzi a Drive mappát; új verziónál letöltés és telepítő indul | [ ] |
