/* CSOROFLIX - Accent-Insensitive Chunked Search & TV Virtual Keyboard (ES5) */
(function (global) {
  "use strict";

  var cachedManifest = null;
  var loadedChunks = {};

  function foldAccents(str) {
    var s = String(str || "").toLowerCase();
    var map = {
      "á": "a", "à": "a", "â": "a", "ä": "a",
      "é": "e", "è": "e", "ê": "e", "ë": "e",
      "í": "i", "ì": "i", "î": "i", "ï": "i",
      "ó": "o", "ö": "o", "ő": "o", "ò": "o", "ô": "o",
      "ú": "u", "ü": "u", "ű": "u", "ù": "u", "û": "u",
      "ñ": "n", "ç": "c"
    };
    var out = "";
    for (var i = 0; i < s.length; i++) {
      var ch = s.charAt(i);
      out += map[ch] || ch;
    }
    return out;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadAllSearchEntries(cb) {
    global.CsoroflixCatalog.fetchEndpoint("search/index.json", {}, function (err, manifest) {
      if (err || !manifest) {
        cb(err || { message: "Keresési index nem elérhető." }, null, []);
        return;
      }
      cachedManifest = manifest;
      var chunks = manifest.chunks || [];
      if (!chunks.length) {
        cb(null, manifest, appendCustomEntries([]));
        return;
      }
      var all = [];
      var remaining = chunks.length;
      var failed = false;

      chunks.forEach(function (chunkMeta) {
        var path = chunkMeta.path;
        if (loadedChunks[path]) {
          all = all.concat(loadedChunks[path]);
          remaining--;
          if (remaining === 0 && !failed) cb(null, manifest, appendCustomEntries(all));
          return;
        }
        global.CsoroflixCatalog.fetchEndpoint(path, {}, function (cErr, chunkData) {
          if (cErr && !failed) {
            failed = true;
            cb(cErr, manifest, []);
            return;
          }
          var items = (chunkData && chunkData.items) ? chunkData.items : [];
          loadedChunks[path] = items;
          all = all.concat(items);
          remaining--;
          if (remaining === 0 && !failed) {
            cb(null, manifest, appendCustomEntries(all));
          }
        });
      });
    });
  }

  function appendCustomEntries(entries) {
    var customs = global.CsoroflixStorage.getCustomMovies();
    var out = entries.slice();
    for (var i = 0; i < customs.length; i++) {
      var m = customs[i];
      out.unshift({
        id: m.id,
        t: m.hungarian_title || "",
        ot: m.original_title || "",
        tf: foldAccents(m.hungarian_title || ""),
        otf: foldAccents(m.original_title || ""),
        sb: foldAccents((m.hungarian_title || "") + " " + (m.original_title || "") + " " + (m.year || "") + " " + (m.director || "")),
        y: m.year || null,
        g: m.categories || ["egyeb"],
        gn: m.genres || [],
        d: m.director || "",
        c: m.cast || [],
        r: m.rating || 0,
        rt: m.runtime || 0,
        cert: m.certification || "KN",
        l: m.available_languages || ["ismeretlen"],
        sub: m.subtitles || ["ismeretlen"],
        q: m.best_quality || "ismeretlen",
        p: m.poster_url || "",
        s: (m.sources || []).length
      });
    }
    return out;
  }

  var state = {
    query: "",
    genre: "",
    decade: "",
    minRating: 0,
    maxRuntime: 0,
    lang: "",
    subtitle: "",
    quality: "",
    cert: "",
    directOnly: false
  };

  function filterEntries(entries) {
    var q = foldAccents(state.query).replace(/^\s+|\s+$/g, "");
    var tokens = q ? q.split(/\s+/) : [];
    var out = [];

    for (var i = 0; i < entries.length; i++) {
      var e = entries[i];
      var certWrap = { id: e.id, certification: e.cert };
      if (!global.CsoroflixStorage.passesProfileFilter(certWrap)) continue;

      if (tokens.length) {
        var okTokens = true;
        for (var t = 0; t < tokens.length; t++) {
          if ((e.sb || "").indexOf(tokens[t]) === -1) {
            okTokens = false;
            break;
          }
        }
        if (!okTokens) continue;
      }

      if (state.genre && (!e.g || e.g.indexOf(state.genre) === -1)) continue;
      if (state.decade) {
        var dec = parseInt(state.decade, 10);
        if (!e.y || e.y < dec || e.y >= dec + 10) continue;
      }
      if (state.minRating && Number(e.r || 0) < state.minRating) continue;
      if (state.maxRuntime && Number(e.rt || 0) > state.maxRuntime) continue;
      if (state.lang && (!e.l || e.l.indexOf(state.lang) === -1)) continue;
      if (state.subtitle && (!e.sub || e.sub.indexOf(state.subtitle) === -1)) continue;
      if (state.quality && e.q !== state.quality) continue;
      if (state.cert && e.cert !== state.cert) continue;
      if (state.directOnly && !e.dp) continue;

      out.push({
        id: e.id,
        title: e.t,
        original_title: e.ot,
        year: e.y,
        genres: e.gn || [],
        categories: e.g || [],
        rating: e.r || 0,
        runtime: e.rt || 0,
        certification: e.cert || "KN",
        poster_url: e.p || "",
        quality: e.q || "ismeretlen",
        languages: e.l || [],
        source_count: e.s || 1
      });
    }
    return out;
  }

  var KEY_ROWS = [
    ["1","2","3","4","5","6","7","8","9","0"],
    ["Q","W","E","R","T","Z","U","I","O","P","Ő","Ú"],
    ["A","S","D","F","G","H","J","K","L","É","Á","Ű"],
    ["Í","Y","X","C","V","B","N","M","Ö","Ü","Ó"]
  ];

  function renderSearchView(container, helpers) {
    var isMobile = !!global.CSOROFLIX_IS_MOBILE;
    container.innerHTML =
      '<h1 class="page-title">Keresés és szűrés</h1>' +
      '<div class="search-layout">' +
        '<div class="search-left">' +
          '<div class="search-bar-row">' +
            '<input id="tvSearchInput" type="text" class="tv-input focusable" data-focus-id="search-input" value="' + escapeHtml(state.query) + '" placeholder="Írjon be filmcímet, színészt, rendezőt vagy évet...">' +
            '<button id="btnSearchSubmit" type="button" class="tv-btn tv-btn-primary focusable" data-focus-id="vk-submit">KERESÉS</button>' +
          '</div>' +
          '<div id="vkContainer"></div>' +
          '<div class="filter-row">' +
            '<button id="fltGenre" class="tv-btn focusable" data-focus-id="flt-genre">Műfaj: ' + (state.genre || "Mind") + '</button>' +
            '<button id="fltDecade" class="tv-btn focusable" data-focus-id="flt-decade">Évtized: ' + (state.decade ? state.decade + "-es" : "Mind") + '</button>' +
            '<button id="fltRating" class="tv-btn focusable" data-focus-id="flt-rating">Értékelés: ' + (state.minRating ? state.minRating + "+" : "Mind") + '</button>' +
            '<button id="fltRuntime" class="tv-btn focusable" data-focus-id="flt-runtime">Idő: ' + (state.maxRuntime ? "<=" + state.maxRuntime + "p" : "Mind") + '</button>' +
            '<button id="fltLang" class="tv-btn focusable" data-focus-id="flt-lang">Nyelv: ' + (state.lang || "Mind") + '</button>' +
            '<button id="fltSub" class="tv-btn focusable" data-focus-id="flt-sub">Felirat: ' + (state.subtitle || "Mind") + '</button>' +
            '<button id="fltQual" class="tv-btn focusable" data-focus-id="flt-qual">Minőség: ' + (state.quality || "Mind") + '</button>' +
            '<button id="fltCert" class="tv-btn focusable" data-focus-id="flt-cert">Korhatár: ' + (state.cert || "Mind") + '</button>' +
            '<button id="fltDirect" class="tv-btn focusable" data-focus-id="flt-direct">Csak TV MP4: ' + (state.directOnly ? "Igen" : "Mind") + '</button>' +
            '<button id="fltReset" class="tv-btn tv-btn-danger focusable" data-focus-id="flt-reset">Szűrők törlése</button>' +
          '</div>' +
        '</div>' +
        '<div class="search-right">' +
          '<h2 id="searchCountTitle" class="category-title">Találatok betöltése...</h2>' +
          '<div id="searchResultsGrid" class="movies-grid"></div>' +
        '</div>' +
      '</div>';

    var vk = document.getElementById("vkContainer");
    var html = "";
    for (var r = 0; r < KEY_ROWS.length; r++) {
      html += '<div class="vk-grid">';
      for (var c = 0; c < KEY_ROWS[r].length; c++) {
        var ch = KEY_ROWS[r][c];
        html += '<button type="button" class="vk-key focusable" data-key="' + ch + '" data-focus-id="vk-' + r + '-' + c + '">' + ch + '</button>';
      }
      html += '</div>';
    }
    html += '<div class="vk-actions-grid">' +
      '<button type="button" class="vk-key vk-wide focusable" data-key="SPACE" data-focus-id="vk-space">SZÓKÖZ</button>' +
      '<button type="button" class="vk-key vk-wide focusable" data-key="BACK" data-focus-id="vk-back">TÖRLÉS</button>' +
      '<button type="button" class="vk-key vk-wide focusable" data-key="CLEAR" data-focus-id="vk-clear">TÖRÖL</button>' +
      '<button type="button" class="vk-key vk-wide vk-search-cmd focusable" data-key="SUBMIT" data-focus-id="vk-cmd-search">KERESÉS</button>' +
      '</div>';
    vk.innerHTML = html;

    var ADMIN_SECRET_CODE = "19019";

    function checkAdminTrigger() {
      var trimmed = String(state.query || "").replace(/^\s+|\s+$/g, "");
      if (trimmed === ADMIN_SECRET_CODE && helpers && typeof helpers.openAdmin === "function") {
        state.query = "";
        helpers.openAdmin();
        return true;
      }
      return false;
    }

    var searchAnalyticsTimer = null;
    if (checkAdminTrigger()) return;

    var allEntries = [];
    function refreshResults() {
      if (checkAdminTrigger()) return;
      var inp = document.getElementById("tvSearchInput");
      if (inp && inp.value !== state.query) {
        inp.value = state.query;
      }
      var trimmedQ = String(state.query || "").replace(/^\s+|\s+$/g, "");
      if (trimmedQ.length >= 2 && trimmedQ !== ADMIN_SECRET_CODE && helpers && typeof helpers.trackEvent === "function") {
        if (searchAnalyticsTimer) clearTimeout(searchAnalyticsTimer);
        searchAnalyticsTimer = setTimeout(function () {
          helpers.trackEvent("search", { query: trimmedQ });
        }, 1200);
      }
      var matches = filterEntries(allEntries);
      var countEl = document.getElementById("searchCountTitle");
      var gridEl = document.getElementById("searchResultsGrid");
      if (!countEl || !gridEl) return;
      countEl.textContent = "Találatok (" + matches.length + " db)";
      if (!matches.length) {
        gridEl.innerHTML = '<p class="info-text">Nincs a keresési feltételeknek megfelelő film.</p>';
        return;
      }
      var limited = matches.slice(0, 24);
      gridEl.innerHTML = "";
      for (var i = 0; i < limited.length; i++) {
        gridEl.appendChild(helpers.createMovieCard(limited[i], "search-" + i));
      }
    }

    function submitSearch(moveFocusToResult) {
      var inp = document.getElementById("tvSearchInput");
      if (inp) {
        state.query = inp.value || state.query || "";
        try { inp.blur(); } catch (e) {}
      }
      refreshResults();
      if (moveFocusToResult !== false && global.CsoroflixNav) {
        if (!global.CsoroflixNav.focusById("card-search-0")) {
          global.CsoroflixNav.focusById("vk-submit");
        }
      }
    }

    var searchInp = document.getElementById("tvSearchInput");
    if (searchInp) {
      searchInp.addEventListener("input", function () {
        state.query = searchInp.value || "";
        refreshResults();
      });
      searchInp.addEventListener("keydown", function (ev) {
        var kc = ev.keyCode || ev.which;
        if (kc === 13 || kc === 23 || kc === 160 || ev.key === "Enter") {
          ev.preventDefault();
          ev.stopPropagation();
          submitSearch(true);
        }
      });
    }

    var submitBtn = document.getElementById("btnSearchSubmit");
    if (submitBtn) {
      submitBtn.onclick = function () { submitSearch(true); };
    }

    var vkButtons = vk.querySelectorAll(".vk-key");
    for (var k = 0; k < vkButtons.length; k++) {
      vkButtons[k].onclick = (function (btn) {
        return function () {
          var key = btn.getAttribute("data-key");
          if (key === "SUBMIT") {
            submitSearch(true);
            return;
          }
          if (key === "SPACE") state.query += " ";
          else if (key === "BACK") state.query = state.query.slice(0, -1);
          else if (key === "CLEAR") state.query = "";
          else state.query += key.toLowerCase();
          refreshResults();
        };
      })(vkButtons[k]);
    }

    if (!isMobile && global.CsoroflixNav) {
      global.CsoroflixNav.focusById("vk-1-0");
    }

    function cycleOption(btnId, field, options, labelsMap) {
      var btn = document.getElementById(btnId);
      if (!btn) return;
      btn.onclick = function () {
        var idx = options.indexOf(state[field]);
        state[field] = options[(idx + 1) % options.length];
        renderSearchView(container, helpers);
        global.CsoroflixNav.focusById(btn.getAttribute("data-focus-id"));
      };
    }

    cycleOption("fltGenre", "genre", ["", "akcio", "horror", "scifi", "vigjatek", "drama", "thriller", "magyar-filmek", "animacio", "klasszikus-filmek"]);
    cycleOption("fltDecade", "decade", ["", "2020", "2010", "2000", "1990", "1980", "1970", "1960"]);
    cycleOption("fltRating", "minRating", [0, 6, 7, 8]);
    cycleOption("fltRuntime", "maxRuntime", [0, 90, 120, 150]);
    cycleOption("fltLang", "lang", ["", "magyar", "feliratos"]);
    cycleOption("fltSub", "subtitle", ["", "magyar", "nincs"]);
    cycleOption("fltQual", "quality", ["", "4K", "1080p", "720p", "480p"]);
    cycleOption("fltCert", "cert", ["", "KN", "12", "16", "18"]);
    cycleOption("fltDirect", "directOnly", [false, true]);

    var resetBtn = document.getElementById("fltReset");
    if (resetBtn) {
      resetBtn.onclick = function () {
        state = { query: "", genre: "", decade: "", minRating: 0, maxRuntime: 0, lang: "", subtitle: "", quality: "", cert: "", directOnly: false };
        renderSearchView(container, helpers);
        global.CsoroflixNav.focusById("vk-1-0");
      };
    }

    loadAllSearchEntries(function (err, manifest, entries) {
      if (err) {
        var countEl = document.getElementById("searchCountTitle");
        if (countEl) countEl.textContent = "Keresési hiba: " + err.message;
        return;
      }
      allEntries = entries;
      refreshResults();
    });
  }

  global.CsoroflixSearch = {
    foldAccents: foldAccents,
    setQuery: function (q) {
      state.query = String(q || "");
    },
    renderSearchView: renderSearchView,
    clearCache: function () {
      cachedManifest = null;
      loadedChunks = {};
    }
  };
})(window);
