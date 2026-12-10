/* CSOROFLIX - Settings, Profiles, PIN Lock, Category Order & Watch Stats (ES5) */
(function (global) {
  "use strict";

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function applyVisualSettings() {
    var s = global.CsoroflixStorage.getSettings();
    var body = document.body;
    body.classList.remove("ui-normal", "ui-large", "ui-xlarge", "oled-save", "high-contrast", "energy-save", "no-animations", "mobile-mode", "tv-mode", "genuine-tv", "android-app");
    body.classList.add("ui-" + (s.uiSize || "large"));
    if (global.CSOROFLIX_IS_MOBILE) body.classList.add("mobile-mode");
    if (global.CSOROFLIX_IS_TV) body.classList.add("tv-mode");
    if (global.CSOROFLIX_IS_GENUINE_TV) body.classList.add("genuine-tv");
    if (global.CSOROFLIX_IS_ANDROID) body.classList.add("android-app");
    if (s.oledSave) body.classList.add("oled-save");
    if (s.highContrast) body.classList.add("high-contrast");
    if (s.energySave) body.classList.add("energy-save");
    if (s.disableAnimations) body.classList.add("no-animations");

    var prof = global.CsoroflixStorage.getActiveProfile();
    var badge = document.getElementById("activeProfileBadge");
    if (badge) {
      badge.textContent = "Profil: " + prof.name + (prof.isChild ? " (Gyerek szűrő)" : "");
    }
    var navKidsLbl = document.getElementById("navKidsLabel");
    var navKidsBtn = document.getElementById("navKidsBtn");
    if (navKidsLbl) {
      navKidsLbl.textContent = prof.isChild ? "Gyerek mód: BE" : "Gyerek mód: KI";
    }
    if (navKidsBtn) {
      if (prof.isChild) navKidsBtn.classList.add("nav-kids-on");
      else navKidsBtn.classList.remove("nav-kids-on");
    }
    var sleepMin = s.sleepTimerMinutes || 0;
    var navSleepLbl = document.getElementById("navSleepLabel");
    var navSleepBtn = document.getElementById("navSleepBtn");
    if (navSleepLbl) {
      navSleepLbl.textContent = sleepMin > 0 ? ("Alvás: " + sleepMin + " perc") : "Elalvásidőzítő";
    }
    if (navSleepBtn) {
      if (sleepMin > 0) navSleepBtn.classList.add("nav-sleep-on");
      else navSleepBtn.classList.remove("nav-sleep-on");
    }
    var adBadge = document.getElementById("adBlockBadge");
    var isAndroid = !!(global.CsoroflixAndroid && global.CsoroflixAndroid.isAdBlockEnabled);
    var adOn = s.adBlockEnabled !== false;
    if (isAndroid && typeof s.adBlockEnabled === "boolean") {
      try {
        if (global.CsoroflixAndroid.isAdBlockEnabled() !== adOn && global.CsoroflixAndroid.setAdBlockEnabled) {
          global.CsoroflixAndroid.setAdBlockEnabled(adOn);
        }
      } catch (e) {}
    }
    if (adBadge) {
      if (isAndroid && adOn) {
        var blockedCnt = 0;
        try {
          if (global.CsoroflixAndroid.getAdBlockBlockedCount) {
            blockedCnt = global.CsoroflixAndroid.getAdBlockBlockedCount() || 0;
          }
        } catch (e2) {}
        adBadge.textContent = blockedCnt > 0 ? ("AdBlock: BE (" + blockedCnt + ")") : "AdBlock: BE";
        adBadge.classList.remove("hidden");
      } else {
        adBadge.classList.add("hidden");
      }
    }
  }

  function renderSettingsView(container, helpers) {
    var s = global.CsoroflixStorage.getSettings();
    var prof = global.CsoroflixStorage.getActiveProfile();
    var profiles = global.CsoroflixStorage.listProfiles();
    var allCats = helpers.getAllCategoryDefs();

    var uiLabels = { normal: "Normál", large: "Nagy (ajánlott)", xlarge: "Extra nagy" };
    var profButtons = "";
    for (var i = 0; i < profiles.length; i++) {
      var p = profiles[i];
      profButtons += '<button class="tv-btn ' + (p.id === prof.id ? 'tv-btn-primary ' : '') + 'focusable" data-prof-id="' + escapeHtml(p.id) + '" data-focus-id="set-prof-' + i + '">' +
        escapeHtml(p.name) + (p.isChild ? " [Gyerek]" : "") + '</button>';
    }

    var catRowsHtml = "";
    var orderedCats = helpers.getOrderedCategoryDefs(true);
    for (var c = 0; c < orderedCats.length; c++) {
      var cat = orderedCats[c];
      var isHidden = prof.hiddenCategories.indexOf(cat.slug) !== -1;
      var isLocked = !!prof.lockedCategories[cat.slug];
      var isFavGenre = prof.favoriteGenres.indexOf(cat.slug) !== -1;
      catRowsHtml +=
        '<div class="settings-row">' +
          '<span class="info-text" style="color:#fff;font-weight:700;">' + escapeHtml(cat.name) + (isHidden ? " (Rejtett)" : "") + (isLocked ? " [PIN]" : "") + '</span>' +
          '<div style="display:flex;gap:10px;flex-wrap:wrap;">' +
            '<button class="tv-btn focusable" data-cat-up="' + cat.slug + '" data-focus-id="cat-up-' + c + '">Fel</button>' +
            '<button class="tv-btn focusable" data-cat-down="' + cat.slug + '" data-focus-id="cat-dn-' + c + '">Le</button>' +
            '<button class="tv-btn focusable" data-cat-hide="' + cat.slug + '" data-focus-id="cat-hd-' + c + '">' + (isHidden ? "Megjelenítés" : "Elrejtés") + '</button>' +
            '<button class="tv-btn focusable" data-cat-lock="' + cat.slug + '" data-focus-id="cat-lk-' + c + '">' + (isLocked ? "PIN feloldás" : "PIN zárolás") + '</button>' +
            '<button class="tv-btn focusable" data-cat-fav="' + cat.slug + '" data-focus-id="cat-fv-' + c + '">' + (isFavGenre ? "Kedvenc műfaj ✓" : "Kedvencnek jelöl") + '</button>' +
          '</div>' +
        '</div>';
    }

    container.innerHTML =
      '<h1 class="page-title">Beállítások és profilok</h1>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Helyi felhasználói profilok</h2>' +
        '<p class="info-text" style="margin-bottom:14px;">Megjegyzés: A helyi gyerekprofil és korhatárszűrés csak az alkalmazáson belüli megjelenítést szűri, nem helyettesíti az LG televízió rendszerszintű gyermekvédelmét.</p>' +
        '<div style="display:flex;gap:14px;flex-wrap:wrap;margin-bottom:18px;">' + profButtons + '</div>' +
        '<div style="display:flex;gap:14px;flex-wrap:wrap;">' +
          '<input id="newProfileName" type="text" class="tv-input focusable" style="max-width:460px;margin:0;" placeholder="Új profil neve..." data-focus-id="set-new-prof-name">' +
          '<button id="btnAddAdultProf" class="tv-btn focusable" data-focus-id="set-add-prof">Új normál profil</button>' +
          '<button id="btnAddChildProf" class="tv-btn focusable" data-focus-id="set-add-child">Új gyerekprofil</button>' +
        '</div>' +
      '</div>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Filmnézési statisztikák (' + escapeHtml(prof.name) + ')</h2>' +
        '<p class="info-text">Elindított filmek: <strong>' + (prof.stats.startedCount || 0) + '</strong> • Befejezett filmek: <strong>' + (prof.stats.completedCount || 0) + '</strong> • Összes nézési idő: <strong>' + (prof.stats.totalMinutes || 0) + ' perc</strong> • Kedvencek: <strong>' + prof.favorites.length + '</strong> • Megnézendő: <strong>' + prof.watchLater.length + '</strong></p>' +
      '</div>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Kijelző, olvashatóság és kényelmi módok</h2>' +
        '<div class="settings-row"><span class="info-text">Kezelőfelület mérete</span><button id="btnUiSize" class="tv-btn tv-btn-primary focusable" data-focus-id="set-uisize">' + (uiLabels[s.uiSize] || "Nagy") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Nagy kontrasztú üzemmód</span><button id="btnHighContrast" class="tv-btn focusable" data-focus-id="set-hc">' + (s.highContrast ? "Bekapcsolva" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">OLED-kijelzőt kímélő üzemmód</span><button id="btnOled" class="tv-btn focusable" data-focus-id="set-oled">' + (s.oledSave ? "Bekapcsolva" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Energiatakarékos megjelenítés</span><button id="btnEnergy" class="tv-btn focusable" data-focus-id="set-energy">' + (s.energySave ? "Bekapcsolva" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Animációk kikapcsolása</span><button id="btnNoAnim" class="tv-btn focusable" data-focus-id="set-anim">' + (s.disableAnimations ? "Bekapcsolva" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Automatikus képernyő-elsötétítés</span><button id="btnAutoDim" class="tv-btn focusable" data-focus-id="set-dim">' + (s.autoDimMinutes ? s.autoDimMinutes + " perc" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Alvásidőzítő</span><button id="btnSetSleep" class="tv-btn focusable" data-focus-id="set-sleep">' + (s.sleepTimerMinutes ? s.sleepTimerMinutes + " perc" : "Kikapcsolva") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Reklám- és előugró ablak blokkoló (AdBlock)</span><button id="btnAdBlock" class="tv-btn focusable" data-focus-id="set-adblock">' +
          ((s.adBlockEnabled !== false) ? "Bekapcsolva" : "Kikapcsolva") +
          (global.CsoroflixAndroid && global.CsoroflixAndroid.getAdBlockBlockedCount
            ? (" (" + (global.CsoroflixAndroid.getAdBlockBlockedCount() || 0) + " blokkolva)")
            : "") +
        '</button></div>' +
        '<div class="settings-row"><span class="info-text">Magyar filmek előnyben részesítése</span><button id="btnPreferHu" class="tv-btn focusable" data-focus-id="set-hu">' + (s.preferHungarianMovies ? "Igen" : "Nem") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Már megtekintett filmek elrejtése</span><button id="btnHideWatched" class="tv-btn focusable" data-focus-id="set-hw">' + (s.hideWatched ? "Igen" : "Nem") + '</button></div>' +
        '<div class="settings-row"><span class="info-text">Korhatárszűrés (aktuális profil)</span><button id="btnMaxAge" class="tv-btn focusable" data-focus-id="set-age">' + (prof.maxAgeRating || 18) + '+ év</button></div>' +
        '<div class="settings-row"><span class="info-text">Automatikus forrásváltás felajánlása hiba esetén</span><button id="btnAutoNextSrc" class="tv-btn focusable" data-focus-id="set-ns">' + (s.autoOfferNextSource ? "Igen" : "Nem") + '</button></div>' +
      '</div>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Online katalógus, Web Relay és PIN-kód</h2>' +
        '<p class="info-text">Katalógus alap URL (egyéni domainen vagy GitHub Pages-en automatikusan beáll):</p>' +
        '<input id="inpCatalogUrl" type="text" class="tv-input focusable" value="' + escapeHtml(s.catalogBaseUrl || "") + '" placeholder="https://domain.hu/database/" data-focus-id="set-cat-url">' +
        '<p class="info-text">Webes Távirányító Relé URL (PHP tárhelyen alapértelmezett: ./api/remote-relay.php):</p>' +
        '<input id="inpRelayUrl" type="text" class="tv-input focusable" value="' + escapeHtml(s.remoteRelayUrl || "./api/remote-relay.php") + '" placeholder="./api/remote-relay.php" data-focus-id="set-relay-url">' +
        '<p class="info-text">Opcionális Videa PlayerAPI kulcs (csak engedélyezett webes domain esetén):</p>' +
        '<input id="inpPlayerApiKey" type="text" class="tv-input focusable" value="' + escapeHtml(s.playerApiKey || "") + '" placeholder="PlayerAPI kulcs (opcionális)" data-focus-id="set-api-key">' +
        '<p class="info-text">Gyerekzár és kategóriazárolási PIN-kód (4 számjegy, jelenlegi módosítása):</p>' +
        '<div style="display:flex;gap:14px;flex-wrap:wrap;align-items:center;">' +
          '<input id="inpPinCode" type="password" inputmode="numeric" class="tv-input focusable" style="max-width:240px;margin:0;" maxlength="4" placeholder="Új 4 jegyű PIN" data-focus-id="set-pin">' +
          '<button id="btnSaveConn" class="tv-btn tv-btn-primary focusable" data-focus-id="set-save-conn">Mentés és adatbázis újratöltése</button>' +
        '</div>' +
      '</div>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Web / PWA telepítés, Szinkronkód és Könyvjelző-eszköz</h2>' +
        '<p class="info-text" style="margin-bottom:14px;">Használd önálló alkalmazásként telefonon/gépen, vidd át a kedvenceidet egy szinkronkóddal, vagy küldj be bármely böngészőből videót kiegészítő nélkül.</p>' +
        '<div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;">' +
          '<button id="btnInstallPwa" class="tv-btn tv-btn-primary focusable" data-focus-id="set-pwa-install">Alkalmazás telepítése (PWA)</button>' +
          '<button id="btnExportSync" class="tv-btn focusable" data-focus-id="set-export-sync">Profil-szinkronkód exportálása</button>' +
          '<button id="btnImportSync" class="tv-btn focusable" data-focus-id="set-import-sync">Szinkronkód betöltése</button>' +
          '<button id="btnShowBookmarklet" class="tv-btn focusable" data-focus-id="set-bookmarklet">Böngészős Beküldő (Bookmarklet)</button>' +
        '</div>' +
      '</div>' +

      '<div class="panel-box">' +
        '<h2 class="category-title">Kategóriák sorrendje, elrejtése és PIN-zárolása</h2>' +
        catRowsHtml +
      '</div>';

    function guardProtectedAction(title, desc, fn) {
      if (helpers.requestPin) {
        helpers.requestPin(title, desc, fn);
      } else {
        fn();
      }
    }

    // Bind profile switching (leaving child mode requires PIN)
    var pBtns = container.querySelectorAll("[data-prof-id]");
    for (var pb = 0; pb < pBtns.length; pb++) {
      pBtns[pb].onclick = (function (btn) {
        return function () {
          var targetId = btn.getAttribute("data-prof-id");
          var targetProf = null;
          for (var j = 0; j < profiles.length; j++) {
            if (profiles[j].id === targetId) { targetProf = profiles[j]; break; }
          }
          var doSwitch = function () {
            global.CsoroflixStorage.switchProfile(targetId);
            applyVisualSettings();
            renderSettingsView(container, helpers);
            global.CsoroflixNav.focusById(btn.getAttribute("data-focus-id"));
          };
          if (prof.isChild && (!targetProf || !targetProf.isChild)) {
            guardProtectedAction("Gyerekzár feloldása", "Felnőtt profilra váltáshoz adja meg a 4 jegyű PIN-kódot:", doSwitch);
          } else {
            doSwitch();
          }
        };
      })(pBtns[pb]);
    }

    document.getElementById("btnAddAdultProf").onclick = function () {
      var name = String(document.getElementById("newProfileName").value || "").replace(/^\s+|\s+$/g, "");
      if (!name) {
        helpers.showModal("Hiányzó profilnév", "<p>Kérjük, írja be az új normál profil nevét a beviteli mezőbe!</p>");
        return;
      }
      var doCreate = function () {
        if (global.CsoroflixStorage.createProfile(name, false)) {
          rerenderAndFocus("set-add-prof");
        }
      };
      if (prof.isChild) {
        guardProtectedAction("Gyerekzár aktív", "Normál profil létrehozásához adja meg a 4 jegyű PIN-kódot:", doCreate);
      } else {
        doCreate();
      }
    };
    document.getElementById("btnAddChildProf").onclick = function () {
      var name = String(document.getElementById("newProfileName").value || "").replace(/^\s+|\s+$/g, "");
      if (!name) {
        helpers.showModal("Hiányzó profilnév", "<p>Kérjük, írja be az új gyerekprofil nevét a beviteli mezőbe!</p>");
        return;
      }
      if (global.CsoroflixStorage.createProfile(name, true)) {
        rerenderAndFocus("set-add-child");
      }
    };

    function rerenderAndFocus(focusId) {
      applyVisualSettings();
      renderSettingsView(container, helpers);
      global.CsoroflixNav.focusById(focusId);
    }

    document.getElementById("btnUiSize").onclick = function () {
      var order = ["normal", "large", "xlarge"];
      var next = order[(order.indexOf(s.uiSize || "large") + 1) % order.length];
      global.CsoroflixStorage.updateSettings({ uiSize: next });
      rerenderAndFocus("set-uisize");
    };
    document.getElementById("btnHighContrast").onclick = function () {
      global.CsoroflixStorage.updateSettings({ highContrast: !s.highContrast });
      rerenderAndFocus("set-hc");
    };
    document.getElementById("btnOled").onclick = function () {
      global.CsoroflixStorage.updateSettings({ oledSave: !s.oledSave });
      rerenderAndFocus("set-oled");
    };
    document.getElementById("btnEnergy").onclick = function () {
      global.CsoroflixStorage.updateSettings({ energySave: !s.energySave });
      rerenderAndFocus("set-energy");
    };
    document.getElementById("btnNoAnim").onclick = function () {
      global.CsoroflixStorage.updateSettings({ disableAnimations: !s.disableAnimations });
      rerenderAndFocus("set-anim");
    };
    document.getElementById("btnAutoDim").onclick = function () {
      var opts = [0, 5, 10, 20];
      var next = opts[(opts.indexOf(s.autoDimMinutes || 0) + 1) % opts.length];
      global.CsoroflixStorage.updateSettings({ autoDimMinutes: next });
      if (helpers.resetDimTimer) helpers.resetDimTimer();
      rerenderAndFocus("set-dim");
    };
    document.getElementById("btnSetSleep").onclick = function () {
      var opts = [0, 15, 30, 60, 90];
      var next = opts[(opts.indexOf(s.sleepTimerMinutes || 0) + 1) % opts.length];
      global.CsoroflixStorage.updateSettings({ sleepTimerMinutes: next });
      global.CsoroflixPlayer.setSleepTimer(next);
      rerenderAndFocus("set-sleep");
    };
    document.getElementById("btnAdBlock").onclick = function () {
      var nextVal = (s.adBlockEnabled === false);
      global.CsoroflixStorage.updateSettings({ adBlockEnabled: nextVal });
      if (global.CsoroflixAndroid && global.CsoroflixAndroid.setAdBlockEnabled) {
        try { global.CsoroflixAndroid.setAdBlockEnabled(nextVal); } catch (e) {}
      }
      rerenderAndFocus("set-adblock");
    };
    document.getElementById("btnPreferHu").onclick = function () {
      global.CsoroflixStorage.updateSettings({ preferHungarianMovies: !s.preferHungarianMovies });
      rerenderAndFocus("set-hu");
    };
    document.getElementById("btnHideWatched").onclick = function () {
      global.CsoroflixStorage.updateSettings({ hideWatched: !s.hideWatched });
      rerenderAndFocus("set-hw");
    };
    document.getElementById("btnMaxAge").onclick = function () {
      var ages = [6, 12, 16, 18];
      var next = ages[(ages.indexOf(prof.maxAgeRating || 18) + 1) % ages.length];
      var applyAge = function () {
        prof.maxAgeRating = next;
        global.CsoroflixStorage.save();
        rerenderAndFocus("set-age");
      };
      if (prof.isChild && next > 12) {
        guardProtectedAction("Korhatár módosítása", "A gyerekprofil korhatárának emeléséhez adja meg a PIN-kódot:", applyAge);
      } else {
        applyAge();
      }
    };
    document.getElementById("btnAutoNextSrc").onclick = function () {
      global.CsoroflixStorage.updateSettings({ autoOfferNextSource: !s.autoOfferNextSource });
      rerenderAndFocus("set-ns");
    };

    document.getElementById("btnSaveConn").onclick = function () {
      var url = document.getElementById("inpCatalogUrl").value;
      var relayUrl = document.getElementById("inpRelayUrl") ? document.getElementById("inpRelayUrl").value : "./api/remote-relay.php";
      var apiKey = document.getElementById("inpPlayerApiKey").value;
      var pin = document.getElementById("inpPinCode").value;
      if (pin && !/^\d{4}$/.test(pin)) {
        helpers.showModal("Érvénytelen PIN-kód", "<p>Az új PIN-kódnak pontosan 4 számjegyből kell állnia.</p>");
        return;
      }
      var commitSave = function () {
        global.CsoroflixStorage.updateSettings({ catalogBaseUrl: url, remoteRelayUrl: relayUrl, playerApiKey: apiKey });
        if (pin) global.CsoroflixStorage.setPinCode(pin);
        global.CsoroflixCatalog.clearMemoryCache();
        global.CsoroflixSearch.clearCache();
        helpers.showModal("Beállítások elmentve", "A katalógus és megjelenítési beállítások frissültek.", [
          { label: "RENDBEN", primary: true, onClick: function () { helpers.closeModal(); helpers.reloadCatalog(); } }
        ]);
      };
      var needPinCheck = !!pin && (prof.isChild || !(global.CsoroflixStorage.isDefaultPin && global.CsoroflixStorage.isDefaultPin()));
      if (needPinCheck) {
        guardProtectedAction("PIN-kód módosítása", "A PIN-kód megváltoztatásához adja meg a jelenlegi 4 jegyű PIN-kódot:", commitSave);
      } else {
        commitSave();
      }
    };

    var pwaBtn = document.getElementById("btnInstallPwa");
    if (pwaBtn) {
      pwaBtn.onclick = function () {
        if (global.CsoroflixPwaInstallPrompt) {
          global.CsoroflixPwaInstallPrompt.prompt();
          global.CsoroflixPwaInstallPrompt = null;
        } else {
          helpers.showModal(
            "Telepítés alkalmazásként (PWA)",
            "<p>A böngészőből közvetlenül is telepítheti a főképernyőre / asztalra:</p>" +
            "<p>• <strong>Chrome / Edge (PC és Android):</strong> Kattintson a címsor jobb szélén lévő <em>Telepítés</em> ikonra vagy a menü <em>Alkalmazás telepítése</em> pontjára.</p>" +
            "<p>• <strong>iPhone / iPad Safari:</strong> Kattintson a <em>Megosztás</em> gombra → <em>Főképernyőhöz adás</em>.</p>",
            [{ label: "ÉRTETTEM", primary: true, onClick: helpers.closeModal }]
          );
        }
      };
    }

    var expBtn = document.getElementById("btnExportSync");
    if (expBtn) {
      expBtn.onclick = function () {
        var code = global.CsoroflixStorage.exportSyncCode ? global.CsoroflixStorage.exportSyncCode() : "";
        helpers.showModal(
          "Profil-szinkronkód exportálása",
          "<p>Másolja ki ezt a titkosított kódot, majd egy másik eszközön a <strong>Szinkronkód betöltése</strong> gombbal állítsa vissza a kedvenceit, előzményeit és profiljait:</p>" +
          '<textarea id="syncExportBox" class="tv-input" rows="4" readonly style="font-size:16px;">' + escapeHtml(code) + "</textarea>",
          [
            {
              label: "MÁSOLÁS VÁGÓLAPRA",
              primary: true,
              onClick: function () {
                var el = document.getElementById("syncExportBox");
                if (el) { el.select(); try { document.execCommand("copy"); } catch (e) {} }
                if (navigator.clipboard && navigator.clipboard.writeText) {
                  navigator.clipboard.writeText(code).catch(function () {});
                }
                helpers.closeModal();
              }
            },
            { label: "BEZÁRÁS", onClick: helpers.closeModal }
          ]
        );
      };
    }

    var impBtn = document.getElementById("btnImportSync");
    if (impBtn) {
      impBtn.onclick = function () {
        helpers.showModal(
          "Profil-szinkronkód betöltése",
          "<p>Illessze be a másik eszközről kimásolt szinkronkódot:</p>" +
          '<textarea id="syncImportBox" class="tv-input" rows="4" placeholder="CSRX1:..."></textarea>',
          [
            {
              label: "BETÖLTÉS",
              primary: true,
              onClick: function () {
                var val = (document.getElementById("syncImportBox") || {}).value || "";
                if (global.CsoroflixStorage.importSyncCode && global.CsoroflixStorage.importSyncCode(val)) {
                  helpers.closeModal();
                  helpers.reloadCatalog();
                } else {
                  helpers.showModal("Hibás szinkronkód", "<p>A megadott kód sérült vagy érvénytelen.</p>");
                }
              }
            },
            { label: "MÉGSE", onClick: helpers.closeModal }
          ]
        );
      };
    }

    var bmBtn = document.getElementById("btnShowBookmarklet");
    if (bmBtn) {
      bmBtn.onclick = function () {
        var base = (window.location.origin || "") + (window.location.pathname || "/index.html");
        var code = "javascript:(function(){window.open('" + base + "?addurl='+encodeURIComponent(location.href)+'&title='+encodeURIComponent(document.title),'_blank');})();";
        helpers.showModal(
          "Böngészős Videó-beküldő (Bookmarklet)",
          "<p>Húzza az alábbi gombot a Firefox / Chrome / Safari könyvjelzősávjára! Ha bármely videómegosztón rákkattint, bővítmény nélkül azonnal megnyitja a videót ezen a honlapon:</p>" +
          '<p style="margin:14px 0;"><a href="' + escapeHtml(code) + '" class="tv-btn tv-btn-primary" style="display:inline-block;text-decoration:none;">&#9654; + CSOROFLIX Beküldés</a></p>',
          [{ label: "BEZÁRÁS", primary: true, onClick: helpers.closeModal }]
        );
      };
    }

    // Category customization handlers
    var allSlugs = allCats.map(function (c) { return c.slug; });
    function bindCatBtns(attr, fn, requirePinCheck) {
      var list = container.querySelectorAll("[" + attr + "]");
      for (var i = 0; i < list.length; i++) {
        list[i].onclick = (function (btn) {
          return function () {
            var slug = btn.getAttribute(attr);
            var run = function () {
              fn(slug);
              rerenderAndFocus(btn.getAttribute("data-focus-id"));
            };
            if (requirePinCheck && requirePinCheck(slug)) {
              guardProtectedAction("PIN-kód szükséges", "A zárolás vagy láthatóság módosításához adja meg a 4 jegyű PIN-kódot:", run);
            } else {
              run();
            }
          };
        })(list[i]);
      }
    }
    bindCatBtns("data-cat-up", function (slug) { global.CsoroflixStorage.moveCategoryOrder(slug, -1, allSlugs); });
    bindCatBtns("data-cat-down", function (slug) { global.CsoroflixStorage.moveCategoryOrder(slug, 1, allSlugs); });
    bindCatBtns("data-cat-hide", function (slug) { global.CsoroflixStorage.toggleCategoryHidden(slug); }, function (slug) {
      return prof.isChild && (prof.hiddenCategories.indexOf(slug) !== -1 || !!prof.lockedCategories[slug]);
    });
    bindCatBtns("data-cat-lock", function (slug) { global.CsoroflixStorage.toggleCategoryLock(slug); }, function (slug) {
      return !!prof.lockedCategories[slug] || prof.isChild;
    });
    bindCatBtns("data-cat-fav", function (slug) { global.CsoroflixStorage.toggleFavoriteGenre(slug); });
  }

  global.CsoroflixSettings = {
    applyVisualSettings: applyVisualSettings,
    renderSettingsView: renderSettingsView
  };
})(window);
