# CSOROFLIX – LG webOS Smart TV (Legacy állapot)

Ez a dokumentum rögzíti az eredeti LG webOS Smart TV (`webos-app/`) támogatásának állapotát és műszaki korlátait. **Aktív használathoz és Videa lejátszáshoz az Android / Android TV verzió (`android-app/`) ajánlott.**

---

## 1. Műszaki állapot (`webOS 4.x`, pl. `4.4.3` / `Chrome 53`)

- A projekt kiindulópontja egy tisztán ES5 JavaScript alapú LG webOS alkalmazás volt (`webos-app/`), amely `.ipk` csomagként fordítható a `scripts/package.sh` szkripttel (`ares-package`).
- A fizikai készüléken (`webOS TV Lite 4.4.3`, `Chrome 53.0.2785.34`) végzett tesztek igazolták, hogy **a Videa.hu beágyazott lejátszója elutasítja a Chrome 53 motort** (*„Az általad használt böngészőt a Videa nem támogatja”*), mert a firmware beépített `WebAppMgr` Chromium motorja elavult TLS/JS/MSE képességekkel rendelkezik és nem frissíthető külső alkalmazásból.
- Emiatt a projekt elsődleges, aktívan támogatott natív platformja átkerült az **Android & Android TV** rendszerre (`hu.csoroflix.android`), ahol modern rendszer-WebView és Media3 ExoPlayer biztosítja a megbízható lejátszást.

---

## 2. Ha mégis webOS TV-n szeretnéd kipróbálni

- **Újabb webOS (5 / 6 / 22+)** készülékeken (újabb Chromium motorral) a `dist/hu.csoroflix.tv_1.0.0_all.ipk` csomag telepíthető:
  ```bash
  ./scripts/package.sh
  ./scripts/install.sh lgtv dist/hu.csoroflix.tv_1.0.0_all.ipk
  ```
- **Régebbi webOS 4.x** TV-ken a Videa beágyazott lejátszás korlátozott marad; ott legfeljebb saját helyi `.mp4` / HLS (`.m3u8`) források indíthatók natív `<video>` elemmel, illetve a böngészőben való megnyitás ajánlható fel.
- A webes réteg (`webos-app/`) továbbra is ES5-kompatibilis marad (ezt a `tests/test_database_and_webos.py` is ellenőrzi), így a megosztott HTML/CSS/JS kód Androidon és webböngészőkben egyaránt fut.
