"use strict";

var DB_BASE = "https://zsirafmix.github.io/csoroflix/database/";
var WEBAPP_URL = "https://zsirafmix.github.io/csoroflix/webos-app/index.html";

var featuredMovies = [];
var searchPool = null;
var searchLoading = false;

var searchInput = document.getElementById("searchInput");
var btnSearchClear = document.getElementById("btnSearchClear");
var statusLabel = document.getElementById("statusLabel");
var resultsList = document.getElementById("resultsList");
var detectedCard = document.getElementById("detectedCard");
var detectedUrlEl = document.getElementById("detectedUrl");
var btnOpenDetected = document.getElementById("btnOpenDetected");
var chkAdBlock = document.getElementById("chkAdBlock");

function foldAccents(s) {
  return String(s || "")
    .toLowerCase()
    .replace(/[áàâä]/g, "a")
    .replace(/[éèêë]/g, "e")
    .replace(/[íìîï]/g, "i")
    .replace(/[óòôöő]/g, "o")
    .replace(/[úùûüű]/g, "u");
}

function unsealMovie(item) {
  if (!item || !item.enc_links || !window.CsoroflixCrypto) return item;
  try {
    var sec = window.CsoroflixCrypto.decryptJson(item.enc_links);
    if (sec && sec.poster_url) item.poster_url = sec.poster_url;
  } catch (e) {}
  return item;
}

function escapeHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function openCsoroflixTab(queryString) {
  chrome.tabs.create({ url: WEBAPP_URL + (queryString || "") });
}

function renderMovies(items, headingNote) {
  if (headingNote) statusLabel.textContent = headingNote;
  if (!items || !items.length) {
    resultsList.innerHTML = '<div class="empty-state">Nincs találat a keresésre.</div>';
    return;
  }

  var html = "";
  var limit = Math.min(items.length, 30);
  for (var i = 0; i < limit; i++) {
    var m = items[i];
    var title = m.title || m.t || m.hungarian_title || "Ismeretlen film";
    var year = m.year || m.y || "-";
    var rating = m.rating || m.r || 0;
    var poster = m.poster_url || m.p || "";
    var genres = (m.genres || m.gn || []).slice(0, 3).join(", ");
    html +=
      '<div class="movie-row" data-movie-id="' + escapeHtml(m.id) + '">' +
        '<img class="movie-poster" src="' + (poster ? escapeHtml(poster) : "icons/icon48.png") + '" alt="">' +
        '<div class="movie-info">' +
          '<div class="movie-title">' + escapeHtml(title) + '</div>' +
          '<div class="movie-meta">' + escapeHtml(year) + (rating ? (' • ★ ' + Number(rating).toFixed(1)) : '') + '</div>' +
          (genres ? '<div class="movie-genres">' + escapeHtml(genres) + '</div>' : '') +
        '</div>' +
      '</div>';
  }
  resultsList.innerHTML = html;

  var rows = resultsList.querySelectorAll(".movie-row");
  for (var j = 0; j < rows.length; j++) {
    rows[j].onclick = (function (mid) {
      return function () {
        openCsoroflixTab("?movie=" + encodeURIComponent(mid));
      };
    })(rows[j].getAttribute("data-movie-id"));
  }
}

function loadFeatured() {
  statusLabel.textContent = "Ajánló betöltése...";
  fetch(DB_BASE + "featured.json")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      var list = (data && data.items) ? data.items : [];
      for (var i = 0; i < list.length; i++) unsealMovie(list[i]);
      // Shuffle top entries so Edge popup feels fresh each open
      featuredMovies = list.slice(0, 30);
      for (var j = featuredMovies.length - 1; j > 0; j--) {
        var k = Math.floor(Math.random() * (j + 1));
        var t = featuredMovies[j];
        featuredMovies[j] = featuredMovies[k];
        featuredMovies[k] = t;
      }
      renderMovies(featuredMovies.slice(0, 12), "Kiemelt filmek (" + list.length + ")");
    })
    .catch(function () {
      statusLabel.textContent = "Offline / hálózati hiba";
      resultsList.innerHTML = '<div class="empty-state">Nem sikerült elérni a CSOROFLIX katalógust.</div>';
    });
}

function loadSearchIndexAndFilter(query) {
  var qFold = foldAccents(query.trim());
  if (!qFold) {
    renderMovies(featuredMovies.slice(0, 12), "Kiemelt filmek (" + featuredMovies.length + ")");
    return;
  }

  function applyFilter(pool) {
    var tokens = qFold.split(/\s+/);
    var out = [];
    for (var i = 0; i < pool.length; i++) {
      var item = pool[i];
      var hay = item.sb || foldAccents((item.t || "") + " " + (item.ot || "") + " " + (item.y || ""));
      var ok = true;
      for (var t = 0; t < tokens.length; t++) {
        if (tokens[t] && hay.indexOf(tokens[t]) === -1) {
          ok = false;
          break;
        }
      }
      if (ok) out.push(item);
      if (out.length >= 30) break;
    }
    renderMovies(out, "Találatok: " + out.length + (out.length === 30 ? "+" : ""));
  }

  if (searchPool) {
    applyFilter(searchPool);
    return;
  }
  if (searchLoading) return;
  searchLoading = true;
  statusLabel.textContent = "Teljes keresőindex betöltése...";

  fetch(DB_BASE + "search/index.json")
    .then(function (r) { return r.json(); })
    .then(function (idx) {
      var chunks = (idx && idx.chunks) ? idx.chunks : [];
      return Promise.all(chunks.map(function (c) {
        return fetch(DB_BASE + c.path).then(function (r) { return r.json(); }).catch(function () { return { items: [] }; });
      }));
    })
    .then(function (loaded) {
      var merged = [];
      for (var i = 0; i < loaded.length; i++) {
        if (loaded[i] && loaded[i].items) {
          for (var j = 0; j < loaded[i].items.length; j++) merged.push(loaded[i].items[j]);
        }
      }
      searchPool = merged;
      searchLoading = false;
      applyFilter(searchPool);
    })
    .catch(function () {
      searchLoading = false;
      applyFilter(featuredMovies);
    });
}

function isSupportedVideoTabUrl(url) {
  var u = String(url || "").toLowerCase();
  if (!u || u.indexOf("http") !== 0) return false;
  return (
    u.indexOf("youtube.com/watch") !== -1 ||
    u.indexOf("youtu.be/") !== -1 ||
    u.indexOf("videa.hu/videok") !== -1 ||
    u.indexOf("videa.hu/player") !== -1 ||
    u.indexOf("videakid.hu/videok") !== -1 ||
    u.indexOf("videakid.hu/player") !== -1 ||
    u.indexOf("indavideo.hu/video") !== -1 ||
    u.indexOf(".mp4") !== -1 ||
    u.indexOf(".m3u8") !== -1
  );
}

function inspectActiveTab() {
  if (!chrome.tabs || !chrome.tabs.query) return;
  chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
    var tab = tabs && tabs[0];
    if (!tab || !isSupportedVideoTabUrl(tab.url)) return;
    detectedUrlEl.textContent = tab.title || tab.url;
    detectedCard.classList.remove("hidden");
    btnOpenDetected.onclick = function () {
      var cleanTitle = String(tab.title || "")
        .replace(/\s*[-|]\s*(YouTube|VideaKid|Videa|Indavideo).*$/i, "")
        .trim();
      openCsoroflixTab(
        "?addurl=" + encodeURIComponent(tab.url) +
        (cleanTitle ? ("&title=" + encodeURIComponent(cleanTitle)) : "")
      );
    };
  });
}

// Event bindings
document.getElementById("btnOpenWebApp").onclick = function () {
  openCsoroflixTab("");
};

document.getElementById("btnRandomMovie").onclick = function () {
  var pool = (searchPool && searchPool.length) ? searchPool : featuredMovies;
  if (!pool.length) {
    openCsoroflixTab("");
    return;
  }
  var pick = pool[Math.floor(Math.random() * pool.length)];
  openCsoroflixTab("?movie=" + encodeURIComponent(pick.id));
};

document.getElementById("btnOpenSidePanel").onclick = function () {
  if (!chrome.sidePanel || !chrome.windows) return;
  chrome.windows.getCurrent(function (win) {
    if (win && win.id) {
      chrome.sidePanel.open({ windowId: win.id }).catch(function () {});
    }
  });
};

var btnDonateToggle = document.getElementById("btnDonateToggle");
var donateBox = document.getElementById("donateBox");
if (btnDonateToggle && donateBox) {
  btnDonateToggle.onclick = function () {
    donateBox.classList.toggle("hidden");
  };
}

var searchDebounce = null;
searchInput.addEventListener("input", function () {
  var val = searchInput.value;
  if (val.trim()) btnSearchClear.classList.remove("hidden");
  else btnSearchClear.classList.add("hidden");
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(function () {
    loadSearchIndexAndFilter(val);
  }, 180);
});

btnSearchClear.onclick = function () {
  searchInput.value = "";
  btnSearchClear.classList.add("hidden");
  loadSearchIndexAndFilter("");
};

chrome.storage.local.get({ adBlockEnabled: true }, function (items) {
  chkAdBlock.checked = items.adBlockEnabled !== false;
});

chkAdBlock.addEventListener("change", function () {
  var enabled = !!chkAdBlock.checked;
  chrome.storage.local.set({ adBlockEnabled: enabled });
  if (chrome.declarativeNetRequest) {
    chrome.declarativeNetRequest.updateEnabledRulesets({
      enableRulesetIds: enabled ? ["csoroflix_adblock"] : [],
      disableRulesetIds: enabled ? [] : ["csoroflix_adblock"]
    }).catch(function () {});
  }
});

inspectActiveTab();
loadFeatured();
