# GIRAFFE CINEMA – Tesztelési útmutató és ellenőrzőlista

## 1. Automatikus tesztek futtatása

```bash
cd Giraffe-Cinema
./scripts/build.sh
```

A szkript automatikusan ellenőrzi:
- Minden `webos-app/js/*.js` és `admin/*.js` fájl ES5/JS szintaxisát (`node --check`).
- A Videa URL/vcode kinyerést, cím-tisztítást, előzetes/klip szűrést (`indexer/videa.py`).
- A műfaj- és speciális gyűjtemény-besorolást (`indexer/classifier.py`).
- A duplikáció-összevonást és több videóváltozat kezelését (`indexer/deduplicator.py`).
- Az ékezetfüggetlen keresési indexet (`halál` ↔ `halal`) és lapozott JSON-határokat (<= 30 elem/oldal).
- A biztonsági szabályt: nincs API-kulcs vagy GitHub token a nyilvános fájlokban.

## 2. Első fejlesztési lépés: Videa-lejátszási kompatibilitási teszt a TV-n

**Fontos:** Egyetlen funkciót se tekintsünk működőnek a célkészüléken való tényleges tesztelés előtt!

1. Telepítse a `dist/hu.giraffecinema.compattest_1.0.0_all.ipk` csomagot a televízióra.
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
| **Alvásidőzítő & OLED mód** | Időzítő leállítja a lejátszást; OLED és képernyő-elsötétítés működik | [ ] |
