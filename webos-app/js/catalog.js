/* CSOROFLIX - Paginated JSON Catalog Client with Retry, Offline Cache & Demo Mode (ES5) */
(function (global) {
  "use strict";

  var memCache = {};
  var pausedForPlayback = false;
  var activePreloads = 0;
  var preloadQueue = [];

  function getBaseUrl() {
    var settings = global.CsoroflixStorage.getSettings();
    var url = (settings.catalogBaseUrl || "").replace(/^\s+|\s+$/g, "");
    if (url && url.charAt(url.length - 1) !== "/") {
      url += "/";
    }
    return url;
  }

  function isDemoOnly() {
    return !getBaseUrl();
  }

  function getFromDemoBundle(relPath) {
    var b = global.CSOROFLIX_DEMO_BUNDLE;
    if (!b) return null;
    if (relPath === "catalog.json") return b.catalog;
    if (relPath === "status.json") return b.status;
    if (relPath === "featured.json") return b.featured;
    if (relPath === "latest.json") return b.latest;
    if (relPath === "popular.json") return b.popular;
    if (relPath === "genres.json") return b.genres;
    if (relPath === "search/index.json") return b.search_index;
    if (b.genre_pages && b.genre_pages[relPath]) return b.genre_pages[relPath];
    if (b.search_chunks && b.search_chunks[relPath]) return b.search_chunks[relPath];
    if (relPath.indexOf("movies/") === 0 && b.movies) {
      var id = relPath.slice(7).replace(/\.json$/, "");
      if (b.movies[id]) return b.movies[id];
    }
    return null;
  }

  function xhrJson(url, attempt, maxAttempts, onSuccess, onError) {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", url, true);
    xhr.timeout = 10000;
    xhr.onreadystatechange = function () {
      if (xhr.readyState !== 4) return;
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          var parsed = JSON.parse(xhr.responseText);
          onSuccess(parsed);
        } catch (parseErr) {
          onError({ type: "corrupt_json", message: "Sérült JSON-fájl érkezett a szerverről." });
        }
      } else if (attempt < maxAttempts) {
        setTimeout(function () {
          xhrJson(url, attempt + 1, maxAttempts, onSuccess, onError);
        }, attempt * 700);
      } else {
        onError({
          type: xhr.status === 0 ? "network_offline" : "http_error",
          status: xhr.status,
          message: xhr.status === 0
            ? "Nem érhető el az online katalógus (internetkapcsolati hiba)."
            : "A katalógusszerver hibát jelzett (HTTP " + xhr.status + ")."
        });
      }
    };
    xhr.ontimeout = function () {
      if (attempt < maxAttempts) {
        setTimeout(function () {
          xhrJson(url, attempt + 1, maxAttempts, onSuccess, onError);
        }, attempt * 700);
      } else {
        onError({ type: "timeout", message: "Lassú internetkapcsolat: a kérés időtúllépés miatt megszakadt." });
      }
    };
    xhr.onerror = function () {
      if (attempt < maxAttempts) {
        setTimeout(function () {
          xhrJson(url, attempt + 1, maxAttempts, onSuccess, onError);
        }, attempt * 700);
      } else {
        onError({ type: "network_offline", message: "Nincs elérhető internetkapcsolat vagy a GitHub Pages nem válaszol." });
      }
    };
    try {
      xhr.send(null);
    } catch (e) {
      onError({ type: "network_offline", message: "Hálózati kérés sikertelen." });
    }
  }

  function fetchEndpoint(relPath, options, cb) {
    options = options || {};
    var forceRefresh = !!options.forceRefresh;

    // Check custom local movies first if requesting a movie detail
    if (relPath.indexOf("movies/") === 0) {
      var targetId = relPath.slice(7).replace(/\.json$/, "");
      var customs = global.CsoroflixStorage.getCustomMovies();
      for (var i = 0; i < customs.length; i++) {
        if (customs[i].id === targetId) {
          cb(null, customs[i], { source: "local_custom" });
          return;
        }
      }
    }

    if (!forceRefresh && memCache[relPath]) {
      cb(null, memCache[relPath], { source: "memory" });
      return;
    }

    var base = getBaseUrl();
    if (!base) {
      var demoObj = getFromDemoBundle(relPath);
      if (demoObj) {
        memCache[relPath] = demoObj;
        cb(null, demoObj, { source: "demo", demo: true });
      } else {
        cb({ type: "not_found", message: "A kért adat nem található a mintaadatbázisban." });
      }
      return;
    }

    var fullUrl = base + relPath + (forceRefresh ? "?_t=" + Date.now() : "");
    xhrJson(fullUrl, 1, 3, function (data) {
      memCache[relPath] = data;
      global.CsoroflixStorage.cacheSet(relPath, data);
      cb(null, data, { source: "online", demo: !!data.demo_mode });
    }, function (err) {
      var cached = global.CsoroflixStorage.cacheGet(relPath);
      if (cached) {
        memCache[relPath] = cached;
        cb(null, cached, { source: "offline_cache", offline: true, warning: err.message });
      } else {
        var demoFallback = getFromDemoBundle(relPath);
        if (demoFallback && options.allowDemoFallback) {
          cb(null, demoFallback, { source: "demo_fallback", offline: true, demo: true, warning: err.message });
        } else {
          cb(err);
        }
      }
    });
  }

  function clearMemoryCache() {
    memCache = {};
  }

  function pumpPreload() {
    if (pausedForPlayback || activePreloads >= 3 || preloadQueue.length === 0) return;
    var url = preloadQueue.shift();
    if (!url) return;
    activePreloads++;
    var img = new Image();
    img.onload = img.onerror = function () {
      activePreloads--;
      pumpPreload();
    };
    img.src = url;
  }

  function preloadImages(urls) {
    if (pausedForPlayback || !urls) return;
    for (var i = 0; i < urls.length && preloadQueue.length < 18; i++) {
      if (urls[i]) preloadQueue.push(urls[i]);
    }
    pumpPreload();
  }

  global.CsoroflixCatalog = {
    getBaseUrl: getBaseUrl,
    isDemoOnly: isDemoOnly,
    fetchEndpoint: fetchEndpoint,
    clearMemoryCache: clearMemoryCache,
    preloadImages: preloadImages,
    pauseBackgroundTasks: function () {
      pausedForPlayback = true;
      preloadQueue = [];
    },
    resumeBackgroundTasks: function () {
      pausedForPlayback = false;
    }
  };
})(window);
