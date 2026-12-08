/* CSOROFLIX - Local Storage, Multi-Profile, PIN Lock, History & Offline Cache (ES5 compatible) */
(function (global) {
  "use strict";

  var STORE_KEY = "csoroflix_store_v1";
  var CACHE_PREFIX = "csoroflix_cache_";
  var memoryFallback = {};

  function safeGetRaw(key) {
    try {
      return global.localStorage.getItem(key);
    } catch (e) {
      return memoryFallback[key] || null;
    }
  }

  function safeSetRaw(key, val) {
    try {
      global.localStorage.setItem(key, val);
    } catch (e) {
      memoryFallback[key] = val;
    }
  }

  function defaultProfile(id, name, isChild) {
    return {
      id: id,
      name: name,
      isChild: !!isChild,
      maxAgeRating: isChild ? 12 : 18,
      favorites: [],
      watchLater: [],
      watched: [],
      history: [],
      positions: {},
      favoriteGenres: [],
      categoryOrder: [],
      hiddenCategories: [],
      lockedCategories: {},
      customMovies: [],
      reportedErrors: [],
      stats: {
        totalMinutes: 0,
        startedCount: 0,
        completedCount: 0
      }
    };
  }

  function getDefaultCatalogUrl() {
    var sealed = "CSRX1:+zmD8Eu5MoREPRHFkwl0eg==:VcN1RMjMwF6nhLlIVDRbQ4K3Ltli9l/2LxWgitztEfo=:XyIYHydtzE33crNMr5io01Q5py48fLZVxojfORlR2oYKTZE8Fs/cP5UbuddxhdU=";
    if (global.CsoroflixCrypto) {
      try { return global.CsoroflixCrypto.decryptText(sealed); } catch (e) {}
    }
    return "";
  }

  function defaultState() {
    var hostUrl = getDefaultCatalogUrl();
    try {
      if (global.location && (global.location.protocol === "http:" || global.location.protocol === "https:") &&
          global.location.hostname !== "appassets.androidplatform.net") {
        var p = global.location.pathname || "/";
        if (p.indexOf("/webos-app/") !== -1) {
          hostUrl = global.location.origin + p.split("/webos-app/")[0] + "/database/";
        } else {
          var dir = p.replace(/[^/]*$/, "");
          hostUrl = global.location.origin + dir + "database/";
        }
      }
    } catch (e) {}

    return {
      activeProfileId: "main",
      pinCode: "0000",
      lastHeroId: "",
      profiles: {
        main: defaultProfile("main", "Fő profil", false),
        kids: defaultProfile("kids", "Gyerek profil", true)
      },
      settings: {
        catalogBaseUrl: hostUrl,
        remoteRelayUrl: "./api/remote-relay.php",
        playerApiKey: "",
        uiSize: "large",
        preferredLanguage: "magyar",
        preferHungarianMovies: true,
        hideWatched: false,
        oledSave: false,
        highContrast: false,
        energySave: false,
        disableAnimations: false,
        autoDimMinutes: 10,
        sleepTimerMinutes: 0,
        autoOfferNextSource: true,
        adBlockEnabled: true
      }
    };
  }

  function loadState() {
    var raw = safeGetRaw(STORE_KEY);
    if (!raw) {
      var fresh = defaultState();
      saveState(fresh);
      return fresh;
    }
    try {
      var decoded = raw;
      var wasPlain = true;
      if (global.CsoroflixCrypto && global.CsoroflixCrypto.isToken(raw)) {
        decoded = global.CsoroflixCrypto.decryptText(raw);
        wasPlain = false;
      }
      var parsed = JSON.parse(decoded);
      var def = defaultState();
      if (!parsed.profiles || !parsed.profiles.main) {
        parsed.profiles = def.profiles;
      }
      if (!parsed.activeProfileId || !parsed.profiles[parsed.activeProfileId]) {
        parsed.activeProfileId = "main";
      }
      if (!parsed.settings) {
        parsed.settings = def.settings;
      } else {
        for (var k in def.settings) {
          if (Object.prototype.hasOwnProperty.call(def.settings, k) && parsed.settings[k] === undefined) {
            parsed.settings[k] = def.settings[k];
          }
        }
      }
      if (!parsed.pinCode) parsed.pinCode = "0000";
      if (wasPlain) saveState(parsed);
      return parsed;
    } catch (e) {
      return defaultState();
    }
  }

  function saveState(st) {
    if (global.CsoroflixCrypto) {
      try {
        safeSetRaw(STORE_KEY, global.CsoroflixCrypto.encryptJson(st));
        return;
      } catch (e) {}
    }
    safeSetRaw(STORE_KEY, JSON.stringify(st));
  }

  var state = loadState();

  function getActiveProfile() {
    return state.profiles[state.activeProfileId] || state.profiles.main;
  }

  function getSettings() {
    return state.settings;
  }

  function updateSettings(patch) {
    for (var k in patch) {
      if (Object.prototype.hasOwnProperty.call(patch, k)) {
        state.settings[k] = patch[k];
      }
    }
    saveState(state);
  }

  function listProfiles() {
    var list = [];
    for (var id in state.profiles) {
      if (Object.prototype.hasOwnProperty.call(state.profiles, id)) {
        list.push(state.profiles[id]);
      }
    }
    return list;
  }

  function switchProfile(id) {
    if (state.profiles[id]) {
      state.activeProfileId = id;
      saveState(state);
      return true;
    }
    return false;
  }

  function createProfile(name, isChild) {
    var clean = String(name || "").replace(/^\s+|\s+$/g, "");
    if (!clean) return null;
    var id = "prof_" + new Date().getTime();
    state.profiles[id] = defaultProfile(id, clean, !!isChild);
    state.activeProfileId = id;
    saveState(state);
    return state.profiles[id];
  }

  function toggleIdInList(list, id) {
    var idx = list.indexOf(id);
    if (idx === -1) {
      list.unshift(id);
      return true;
    }
    list.splice(idx, 1);
    return false;
  }

  function toggleFavorite(movieId) {
    var prof = getActiveProfile();
    var added = toggleIdInList(prof.favorites, movieId);
    saveState(state);
    return added;
  }

  function isFavorite(movieId) {
    return getActiveProfile().favorites.indexOf(movieId) !== -1;
  }

  function toggleWatchLater(movieId) {
    var prof = getActiveProfile();
    var added = toggleIdInList(prof.watchLater, movieId);
    saveState(state);
    return added;
  }

  function isWatchLater(movieId) {
    return getActiveProfile().watchLater.indexOf(movieId) !== -1;
  }

  function markWatched(movieId, runtimeMinutes) {
    var prof = getActiveProfile();
    if (prof.watched.indexOf(movieId) === -1) {
      prof.watched.push(movieId);
      prof.stats.completedCount = (prof.stats.completedCount || 0) + 1;
      if (runtimeMinutes > 0) {
        prof.stats.totalMinutes = (prof.stats.totalMinutes || 0) + Math.round(runtimeMinutes);
      }
      saveState(state);
    }
  }

  function isWatched(movieId) {
    return getActiveProfile().watched.indexOf(movieId) !== -1;
  }

  function savePlaybackPosition(movieMeta, seconds, duration) {
    if (!movieMeta || !movieMeta.id) return;
    var prof = getActiveProfile();
    var pos = Math.max(0, Math.floor(seconds || 0));
    var dur = Math.max(0, Math.floor(duration || (movieMeta.runtime || 0) * 60));

    prof.positions[movieMeta.id] = {
      position: pos,
      duration: dur,
      updatedAt: new Date().toISOString()
    };

    var existingIdx = -1;
    for (var i = 0; i < prof.history.length; i++) {
      if (prof.history[i].id === movieMeta.id) {
        existingIdx = i;
        break;
      }
    }
    var entry = {
      id: movieMeta.id,
      title: movieMeta.hungarian_title || movieMeta.title || "",
      poster_url: movieMeta.poster_url || "",
      year: movieMeta.year || "",
      runtime: movieMeta.runtime || 0,
      genres: movieMeta.genres || [],
      categories: movieMeta.categories || [],
      certification: movieMeta.certification || "KN",
      position: pos,
      duration: dur,
      updatedAt: new Date().toISOString()
    };
    if (existingIdx !== -1) {
      prof.history.splice(existingIdx, 1);
    } else {
      prof.stats.startedCount = (prof.stats.startedCount || 0) + 1;
    }
    prof.history.unshift(entry);
    if (prof.history.length > 50) {
      prof.history.length = 50;
    }
    if (dur > 0 && pos / dur >= 0.9) {
      markWatched(movieMeta.id, movieMeta.runtime || Math.round(dur / 60));
    }
    saveState(state);
  }

  function getPlaybackPosition(movieId) {
    var prof = getActiveProfile();
    return prof.positions[movieId] ? prof.positions[movieId].position : 0;
  }

  function addCustomMovie(movieObj) {
    var prof = getActiveProfile();
    for (var i = 0; i < prof.customMovies.length; i++) {
      if (prof.customMovies[i].id === movieObj.id) {
        prof.customMovies[i] = movieObj;
        saveState(state);
        return movieObj;
      }
    }
    prof.customMovies.unshift(movieObj);
    saveState(state);
    return movieObj;
  }

  function getCustomMovies() {
    return getActiveProfile().customMovies || [];
  }

  function reportBrokenSource(movieId, vcode, reason) {
    var prof = getActiveProfile();
    prof.reportedErrors.unshift({
      movieId: movieId,
      vcode: vcode || "",
      reason: reason || "Lejátszási hiba",
      at: new Date().toISOString()
    });
    if (prof.reportedErrors.length > 40) prof.reportedErrors.length = 40;
    saveState(state);
  }

  function setPinCode(newPin) {
    if (/^\d{4}$/.test(String(newPin || ""))) {
      state.pinCode = String(newPin);
      saveState(state);
      return true;
    }
    return false;
  }

  function verifyPin(pin) {
    return String(pin || "") === String(state.pinCode || "0000");
  }

  function toggleCategoryHidden(slug) {
    var prof = getActiveProfile();
    var hidden = toggleIdInList(prof.hiddenCategories, slug);
    saveState(state);
    return hidden;
  }

  function moveCategoryOrder(slug, delta, allSlugs) {
    var prof = getActiveProfile();
    if (!prof.categoryOrder || !prof.categoryOrder.length) {
      prof.categoryOrder = allSlugs.slice();
    }
    for (var i = 0; i < allSlugs.length; i++) {
      if (prof.categoryOrder.indexOf(allSlugs[i]) === -1) {
        prof.categoryOrder.push(allSlugs[i]);
      }
    }
    var idx = prof.categoryOrder.indexOf(slug);
    if (idx === -1) return;
    var next = idx + delta;
    if (next < 0 || next >= prof.categoryOrder.length) return;
    var tmp = prof.categoryOrder[idx];
    prof.categoryOrder[idx] = prof.categoryOrder[next];
    prof.categoryOrder[next] = tmp;
    saveState(state);
  }

  function toggleCategoryLock(slug) {
    var prof = getActiveProfile();
    if (prof.lockedCategories[slug]) {
      delete prof.lockedCategories[slug];
    } else {
      prof.lockedCategories[slug] = true;
    }
    saveState(state);
    return !!prof.lockedCategories[slug];
  }

  function toggleFavoriteGenre(slug) {
    var prof = getActiveProfile();
    var added = toggleIdInList(prof.favoriteGenres, slug);
    saveState(state);
    return added;
  }

  function cacheSet(key, data) {
    try {
      var envelope = { ts: Date.now(), data: data };
      var raw = (global.CsoroflixCrypto)
        ? global.CsoroflixCrypto.encryptJson(envelope)
        : JSON.stringify(envelope);
      safeSetRaw(CACHE_PREFIX + key, raw);
    } catch (e) {}
  }

  function cacheGet(key) {
    var raw = safeGetRaw(CACHE_PREFIX + key);
    if (!raw) return null;
    try {
      var parsed = (global.CsoroflixCrypto && global.CsoroflixCrypto.isToken(raw))
        ? global.CsoroflixCrypto.decryptJson(raw)
        : JSON.parse(raw);
      return parsed.data;
    } catch (e) {
      return null;
    }
  }

  function parseCertAge(cert) {
    var s = String(cert || "").toUpperCase();
    if (s === "KN" || s === "G" || s === "U" || s === "0") return 0;
    if (s === "PG" || s === "6") return 6;
    if (s === "12" || s === "PG-13" || s === "12A") return 12;
    if (s === "16" || s === "15") return 16;
    if (s === "18" || s === "R" || s === "NC-17") return 18;
    var n = parseInt(s, 10);
    return isNaN(n) ? 12 : n;
  }

  function passesProfileFilter(movie) {
    if (!movie) return false;
    var prof = getActiveProfile();
    if (state.settings.hideWatched && isWatched(movie.id)) {
      return false;
    }
    var maxAge = prof.isChild ? Math.min(12, prof.maxAgeRating || 12) : (prof.maxAgeRating || 18);
    if (parseCertAge(movie.certification) > maxAge) {
      return false;
    }
    if (prof.isChild) {
      var cats = movie.categories || movie.g || [];
      var hasKidFriendly = false;
      var hasAdultGenre = false;
      var adultSlugs = ["horror", "thriller", "bunugyi", "haborus", "zombifilmek", "posztapokaliptikus"];
      for (var i = 0; i < cats.length; i++) {
        var slug = String(cats[i] || "").toLowerCase();
        if (slug === "animacio" || slug === "csaladi") hasKidFriendly = true;
        if (adultSlugs.indexOf(slug) !== -1) hasAdultGenre = true;
      }
      if (hasAdultGenre && !hasKidFriendly) return false;
    }
    return true;
  }

  function exportSyncCode() {
    var payload = {
      v: 1,
      activeProfileId: state.activeProfileId,
      pinCode: state.pinCode,
      profiles: state.profiles
    };
    if (global.CsoroflixCrypto && global.CsoroflixCrypto.encryptJson) {
      return global.CsoroflixCrypto.encryptJson(payload);
    }
    return JSON.stringify(payload);
  }

  function importSyncCode(rawToken) {
    try {
      var trimmed = String(rawToken || "").replace(/^\s+|\s+$/g, "");
      if (!trimmed) return false;
      var parsed = null;
      if (global.CsoroflixCrypto && global.CsoroflixCrypto.isToken(trimmed)) {
        parsed = global.CsoroflixCrypto.decryptJson(trimmed);
      } else {
        parsed = JSON.parse(trimmed);
      }
      if (!parsed || !parsed.profiles || !parsed.profiles.main) return false;
      state.profiles = parsed.profiles;
      if (parsed.activeProfileId && state.profiles[parsed.activeProfileId]) {
        state.activeProfileId = parsed.activeProfileId;
      }
      if (/^\d{4}$/.test(String(parsed.pinCode || ""))) {
        state.pinCode = String(parsed.pinCode);
      }
      saveState(state);
      return true;
    } catch (e) {
      return false;
    }
  }

  global.CsoroflixStorage = {
    getState: function () { return state; },
    save: function () { saveState(state); },
    getActiveProfile: getActiveProfile,
    getSettings: getSettings,
    updateSettings: updateSettings,
    listProfiles: listProfiles,
    switchProfile: switchProfile,
    createProfile: createProfile,
    toggleFavorite: toggleFavorite,
    isFavorite: isFavorite,
    toggleWatchLater: toggleWatchLater,
    isWatchLater: isWatchLater,
    markWatched: markWatched,
    isWatched: isWatched,
    savePlaybackPosition: savePlaybackPosition,
    getPlaybackPosition: getPlaybackPosition,
    addCustomMovie: addCustomMovie,
    getCustomMovies: getCustomMovies,
    reportBrokenSource: reportBrokenSource,
    setPinCode: setPinCode,
    verifyPin: verifyPin,
    isDefaultPin: function () { return String(state.pinCode || "0000") === "0000"; },
    toggleCategoryHidden: toggleCategoryHidden,
    moveCategoryOrder: moveCategoryOrder,
    toggleCategoryLock: toggleCategoryLock,
    toggleFavoriteGenre: toggleFavoriteGenre,
    cacheSet: cacheSet,
    cacheGet: cacheGet,
    parseCertAge: parseCertAge,
    passesProfileFilter: passesProfileFilter,
    exportSyncCode: exportSyncCode,
    importSyncCode: importSyncCode,
    getLastHeroId: function () { return String(state.lastHeroId || ""); },
    setLastHeroId: function (id) { state.lastHeroId = String(id || ""); saveState(state); }
  };
})(window);
