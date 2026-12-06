"use strict";

(function (global) {
  const DEFAULT_PIN = "0000";
  const DEFAULT_STATE = {
    activeProfile: "main",
    pinCode: DEFAULT_PIN,
    adBlockEnabled: true,
    sleepTimerUntil: 0,
    pairedTv: null,
    customMovies: [],
    reportedSources: {},
    profiles: {
      main: { favorites: [], watchLater: [], history: [] },
      kids: { favorites: [], watchLater: [], history: [] }
    }
  };

  async function loadState() {
    const raw = await chrome.storage.local.get(DEFAULT_STATE);
    const profiles = raw.profiles || {};
    return {
      activeProfile: raw.activeProfile === "kids" ? "kids" : "main",
      pinCode: /^\d{4}$/.test(String(raw.pinCode || "")) ? String(raw.pinCode) : DEFAULT_PIN,
      adBlockEnabled: raw.adBlockEnabled !== false,
      sleepTimerUntil: Number(raw.sleepTimerUntil || 0),
      pairedTv: raw.pairedTv || null,
      customMovies: Array.isArray(raw.customMovies) ? raw.customMovies : [],
      reportedSources: raw.reportedSources && typeof raw.reportedSources === "object" ? raw.reportedSources : {},
      profiles: {
        main: {
          favorites: Array.isArray(profiles.main?.favorites) ? profiles.main.favorites : [],
          watchLater: Array.isArray(profiles.main?.watchLater) ? profiles.main.watchLater : [],
          history: Array.isArray(profiles.main?.history) ? profiles.main.history : []
        },
        kids: {
          favorites: Array.isArray(profiles.kids?.favorites) ? profiles.kids.favorites : [],
          watchLater: Array.isArray(profiles.kids?.watchLater) ? profiles.kids.watchLater : [],
          history: Array.isArray(profiles.kids?.history) ? profiles.kids.history : []
        }
      }
    };
  }

  async function updateState(mutator) {
    const st = await loadState();
    const next = (await mutator(st)) || st;
    await chrome.storage.local.set(next);
    return next;
  }

  async function toggleFavorite(movieId) {
    return updateState((st) => {
      const p = st.profiles[st.activeProfile];
      const idx = p.favorites.indexOf(movieId);
      if (idx === -1) p.favorites.unshift(movieId);
      else p.favorites.splice(idx, 1);
      return st;
    });
  }

  async function toggleWatchLater(movieId) {
    return updateState((st) => {
      const p = st.profiles[st.activeProfile];
      const idx = p.watchLater.indexOf(movieId);
      if (idx === -1) p.watchLater.unshift(movieId);
      else p.watchLater.splice(idx, 1);
      return st;
    });
  }

  async function addHistoryEntry(entry) {
    return updateState((st) => {
      const p = st.profiles[st.activeProfile];
      p.history = p.history.filter((x) => x.id !== entry.id);
      p.history.unshift({
        id: entry.id,
        title: entry.title,
        year: entry.year || "",
        poster_url: entry.poster_url || "",
        watchedAt: new Date().toISOString()
      });
      p.history = p.history.slice(0, 60);
      return st;
    });
  }

  async function addCustomMovie(movie) {
    return updateState((st) => {
      st.customMovies = [movie].concat(st.customMovies.filter((m) => m.id !== movie.id));
      return st;
    });
  }

  async function markSourceReported(sourceKey, reason) {
    return updateState((st) => {
      st.reportedSources[sourceKey] = {
        status: "uncertain",
        reason: reason || "user_reported",
        reportedAt: new Date().toISOString()
      };
      return st;
    });
  }

  async function setPairedTv(tvObj) {
    return updateState((st) => {
      st.pairedTv = tvObj || null;
      return st;
    });
  }

  async function setPinAndProfile(pin, profileId) {
    return updateState((st) => {
      if (pin && /^\d{4}$/.test(pin)) st.pinCode = pin;
      if (profileId === "kids" || profileId === "main") st.activeProfile = profileId;
      return st;
    });
  }

  async function clearAllUserData() {
    await chrome.storage.local.clear();
    return loadState();
  }

  global.CsoroflixExtStorage = {
    DEFAULT_PIN,
    loadState,
    updateState,
    toggleFavorite,
    toggleWatchLater,
    addHistoryEntry,
    addCustomMovie,
    markSourceReported,
    setPairedTv,
    setPinAndProfile,
    clearAllUserData
  };
})(window);
