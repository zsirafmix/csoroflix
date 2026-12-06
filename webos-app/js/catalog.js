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
    if (relPath === "live_tv.json") return b.live_tv;
    if (relPath === "doctor_report.json") return b.doctor_report;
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
        if (customs[i].id === targetId && (!isAndroidApp() || !isArchiveMovie(customs[i]))) {
          cb(null, sanitizeForPlatform(relPath, customs[i]), { source: "local_custom" });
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
        demoObj = sanitizeForPlatform(relPath, demoObj);
        memCache[relPath] = demoObj;
        cb(null, demoObj, { source: "demo", demo: true });
      } else {
        cb({ type: "not_found", message: "A kért adat nem található a mintaadatbázisban." });
      }
      return;
    }

    var fullUrl = base + relPath + (forceRefresh ? "?_t=" + Date.now() : "");
    xhrJson(fullUrl, 1, 3, function (data) {
      var cleanData = sanitizeForPlatform(relPath, data);
      memCache[relPath] = cleanData;
      global.CsoroflixStorage.cacheSet(relPath, cleanData);
      cb(null, cleanData, { source: "online", demo: !!cleanData.demo_mode });
    }, function (err) {
      var cached = global.CsoroflixStorage.cacheGet(relPath);
      if (cached) {
        var cleanCached = sanitizeForPlatform(relPath, cached);
        memCache[relPath] = cleanCached;
        cb(null, cleanCached, { source: "offline_cache", offline: true, warning: err.message });
      } else {
        var demoFallback = getFromDemoBundle(relPath);
        if (demoFallback && options.allowDemoFallback) {
          cb(null, sanitizeForPlatform(relPath, demoFallback), { source: "demo_fallback", offline: true, demo: true, warning: err.message });
        } else {
          cb(err);
        }
      }
    });
  }

  function isAndroidApp() {
    return !!(global.CSOROFLIX_IS_ANDROID || global.CsoroflixAndroid);
  }

  function isArchiveSource(src) {
    if (!src) return false;
    if (String(src.provider || "").toLowerCase() === "archive") return true;
    var u = (String(src.embed_url || "") + " " + String(src.watch_url || "") + " " + String(src.label || "")).toLowerCase();
    return u.indexOf("archive.org") !== -1 || u.indexOf("internet archive") !== -1;
  }

  function isArchiveMovie(item) {
    if (!item) return false;
    var id = String(item.id || "").toLowerCase();
    if (id.indexOf("archive-") === 0 || id.indexOf("local-arc-") === 0) return true;
    var imgs = (String(item.poster_url || "") + " " + String(item.backdrop_url || "") + " " + String(item.poster_large_url || "")).toLowerCase();
    if (imgs.indexOf("archive.org") !== -1) return true;
    var cats = item.categories || [];
    for (var i = 0; i < cats.length; i++) {
      if (cats[i] === "kozvetlen-lejatszas") return true;
    }
    var gns = item.genres || [];
    for (var g = 0; g < gns.length; g++) {
      if (String(gns[g] || "").toLowerCase().indexOf("internet archive") !== -1) return true;
    }
    if (String(item.director || "").toLowerCase().indexOf("internet archive") !== -1) return true;
    return false;
  }

  function cloneShallow(obj) {
    var out = {};
    for (var k in obj) {
      if (Object.prototype.hasOwnProperty.call(obj, k)) out[k] = obj[k];
    }
    return out;
  }

  function unsealPayload(relPath, data) {
    if (!data || !global.CsoroflixCrypto) return data;
    var crypto = global.CsoroflixCrypto;
    if (relPath.indexOf("movies/") === 0) {
      return crypto.unsealMovieDetail(cloneShallow(data));
    }
    if (Array.isArray(data.items)) {
      var out = cloneShallow(data);
      out.items = data.items.map(function (item) {
        return crypto.unsealMovieCard(cloneShallow(item));
      });
      return out;
    }
    if (relPath === "live_tv.json" && Array.isArray(data.channels)) {
      var liveOut = cloneShallow(data);
      liveOut.channels = data.channels.map(function (ch) {
        var chCopy = cloneShallow(ch);
        if (Array.isArray(ch.programs)) {
          chCopy.programs = ch.programs.map(function (p) {
            return crypto.unsealMovieCard(cloneShallow(p));
          });
        }
        return chCopy;
      });
      return liveOut;
    }
    return data;
  }

  function sanitizeForPlatform(relPath, data) {
    if (!data) return data;
    var copy = unsealPayload(relPath, data);
    if (!isAndroidApp()) return copy;
    copy = cloneShallow(copy);

    // Movie detail JSON
    if (relPath.indexOf("movies/") === 0 && copy.sources) {
      var cleanSrcs = [];
      for (var s = 0; s < copy.sources.length; s++) {
        if (!isArchiveSource(copy.sources[s])) cleanSrcs.push(copy.sources[s]);
      }
      copy.sources = cleanSrcs;
      if (copy.similar_movies && Array.isArray(copy.similar_movies)) {
        copy.similar_movies = copy.similar_movies.filter(function (m) { return !isArchiveMovie(m); });
      }
      return copy;
    }

    // Categories / Genres list JSON
    if (relPath === "genres.json" && Array.isArray(copy.categories)) {
      copy.categories = copy.categories.filter(function (c) {
        return c && c.slug !== "kozvetlen-lejatszas";
      });
      return copy;
    }

    // Standard paginated list or search chunk items
    if (Array.isArray(copy.items)) {
      copy.items = copy.items.filter(function (item) {
        if (isArchiveMovie(item)) return false;
        if (relPath.indexOf("search/") === 0 && Array.isArray(item.c) && item.c.indexOf("kozvetlen-lejatszas") !== -1) {
          return false;
        }
        return true;
      });
    }
    return copy;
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
    isAndroidApp: isAndroidApp,
    isArchiveMovie: isArchiveMovie,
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
