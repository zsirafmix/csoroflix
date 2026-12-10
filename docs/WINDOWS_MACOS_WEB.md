# CSOROFLIX – Windows, macOS és Webes Használati Útmutató

Ez a leírás bemutatja a CSOROFLIX futtatását Windows és macOS rendszereken böngészőből, valamint az Android APK készítését és telepítését ezekről a rendszerekről.

---

## 1. Webes használat (Windows / macOS / Linux böngésző)

### Online verzió (Web / PWA & GitHub Pages)
Nincs szükség semmilyen telepítésre; nyissa meg bármely modern böngészőben (Chrome, Edge, Safari, Firefox):
- **Web / PWA főalkalmazás**: [https://csoroflix.giraffeland.hu/](https://csoroflix.giraffeland.hu/) (`web-pwa` ág, telepíthető PWA-ként is)
- **GitHub Pages tükör**: `https://zsirafmix.github.io/csoroflix/webos-app/index.html`
- **Adminisztrációs irányítópult**: `https://zsirafmix.github.io/csoroflix/admin/index.html`

A webes felületen a billentyűzet nyilaival + `Enter` / `Esc` billentyűkkel ugyanúgy vezérelhető, mint egy TV távirányítójával, de egérrel/touchpaddal is teljes értékűen használható. A bal oldali menüben közvetlenül elérhető az **Elalvásidőzítő** (`15–120 perc`) és a **PIN-záras Gyerek mód**, a beágyazott videóknál a nem blokkoló `iframe-mode` felső sávval akadálymentesen jóváhagyható a GDPR ablak, a teljes katalógus és `localStorage` pedig **`AES-256-CTR + HMAC-SHA256`** titkosítást használ.

### Helyi futtatás teszteléshez (Windows PowerShell / macOS Terminal)
```bash
git clone https://github.com/zsirafmix/csoroflix.git
cd csoroflix
python -m http.server 8080
```
*(macOS-en általában `python3 -m http.server 8080`)*  
Nyissa meg: `http://localhost:8080/webos-app/index.html`

### Microsoft Edge és Chrome böngésző-kiegészítők (Manifest V3)
Az `edge-extension/` és `chrome-extension/` mappák (és az elkészített `dist/CSOROFLIX-edge-extension-v1.0.18.zip` / `dist/CSOROFLIX-chrome-extension-v1.0.18.zip` csomagok) teljes értékű kiegészítőt adnak (gyorskereső, napi kiemelt ajánló, YouTube/Videa/Indavideo videófelismerés, Side Panel, Támogatás & FB csoport link, és kapcsolható `declarativeNetRequest` AdBlock):
1. Nyissa meg az Edge címsorában: `edge://extensions`
2. Kapcsolja be a **Fejlesztői mód** (*Developer mode*) kapcsolót.
3. Kattintson a **Kicsomagolt betöltése** (*Load unpacked*) gombra, és válassza ki az `edge-extension/` mappát (vagy a kicsomagolt zip tartalmát).

---

## 2. Android APK fordítása Windows és macOS alatt

Előfeltételek: **JDK 17** és **Android Studio / Android SDK**.

1. Másolja a `webos-app/` tartalmát a `android-app/app/src/main/assets/www/` mappába (kivéve az `appinfo.json` fájlt).
2. Hozza létre az `android-app/local.properties` fájlt az SDK útvonalával:
   - **Windows**: `sdk.dir=C:\\Users\\FELHASZNALO\\AppData\\Local\\Android\\Sdk`
   - **macOS**: `sdk.dir=/Users/FELHASZNALO/Library/Android/sdk`
3. Fordítás:
   - **Windows (PowerShell)**:
     ```powershell
     cd android-app
     .\gradlew.bat testDebugUnitTest assembleDebug
     ```
   - **macOS**:
     ```bash
     cd android-app
     ./gradlew testDebugUnitTest assembleDebug
     ```
   A kimeneti APK itt jön létre: `android-app/app/build/outputs/apk/debug/app-debug.apk`.

---

## 3. Telepítés Android készülékre Windowsról vagy macOS-ről

- **LocalSend alkalmazással**: Telepítse Windowsra vagy macOS-re a LocalSend desktop klienst ([localsend.org](https://localsend.org)), válassza ki az APK fájlt, és küldje át a telefonra vagy Android TV-re.
- **ADB-vel**:
  ```bash
  adb install -r dist/CSOROFLIX-android-v1.0.18.apk
  ```
