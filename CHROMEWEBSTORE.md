# Chrome Web Store Listing — CSOROFLIX – Magyar Filmek, Élő TV és Távirányító

> Last Updated: 2026-12-10

## Store Listing

**Extension Name**
CSOROFLIX – Magyar Filmek, Élő TV és Távirányító

**Short Description** (113 / 132 chars)
Magyar filmkatalógus, 10 élő TV-csatorna, Wi-Fi TV távirányító, gyerekzár, forrásminőség-jelzés és reklámszűrő.

**Detailed Description**
Fedezd fel a magyar nyelvű online filmeket egy gyors, átlátható böngészős felületen a CSOROFLIX kiegészítővel.

FUNKCIÓK
• Filmkeresés és katalógus — Böngéssz kiemelt, új és népszerű magyar filmek között, szűrj műfajokra, keress ékezetfüggetlenül címre, színészre, rendezőre vagy évszámra.
• CSOROFLIX LIVE (10 virtuális TV-csatorna) — Kapcsolj be bármely tematikus csatornát (Action, Horror, Sci-Fi, Retro, Magyar, Comedy, Kids, Night, Christmas, Random) valós idejű műsorújsággal és visszaszámlálóval.
• Wi-Fi TV távirányító — Párosítsd a böngésződet a helyi hálózaton futó CSOROFLIX Android TV-vel egy 6 számjegyű egyszeri kóddal, és indíts filmeket vagy vezéreld a lejátszást közvetlenül a számítógépről.
• Forrásminőség-jelzés (Doctor) és hibajelentés — Minden videóforrás mellett látható a minőségi állapot (ellenőrzött, TV-kompatibilis, bizonytalan, nem elérhető), és egy kattintással jelentheted a hibás linkeket.
• Saját listák és Gyerekzár — Mentsd el kedvenceidet, megnézendő filmjeidet és előzményeidet, adj hozzá saját videóhivatkozásokat, és kapcsold be a 4 számjegyű PIN-kóddal védett gyerekzárat.
• Aktív fül videófelismerés és jobbklikk menü — Támogatott videóoldalon egy kattintással megnyithatod a videót a CSOROFLIX-ben, vagy kijelölt szövegre közvetlenül rákereshetsz.
• Oldalsáv és beépített reklámszűrő — Használd kényelmes oldalsávként böngészés közben, az oldalak tartalmának olvasása nélkül működő hirdetésszűrővel.

HASZNÁLAT
1. Kattints a CSOROFLIX ikonra a böngésző eszköztárán (vagy nyisd meg oldalsávban).
2. Keress filmet, válassz egyet a 10 élő csatorna közül, vagy válts a Távirányító fülre a TV-d vezérléséhez.
3. Kattints egy filmre az adatlaphoz, forrásválasztáshoz vagy azonnali lejátszáshoz.

ADATVÉDELEM ÉS ENGEDÉLYEK
A CSOROFLIX nem gyűjt személyes adatokat, nem használ külső analitikát, és nem küldi tovább a böngészési előzményeidet. A kedvenceid, PIN-kódod és TV-párosítási kulcsod kizárólag a saját eszközödön tárolódnak, és egy kattintással bármikor törölhetők.

TÁMOGATÁS
Hibabejelentés és javaslatok: https://github.com/zsirafmix/csoroflix/issues

Verzió: 1.0.19 — Teljes CSOROFLIX funkciókészlet (LIVE, Remote, Doctor, Gyerekzár, Oldalsáv, Reklámszűrő, Támogatás & FB csoport).

**Category**
Fun (Szórakozás)

**Single Purpose**
Magyar nyelvű filmkatalógus böngészése, élő virtuális filmcsatornák követése és azonos Wi-Fi hálózaton lévő CSOROFLIX TV vezérlése egyetlen felületen.

**Primary Language**
Hungarian (magyar)

---

## Graphics & Assets

| Asset | Dimensions | Status | Filename |
|---|---|---|---|
| Store Icon | 128×128 PNG | ✅ Ready | `chrome-extension/icons/icon128.png` |
| Screenshot 1 | 1280×800 PNG | ✅ Ready | `chrome-extension/store-assets/screenshot-1-catalog.png` |
| Screenshot 2 | 1280×800 PNG | ✅ Ready | `chrome-extension/store-assets/screenshot-2-live-tv.png` |
| Screenshot 3 | 1280×800 PNG | ✅ Ready | `chrome-extension/store-assets/screenshot-3-remote-doctor.png` |
| Small Promo Tile | 440×280 PNG | ✅ Ready | `chrome-extension/store-assets/promo-small-440x280.png` |

---

## Permissions Justification

| Permission | Type | Justification |
|---|---|---|
| `storage` | permissions | Stores the user's local favorites, watch-later queue, playback history, Parental Control PIN, custom video links, and paired local TV token exclusively on the device. |
| `tabs` | permissions | Reads the active tab URL and title only when the popup or side panel is open so supported video links can be offered for one-click opening, and opens player tabs when clicked by the user. |
| `declarativeNetRequest` | permissions | Applies a local, static blocklist (`rules.json`) to block known third-party ad/tracker domains cleanly without inspecting or reading webpage contents. |
| `contextMenus` | permissions | Adds optional right-click actions to search selected movie titles or open a video link in CSOROFLIX. |
| `sidePanel` | permissions | Lets the user open CSOROFLIX in Chrome's built-in side panel alongside web pages. |
| `notifications` | permissions | Confirms user-triggered context menu actions and notifies the user when a local sleep timer expires. |
| `alarms` | permissions | Schedules the optional local sleep timer set by the user in Settings. |
| `https://zsirafmix.github.io/*` | host_permissions | Fetches the public, encrypted CSOROFLIX catalog, live channel schedules, search chunks, and catalog health reports hosted on GitHub Pages. |
| `http://*/*` | optional_host_permissions | Never requested at install; only requested dynamically for a specific user-entered local Wi-Fi IP address when the user explicitly pairs their TV in the Remote tab. |

---

## Privacy & Data Use

**Does the extension collect user data?** No

**Data Use Certification**
- [x] Data is NOT sold to third parties
- [x] Data is NOT used for purposes unrelated to the extension's core functionality
- [x] Data is NOT used for creditworthiness or lending purposes

## Privacy Policy

**Privacy Policy URL**
https://zsirafmix.github.io/csoroflix/webos-app/privacy.html

---

## Distribution & Developer Info

- **Visibility**: Public
- **Regions**: All regions
- **Homepage URL**: https://zsirafmix.github.io/csoroflix/
- **Support URL**: https://github.com/zsirafmix/csoroflix/issues
- **Package ZIP**: `dist/CSOROFLIX-chrome-extension-v1.0.19.zip`

## Version History

| Version | Date | Changes | Status |
|---|---|---|---|
| 1.0.19 | 2026-12-12 | Fixed TV search OK-button focus bounce, 12-col virtual keyboard with KERESÉS action, edge-to-edge zero-bezel playback on TV, and D-pad zoom/seek HUD controls. | Ready |
| 1.0.18 | 2026-12-10 | Full UI scale support across Chrome 66+, Settings fixes, direct browser launch on unsupported engines, and return to main menu after playback ends/stops. | Released |
| 1.0.17 | 2026-12-09 | Full VideaKid.hu catalog backfill, obfuscated title repair, responsive multi-screen scaling, and extended visitor/GeoIP analytics. | Released |
| 1.0.16 | 2026-12-08 | Red Donate & blue FB group buttons, simplified sidebar menu, Admin analytics dashboard, and responsive polish. | Released |
| 1.0.15 | 2026-12-07 | Added VideaKid.hu kids & family film support and optional PayPal support QR/link modal. | Released |
| 1.0.14 | 2026-12-06 | Initial Chrome Web Store release with full CSOROFLIX catalog, LIVE 10 channels, Wi-Fi Remote, Doctor status, Kids Lock, Side Panel, and AdBlock. | Submitted |
