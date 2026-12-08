"use strict";

const DB_BASE = "https://zsirafmix.github.io/csoroflix/database/";
const WEBAPP_URL = "https://zsirafmix.github.io/csoroflix/webos-app/index.html";
const DONATE_URL = "https://www.paypal.com/donate/?hosted_button_id=KB5DA4H36GB9W";
const DONATE_TEXT = "🍺 Ha tetszik, amit látsz, hívj meg egy sörre!\n\nA CSOROFLIX egy lelkesedésből, szabadidőben fejlesztett projekt, amely mögött rengeteg munka, tesztelés és káromkodás áll. 😄\n\nAz alkalmazás ingyenes, nincs előfizetés és nincs kötelező havidíj. Ha azonban tetszik a projekt, hasznosnak találod az alkalmazást, és szeretnéd támogatni a további fejlesztését, meghívhatsz egy virtuális sörre! 🍻\n\nMinden támogatás hozzájárul a projekt fejlődéséhez, az új funkciók elkészítéséhez és persze a fejlesztő motivációjának fenntartásához.\n\n💛 A támogatás teljesen önkéntes, és bármilyen összegnek örülök!\n\nKattints a söröskorsóra a PayPal támogatási oldal megnyitásához, vagy olvasd be telefonoddal a QR-kódot.\n\nKöszönöm, hogy támogatod a CSOROFLIX fejlődését!";
const FB_GROUP_URL = "https://www.facebook.com/groups/1837812180817321";
const BEER_SVG = `<svg viewBox="0 0 64 64" width="24" height="24" style="vertical-align:middle;margin-right:6px;" aria-hidden="true"><path d="M18 18h24a4 4 0 0 1 4 4v26a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V22a4 4 0 0 1 2-4z" fill="#FFB800" stroke="#0B111C" stroke-width="2.5"/><path d="M46 24h5a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4h-5" fill="none" stroke="#0B111C" stroke-width="3" stroke-linecap="round"/><path d="M16 19c-2-5 2-9 7-8 2-4 9-5 13-1 4-2 10 0 10 5 3 1 3 5 0 6H16z" fill="#FFFFFF"/></svg>`;
const KIDS_BLOCKED_SLUGS = new Set(["horror", "thriller", "bunugyi", "akcio", "zombifilmek", "posztapokaliptikus", "misztikus", "háborús", "haborus"]);

const appState = {
  activeTab: "catalog",
  catalogMode: "featured",
  activeGenreSlug: "all",
  cache: {},
  genresList: [],
  featured: [],
  searchPool: null,
  liveChannels: [],
  liveTickerId: null,
  extState: null
};

const els = {
  kidsBadge: document.getElementById("kidsBadge"),
  btnOpenSidePanel: document.getElementById("btnOpenSidePanel"),
  btnOpenFullTab: document.getElementById("btnOpenFullTab"),
  btnOpenWebApp: document.getElementById("btnOpenWebApp"),
  mainTabs: document.getElementById("mainTabs"),
  detectedCard: document.getElementById("detectedCard"),
  detectedUrl: document.getElementById("detectedUrl"),
  btnOpenDetected: document.getElementById("btnOpenDetected"),
  viewCatalog: document.getElementById("viewCatalog"),
  viewLive: document.getElementById("viewLive"),
  viewRemote: document.getElementById("viewRemote"),
  viewDoctor: document.getElementById("viewDoctor"),
  searchInput: document.getElementById("searchInput"),
  btnSearchClear: document.getElementById("btnSearchClear"),
  btnAddCustom: document.getElementById("btnAddCustom"),
  catalogSubNav: document.getElementById("catalogSubNav"),
  genreSelectorBar: document.getElementById("genreSelectorBar"),
  statusLabel: document.getElementById("statusLabel"),
  btnRandomMovie: document.getElementById("btnRandomMovie"),
  resultsList: document.getElementById("resultsList"),
  liveStatusLabel: document.getElementById("liveStatusLabel"),
  btnRefreshLive: document.getElementById("btnRefreshLive"),
  liveList: document.getElementById("liveList"),
  remoteContainer: document.getElementById("remoteContainer"),
  doctorContainer: document.getElementById("doctorContainer"),
  detailOverlay: document.getElementById("detailOverlay"),
  extModal: document.getElementById("extModal"),
  modalTitle: document.getElementById("modalTitle"),
  modalBody: document.getElementById("modalBody"),
  modalActions: document.getElementById("modalActions"),
  chkAdBlock: document.getElementById("chkAdBlock"),
  btnFooterKids: document.getElementById("btnFooterKids"),
  footerVer: document.getElementById("footerVer")
};

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function foldAccents(s) {
  return String(s || "")
    .toLowerCase()
    .replace(/[áàâä]/g, "a")
    .replace(/[éèêë]/g, "e")
    .replace(/[íìîï]/g, "i")
    .replace(/[óòôöő]/g, "o")
    .replace(/[úùûüű]/g, "u");
}

function formatDoctorBadge(st) {
  if (st === "tv_compatible") return "🔵 TV-kompatibilis";
  if (st === "verified") return "🟢 Ellenőrzött";
  if (st === "uncertain") return "🟡 Bizonytalan";
  if (st === "unavailable") return "🔴 Nem elérhető";
  return "⚪ Ellenőrzés alatt";
}

function unsealMovie(item) {
  if (!item || !window.CsoroflixCrypto) return item;
  if (item.enc_links) {
    try {
      const sec = window.CsoroflixCrypto.decryptJson(item.enc_links);
      if (sec?.poster_url) item.poster_url = sec.poster_url;
      if (sec?.backdrop_url) item.backdrop_url = sec.backdrop_url;
    } catch (_e) {}
  }
  if (item.enc_payload) {
    try {
      const payload = window.CsoroflixCrypto.decryptJson(item.enc_payload);
      if (payload) {
        if (payload.poster_url) item.poster_url = payload.poster_url;
        if (payload.poster_large_url) item.poster_large_url = payload.poster_large_url;
        if (payload.backdrop_url) item.backdrop_url = payload.backdrop_url;
        if (Array.isArray(payload.sources)) item.sources = payload.sources;
      }
    } catch (_e) {}
  }
  return item;
}

async function fetchCatalogJson(path, force = false) {
  if (!force && appState.cache[path]) return appState.cache[path];
  const sep = path.includes("?") ? "&" : "?";
  const url = `${DB_BASE}${path}${force ? `${sep}t=${Date.now()}` : ""}`;
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  appState.cache[path] = data;
  return data;
}

function isMovieAllowedInKids(movie) {
  if (appState.extState?.activeProfile !== "kids") return true;
  const cert = String(movie.certification || "").toUpperCase();
  if (cert.includes("18") || cert.includes("16") || cert === "R" || cert === "NC-17") return false;
  const cats = movie.categories || movie.gn || [];
  for (const c of cats) {
    if (KIDS_BLOCKED_SLUGS.has(foldAccents(c))) return false;
  }
  return true;
}

function showModal(title, bodyHtml, buttons) {
  els.modalTitle.textContent = title;
  els.modalBody.innerHTML = bodyHtml;
  els.modalActions.innerHTML = "";
  for (const b of buttons) {
    const btn = document.createElement("button");
    btn.className = `btn ${b.primary ? "btn-gold" : b.danger ? "btn-danger" : "btn-ghost"}`;
    btn.textContent = b.label;
    btn.addEventListener("click", () => b.onClick?.());
    els.modalActions.appendChild(btn);
  }
  els.extModal.classList.remove("hidden");
}

function closeModal() {
  els.extModal.classList.add("hidden");
  els.modalBody.innerHTML = "";
  els.modalActions.innerHTML = "";
}

async function openWebAppTab(query = "") {
  await chrome.tabs.create({ url: `${WEBAPP_URL}${query}` });
}

function refreshProfileUi() {
  const isKids = appState.extState?.activeProfile === "kids";
  els.kidsBadge.classList.toggle("hidden", !isKids);
  els.btnFooterKids.textContent = isKids ? "🔓 Gyerekzár feloldása" : "🔒 Gyerekzár";
}

function promptPinAction(title, promptText, confirmLabel, onSuccess) {
  showModal(
    title,
    `<p>${escapeHtml(promptText)}</p><input id="pinModalInput" type="password" inputmode="numeric" maxlength="4" class="ext-input" placeholder="4 számjegyű PIN (alapértelmezett: 0000)">`,
    [
      {
        label: confirmLabel,
        primary: true,
        onClick: async () => {
          const entered = String(document.getElementById("pinModalInput")?.value || "").trim();
          const currentPin = appState.extState?.pinCode || "0000";
          if (!/^\d{4}$/.test(entered)) {
            els.modalBody.insertAdjacentHTML("beforeend", `<p style="color:#F87171;">4 számjegyet adj meg!</p>`);
            return;
          }
          if (entered !== currentPin) {
            els.modalBody.insertAdjacentHTML("beforeend", `<p style="color:#F87171;">Hibás PIN-kód!</p>`);
            return;
          }
          closeModal();
          await onSuccess(entered);
        }
      },
      { label: "Mégse", onClick: closeModal }
    ]
  );
  setTimeout(() => document.getElementById("pinModalInput")?.focus(), 40);
}

async function handleToggleKidsMode() {
  const st = appState.extState;
  const currentlyKids = st.activeProfile === "kids";
  if (!currentlyKids) {
    promptPinAction(
      "Gyerekzár bekapcsolása",
      "Add meg a 4 számjegyű PIN-kódot a gyerekzár lezárásához:",
      "Lezárás",
      async () => {
        appState.extState = await window.CsoroflixExtStorage.setPinAndProfile(null, "kids");
        refreshProfileUi();
        await renderCurrentTab();
      }
    );
  } else {
    promptPinAction(
      "Gyerekzár feloldása",
      "Add meg a 4 számjegyű PIN-kódot a felnőtt profilhoz való visszatéréshez:",
      "Feloldás",
      async () => {
        appState.extState = await window.CsoroflixExtStorage.setPinAndProfile(null, "main");
        refreshProfileUi();
        await renderCurrentTab();
      }
    );
  }
}

/* ---- TAB 1: KATALÓGUS ---- */
function renderMovieRows(items, label) {
  if (label) els.statusLabel.textContent = label;
  const filtered = (items || []).filter(isMovieAllowedInKids);
  if (!filtered.length) {
    els.resultsList.innerHTML = `<div class="empty-state">Nincs megjeleníthető film ebben a listában.</div>`;
    return;
  }

  let html = "";
  const limit = Math.min(filtered.length, 40);
  for (let i = 0; i < limit; i++) {
    const m = unsealMovie({ ...filtered[i] });
    const title = m.title || m.t || m.hungarian_title || "Ismeretlen film";
    const year = m.year || m.y || "-";
    const rating = m.rating || m.r || 0;
    const poster = m.poster_url || m.p || "";
    const badge = m.doctor_status ? ` • ${formatDoctorBadge(m.doctor_status)}` : "";
    const genres = (m.genres || m.gn || []).slice(0, 3).join(", ");
    html += `
      <div class="movie-row" data-idx="${i}">
        <img class="movie-poster" src="${poster ? escapeHtml(poster) : "icons/icon48.png"}" alt="">
        <div class="movie-info">
          <div class="movie-title">${escapeHtml(title)}</div>
          <div class="movie-meta">${escapeHtml(year)}${rating ? ` • ★ ${Number(rating).toFixed(1)}` : ""}${escapeHtml(badge)}</div>
          ${genres ? `<div class="movie-genres">${escapeHtml(genres)}</div>` : ""}
        </div>
      </div>`;
  }
  els.resultsList.innerHTML = html;

  els.resultsList.querySelectorAll(".movie-row").forEach((row) => {
    row.addEventListener("click", () => {
      const idx = Number(row.getAttribute("data-idx"));
      openMovieDetail(filtered[idx]);
    });
  });
}

async function loadSearchPool() {
  if (appState.searchPool) return appState.searchPool;
  const idx = await fetchCatalogJson("search/index.json");
  const chunks = idx?.chunks || [];
  const loaded = await Promise.all(
    chunks.map((c) => fetchCatalogJson(c.path).catch(() => ({ items: [] })))
  );
  const pool = [];
  for (const ch of loaded) {
    if (Array.isArray(ch?.items)) pool.push(...ch.items);
  }
  appState.searchPool = pool;
  return pool;
}

async function renderCatalogTab() {
  const mode = appState.catalogMode;
  const st = appState.extState;
  const prof = st.profiles[st.activeProfile];
  els.genreSelectorBar.classList.toggle("hidden", mode !== "genres");

  const q = foldAccents(els.searchInput.value.trim());
  if (q) {
    els.statusLabel.textContent = "Keresés a teljes katalógusban...";
    try {
      const pool = await loadSearchPool();
      const custom = st.customMovies || [];
      const all = [...custom, ...pool];
      const tokens = q.split(/\s+/);
      const hits = [];
      for (const item of all) {
        const hay = item.sb || foldAccents(`${item.t || item.title || ""} ${item.ot || ""} ${item.y || item.year || ""}`);
        if (tokens.every((t) => hay.includes(t))) hits.push(item);
        if (hits.length >= 40) break;
      }
      renderMovieRows(hits, `Találatok: ${hits.length}${hits.length === 40 ? "+" : ""}`);
    } catch (_e) {
      els.statusLabel.textContent = "Hiba a keresőindex betöltésekor.";
    }
    return;
  }

  try {
    if (mode === "featured") {
      const data = await fetchCatalogJson("featured.json");
      appState.featured = data?.items || [];
      renderMovieRows(appState.featured, `Kiemelt ajánló (${appState.featured.length} film)`);
    } else if (mode === "latest") {
      const data = await fetchCatalogJson("latest.json");
      renderMovieRows(data?.items || [], `Új filmek (${data?.items?.length || 0})`);
    } else if (mode === "popular") {
      const data = await fetchCatalogJson("popular.json");
      renderMovieRows(data?.items || [], `Népszerű filmek (${data?.items?.length || 0})`);
    } else if (mode === "genres") {
      if (!appState.genresList.length) {
        const gData = await fetchCatalogJson("genres.json");
        appState.genresList = (gData?.genres || []).filter((g) => !KIDS_BLOCKED_SLUGS.has(g.slug) || st.activeProfile !== "kids");
      }
      els.genreSelectorBar.innerHTML = appState.genresList
        .map((g) => `<button class="chip-btn ${g.slug === appState.activeGenreSlug ? "active" : ""}" data-slug="${escapeHtml(g.slug)}">${escapeHtml(g.name)} (${g.count})</button>`)
        .join("");
      els.genreSelectorBar.querySelectorAll("[data-slug]").forEach((btn) => {
        btn.addEventListener("click", () => {
          appState.activeGenreSlug = btn.getAttribute("data-slug");
          renderCatalogTab();
        });
      });
      const slug = appState.activeGenreSlug || "all";
      const page = await fetchCatalogJson(`genres/${slug}/page-001.json`);
      renderMovieRows(page?.items || [], `Műfaj: ${slug} (${page?.total_items || 0} film)`);
    } else if (mode === "favorites" || mode === "watchlater") {
      const ids = mode === "favorites" ? prof.favorites : prof.watchLater;
      if (!ids.length) {
        renderMovieRows([], mode === "favorites" ? "Kedvencek (0)" : "Megnézendő (0)");
        return;
      }
      const pool = await loadSearchPool();
      const map = new Map(pool.map((x) => [x.id, x]));
      for (const cm of st.customMovies || []) map.set(cm.id, cm);
      const list = ids.map((id) => map.get(id)).filter(Boolean);
      renderMovieRows(list, `${mode === "favorites" ? "Kedvencek" : "Megnézendő"} (${list.length})`);
    } else if (mode === "history") {
      renderMovieRows(prof.history || [], `Filmnézési előzmények (${prof.history?.length || 0})`);
    }
  } catch (_e) {
    els.statusLabel.textContent = "Nem sikerült elérni a katalógust.";
    els.resultsList.innerHTML = `<div class="empty-state">Ellenőrizd az internetkapcsolatot, majd próbáld újra.</div>`;
  }
}

async function openMovieDetail(summaryObj, liveMeta = null) {
  const mid = typeof summaryObj === "string" ? summaryObj : summaryObj?.id;
  if (!mid) return;
  els.detailOverlay.classList.remove("hidden");
  els.detailOverlay.innerHTML = `<p class="status-text">Filmadatlap és források betöltése...</p>`;

  let detail = (appState.extState?.customMovies || []).find((m) => m.id === mid) || null;
  if (!detail) {
    try {
      const raw = await fetchCatalogJson(`movies/${mid}.json`);
      detail = unsealMovie({ ...raw });
    } catch (_e) {
      detail = typeof summaryObj === "object" ? unsealMovie({ ...summaryObj }) : null;
    }
  }
  if (!detail) {
    els.detailOverlay.innerHTML = `<p class="status-text">A filmadatlap nem tölthető be.</p><button id="btnCloseDetailErr" class="btn btn-gold">Vissza</button>`;
    document.getElementById("btnCloseDetailErr")?.addEventListener("click", () => els.detailOverlay.classList.add("hidden"));
    return;
  }

  const prof = appState.extState.profiles[appState.extState.activeProfile];
  const isFav = prof.favorites.includes(mid);
  const isWl = prof.watchLater.includes(mid);
  const sources = detail.sources || [];
  const reportedMap = appState.extState.reportedSources || {};

  const sourceRows = sources.length
    ? sources.map((s, idx) => {
        const repKey = `${mid}::${s.vcode || idx}`;
        const docStatus = reportedMap[repKey]?.status || s.doctor_status || detail.doctor_status || "verified";
        return `
          <div class="source-item">
            <div>
              <div><strong>${escapeHtml(s.label || s.provider || `Forrás #${idx + 1}`)}</strong> • ${formatDoctorBadge(docStatus)}</div>
              <div class="status-text">${escapeHtml(s.language || "ismeretlen")} • ${escapeHtml(s.quality || "SD/HD")} • Felirat: ${escapeHtml(s.subtitles || "nincs")}</div>
            </div>
            <div class="btn-row">
              <button class="btn btn-gold btn-sm" data-play-src="${idx}">▶ Indítás</button>
              <button class="btn btn-ghost btn-sm" data-rep-src="${escapeHtml(repKey)}">⚠ Hiba</button>
            </div>
          </div>`;
      }).join("")
    : `<p class="status-text">Nincs beágyazható forrás ezen az adatlapon.</p>`;

  const liveNote = liveMeta
    ? `<div class="detected-box" style="margin:0;">📺 <strong>${escapeHtml(liveMeta.channelName)}</strong> • Szinkronizált kezdés: ${Math.floor(liveMeta.startSec / 60)} perc</div>`
    : "";

  const pairedTv = appState.extState?.pairedTv;
  const tvBtnHtml = pairedTv?.token
    ? `<button id="btnDetSendTv" class="btn btn-ghost">📱 Indítás a TV-n (${escapeHtml(pairedTv.tvName || "TV")})</button>`
    : "";

  els.detailOverlay.innerHTML = `
    <div class="btn-row" style="justify-content:space-between;align-items:center;">
      <button id="btnDetailBack" class="btn btn-ghost">← Vissza</button>
      <span class="status-text">${escapeHtml(detail.certification || "KN")}</span>
    </div>
    ${liveNote}
    <div class="detail-head">
      <img class="detail-poster" src="${detail.poster_url ? escapeHtml(detail.poster_url) : "icons/icon128.png"}" alt="">
      <div>
        <h2 style="font-size:16px;color:#FFB800;">${escapeHtml(detail.hungarian_title || detail.title || "")}</h2>
        <div class="status-text" style="margin:4px 0;">${escapeHtml(detail.original_title || "")} (${escapeHtml(detail.year || "-")}) • ${detail.runtime_minutes ? `${detail.runtime_minutes} perc` : "-"}</div>
        <div class="status-text">★ ${Number(detail.rating || 0).toFixed(1)} • ${(detail.genres || []).join(", ")}</div>
        <div class="btn-row" style="margin-top:8px;">
          <button id="btnDetPlay" class="btn btn-gold">▶ Lejátszás</button>
          <button id="btnDetFav" class="btn btn-ghost">${isFav ? "★ Kedvenc" : "☆ Kedvenc"}</button>
          <button id="btnDetWl" class="btn btn-ghost">${isWl ? "✓ Listán" : "+ Megnézendő"}</button>
          ${tvBtnHtml}
        </div>
      </div>
    </div>
    <p class="detail-overview">${escapeHtml(detail.overview || "Nincs magyar nyelvű leírás.")}</p>
    <div class="panel-title">Elérhető videóforrások (${sources.length})</div>
    ${sourceRows}
  `;

  document.getElementById("btnDetailBack")?.addEventListener("click", () => {
    els.detailOverlay.classList.add("hidden");
  });

  document.getElementById("btnDetPlay")?.addEventListener("click", async () => {
    appState.extState = await window.CsoroflixExtStorage.addHistoryEntry({
      id: mid,
      title: detail.hungarian_title || detail.title || "",
      year: detail.year,
      poster_url: detail.poster_url
    });
    const extra = liveMeta?.startSec ? `&start=${Math.floor(liveMeta.startSec)}` : "";
    await openWebAppTab(`?movie=${encodeURIComponent(mid)}${extra}`);
  });

  document.getElementById("btnDetFav")?.addEventListener("click", async () => {
    appState.extState = await window.CsoroflixExtStorage.toggleFavorite(mid);
    await openMovieDetail(detail, liveMeta);
  });

  document.getElementById("btnDetWl")?.addEventListener("click", async () => {
    appState.extState = await window.CsoroflixExtStorage.toggleWatchLater(mid);
    await openMovieDetail(detail, liveMeta);
  });

  document.getElementById("btnDetSendTv")?.addEventListener("click", async () => {
    await sendRemoteCommand({ type: "play_movie", movieId: mid });
  });

  els.detailOverlay.querySelectorAll("[data-play-src]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      appState.extState = await window.CsoroflixExtStorage.addHistoryEntry({
        id: mid,
        title: detail.hungarian_title || detail.title || "",
        year: detail.year,
        poster_url: detail.poster_url
      });
      await openWebAppTab(`?movie=${encodeURIComponent(mid)}`);
    });
  });

  els.detailOverlay.querySelectorAll("[data-rep-src]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.getAttribute("data-rep-src");
      appState.extState = await window.CsoroflixExtStorage.markSourceReported(key, "user_reported");
      await openMovieDetail(detail, liveMeta);
    });
  });
}

/* ---- TAB 2: ÉLŐ TV ---- */
function formatCountdown(sec) {
  const s = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  const pad = (n) => (n < 10 ? "0" : "") + n;
  return `${h > 0 ? `${h}:` : ""}${pad(m)}:${pad(r)}`;
}

function formatHm(epochSec) {
  const d = new Date(epochSec * 1000);
  const pad = (n) => (n < 10 ? "0" : "") + n;
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function computeChannelState(ch, nowSec) {
  const progs = ch?.programs || [];
  if (!progs.length) return null;
  const cycle = Math.max(1, ch.cycle_duration_sec || 5400);
  const anchor = ch.epoch_anchor_sec || 0;
  const offset = (((nowSec - anchor) % cycle) + cycle) % cycle;
  let curIdx = 0;
  for (let i = 0; i < progs.length; i++) {
    if (offset >= progs[i].offset_start && offset < progs[i].offset_end) {
      curIdx = i;
      break;
    }
  }
  const cur = progs[curIdx];
  const next = progs[(curIdx + 1) % progs.length];
  const elapsedSec = Math.max(0, offset - cur.offset_start);
  const durSec = Math.max(1, cur.duration_sec || (cur.offset_end - cur.offset_start) || 5400);
  const remainingSec = Math.max(0, durSec - elapsedSec);
  const curStart = nowSec - elapsedSec;
  const curEnd = curStart + durSec;
  const nextEnd = curEnd + (next?.duration_sec || 5400);
  return {
    current: cur,
    next,
    elapsedSec,
    remainingSec,
    percent: Math.min(100, Math.max(0, Math.round((elapsedSec / durSec) * 100))),
    windowText: `${formatHm(curStart)}–${formatHm(curEnd)}`,
    nextWindowText: `${formatHm(curEnd)}–${formatHm(nextEnd)}`
  };
}

function stopLiveTicker() {
  if (appState.liveTickerId) {
    clearInterval(appState.liveTickerId);
    appState.liveTickerId = null;
  }
}

async function renderLiveTab(force = false) {
  stopLiveTicker();
  els.liveStatusLabel.textContent = "Élő TV csatornák betöltése...";
  try {
    const data = await fetchCatalogJson("live_tv.json", force);
    const isKids = appState.extState?.activeProfile === "kids";
    const channels = (data?.channels || []).filter((ch) => !isKids || !!ch.is_kids_safe);
    appState.liveChannels = channels;
    els.liveStatusLabel.textContent = `${channels.length} szinkronizált virtuális TV-csatorna`;

    if (!channels.length) {
      els.liveList.innerHTML = `<div class="empty-state">Nincs elérhető élő csatorna ezzel a profillal.</div>`;
      return;
    }

    const nowSec = Math.floor(Date.now() / 1000);
    els.liveList.innerHTML = channels.map((ch, idx) => {
      const st = computeChannelState(ch, nowSec);
      if (!st) return "";
      return `
        <div class="panel-card">
          <div class="live-card-top">
            <strong style="color:#FFB800;">${escapeHtml(ch.name)}</strong>
            <span class="live-ch-badge">● ÉLŐ • CH ${ch.number}</span>
          </div>
          <div class="status-text">${escapeHtml(ch.description)}</div>
          <div style="font-weight:700;" id="extLiveTitle-${idx}">${escapeHtml(st.current.title)} (${escapeHtml(st.current.year || "-")})</div>
          <div class="status-text" id="extLiveMeta-${idx}">Most (${st.windowText}) • Hátra: <strong>${formatCountdown(st.remainingSec)}</strong></div>
          <div class="live-prog-track"><div class="live-prog-fill" id="extLiveFill-${idx}" style="width:${st.percent}%;"></div></div>
          <div class="status-text" id="extLiveNext-${idx}">Következő (${st.nextWindowText}): ${escapeHtml(st.next?.title || "-")}</div>
          <div class="btn-row">
            <button class="btn btn-gold btn-sm" data-live-tune="${idx}">▶ Bekapcsolás élőben</button>
            <button class="btn btn-ghost btn-sm" data-live-epg="${idx}">Műsorújság</button>
          </div>
        </div>`;
    }).join("");

    els.liveList.querySelectorAll("[data-live-tune]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ch = channels[Number(btn.getAttribute("data-live-tune"))];
        const st = computeChannelState(ch, Math.floor(Date.now() / 1000));
        if (!st?.current) return;
        openMovieDetail(st.current.movie_id, {
          channelName: ch.name,
          startSec: st.current.exact_sync_supported ? st.elapsedSec : 0
        });
      });
    });

    els.liveList.querySelectorAll("[data-live-epg]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ch = channels[Number(btn.getAttribute("data-live-epg"))];
        const now = Math.floor(Date.now() / 1000);
        const st = computeChannelState(ch, now);
        if (!st) return;
        let idxCur = ch.programs.findIndex((p) => p.movie_id === st.current.movie_id);
        if (idxCur < 0) idxCur = 0;
        let cursor = now - st.elapsedSec;
        let listHtml = "";
        for (let k = 0; k < Math.min(8, ch.programs.length); k++) {
          const item = ch.programs[(idxCur + k) % ch.programs.length];
          const end = cursor + (item.duration_sec || 5400);
          listHtml += `<div style="padding:6px;border-radius:6px;background:${k === 0 ? "rgba(255,184,0,0.16)" : "#0F1725"};"><strong>${k === 0 ? "● ÉLŐ " : ""}${formatHm(cursor)}–${formatHm(end)}</strong> • ${escapeHtml(item.title)}</div>`;
          cursor = end;
        }
        showModal(`${ch.name} – Műsorújság`, listHtml, [
          { label: "Bezárás", primary: true, onClick: closeModal }
        ]);
      });
    });

    appState.liveTickerId = setInterval(() => {
      if (appState.activeTab !== "live") {
        stopLiveTicker();
        return;
      }
      const s = Math.floor(Date.now() / 1000);
      channels.forEach((ch, idx) => {
        const st = computeChannelState(ch, s);
        if (!st) return;
        const tEl = document.getElementById(`extLiveTitle-${idx}`);
        const mEl = document.getElementById(`extLiveMeta-${idx}`);
        const fEl = document.getElementById(`extLiveFill-${idx}`);
        const nEl = document.getElementById(`extLiveNext-${idx}`);
        if (tEl) tEl.textContent = `${st.current.title} (${st.current.year || "-"})`;
        if (mEl) mEl.innerHTML = `Most (${st.windowText}) • Hátra: <strong>${formatCountdown(st.remainingSec)}</strong>`;
        if (fEl) fEl.style.width = `${st.percent}%`;
        if (nEl) nEl.textContent = `Következő (${st.nextWindowText}): ${st.next?.title || "-"}`;
      });
    }, 1000);
  } catch (_e) {
    els.liveStatusLabel.textContent = "Nem tölthető be az élő műsorrend.";
  }
}

/* ---- TAB 3: TÁVIRÁNYÍTÓ (CSOROFLIX REMOTE) ---- */
async function ensureLanOriginPermission(host, port) {
  const origin = `http://${host}:${port}/*`;
  return chrome.permissions.request({ origins: [origin] });
}

async function sendRemoteCommand(cmdObj) {
  const tv = appState.extState?.pairedTv;
  if (!tv?.host || !tv?.port || !tv?.token) return;
  const stEl = document.getElementById("extRemStatus");
  try {
    const granted = await ensureLanOriginPermission(tv.host, tv.port);
    if (!granted) {
      if (stEl) stEl.textContent = "Helyi TV hálózati engedély megtagadva.";
      return;
    }
    const resp = await fetch(`http://${tv.host}:${tv.port}/api/command`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${tv.token}`
      },
      body: JSON.stringify(cmdObj)
    });
    const ack = await resp.json();
    if (stEl) {
      stEl.textContent = ack.ok
        ? `TV válasz: ${ack.state?.isPlayerOpen ? `Lejátszás – ${ack.state.title || ""}` : `Menü (${ack.state?.route || "home"})`}`
        : `Hiba: ${ack.error || "Sikertelen"}`;
    }
  } catch (err) {
    if (stEl) stEl.textContent = `Nem érhető el a TV: ${err.message}`;
  }
}

function renderRemoteTab() {
  const tv = appState.extState?.pairedTv;
  let ctrlHtml = "";
  if (tv?.token) {
    ctrlHtml = `
      <div class="panel-card">
        <div class="live-card-top">
          <span style="color:#34D399;font-weight:700;">Csatlakozva: ${escapeHtml(tv.tvName || "TV")} (${escapeHtml(tv.host)}:${tv.port})</span>
          <button id="btnExtUnpair" class="btn btn-danger btn-sm">Leválasztás</button>
        </div>
        <div id="extRemStatus" class="status-text">Vezérlésre kész.</div>
        <div class="btn-row">
          <input id="extRemSearchInp" type="search" class="ext-input" placeholder="Film keresése és indítása a TV-n...">
          <button id="btnExtRemSearch" class="btn btn-gold btn-sm">Küldés</button>
        </div>
        <div id="extRemHits" style="display:flex;flex-direction:column;gap:4px;"></div>
        <div class="panel-title">Lejátszás</div>
        <div class="btn-row">
          <button class="btn btn-gold btn-sm" data-rm="play_pause">▶/⏸</button>
          <button class="btn btn-ghost btn-sm" data-rm="rw30">-30s</button>
          <button class="btn btn-ghost btn-sm" data-rm="rw10">-10s</button>
          <button class="btn btn-ghost btn-sm" data-rm="ff10">+10s</button>
          <button class="btn btn-ghost btn-sm" data-rm="ff30">+30s</button>
          <button class="btn btn-ghost btn-sm" data-rm="next_source">Forrás</button>
          <button class="btn btn-danger btn-sm" data-rm="stop">⏹ Stop</button>
        </div>
        <div class="panel-title">Menü D-pad</div>
        <div class="dpad-grid">
          <div></div><button class="btn btn-ghost btn-sm" data-rn="up">▲ Fel</button><div></div>
          <button class="btn btn-ghost btn-sm" data-rn="left">◄ Balra</button>
          <button class="btn btn-gold btn-sm" data-rn="ok">OK</button>
          <button class="btn btn-ghost btn-sm" data-rn="right">► Jobbra</button>
          <button class="btn btn-ghost btn-sm" data-rn="back">↩ Vissza</button>
          <button class="btn btn-ghost btn-sm" data-rn="down">▼ Le</button>
          <button class="btn btn-ghost btn-sm" data-rn="home">🏠 Kezdőlap</button>
        </div>
      </div>`;
  }

  els.remoteContainer.innerHTML = `
    ${ctrlHtml}
    <div class="panel-card">
      <div class="panel-title">TV Párosítás azonos Wi-Fi-n</div>
      <div class="status-text">Nyisd meg a TV-n a <strong>CSOROFLIX → Távirányító</strong> menüt, és írd be az ott látható IP-címet és 6 számjegyű kódot.</div>
      <div class="btn-row">
        <input id="extHostInp" type="text" class="ext-input" value="${escapeHtml(tv?.host || "")}" placeholder="TV IP (pl. 192.168.0.220)">
        <input id="extPortInp" type="number" class="ext-input" style="max-width:85px;" value="${escapeHtml(tv?.port || 18457)}" placeholder="Port">
      </div>
      <div class="btn-row">
        <input id="extCodeInp" type="password" inputmode="numeric" maxlength="6" class="ext-input" placeholder="6 számjegyű kód">
        <button id="btnExtPair" class="btn btn-gold">Párosítás</button>
      </div>
      <div id="extPairStatus" class="status-text"></div>
    </div>`;

  document.getElementById("btnExtPair")?.addEventListener("click", async () => {
    const host = String(document.getElementById("extHostInp")?.value || "").trim();
    const port = Number(document.getElementById("extPortInp")?.value) || 18457;
    const code = String(document.getElementById("extCodeInp")?.value || "").trim();
    const stEl = document.getElementById("extPairStatus");
    if (!host || !/^\d{6}$/.test(code)) {
      if (stEl) stEl.textContent = "Add meg a TV IP-címét és a 6 jegyű kódot!";
      return;
    }
    try {
      const granted = await ensureLanOriginPermission(host, port);
      if (!granted) {
        if (stEl) stEl.textContent = "A TV-hez szükséges helyi hálózati engedély nem lett megadva.";
        return;
      }
      if (stEl) stEl.textContent = "Kapcsolódás a TV-hez...";
      const resp = await fetch(`http://${host}:${port}/api/pair`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code, device: "CSOROFLIX Chrome Kiegészítő" })
      });
      const r = await resp.json();
      if (r?.ok && r?.token) {
        appState.extState = await window.CsoroflixExtStorage.setPairedTv({
          tvName: r.tvName || "CSOROFLIX TV",
          host,
          port,
          token: r.token
        });
        renderRemoteTab();
      } else if (stEl) {
        stEl.textContent = `Sikertelen: ${r?.error || "Hibás kód"}`;
      }
    } catch (err) {
      if (stEl) stEl.textContent = `Nem érhető el a TV: ${err.message}`;
    }
  });

  document.getElementById("btnExtUnpair")?.addEventListener("click", async () => {
    appState.extState = await window.CsoroflixExtStorage.setPairedTv(null);
    renderRemoteTab();
  });

  els.remoteContainer.querySelectorAll("[data-rm]").forEach((btn) => {
    btn.addEventListener("click", () => sendRemoteCommand({ type: "media", action: btn.getAttribute("data-rm") }));
  });
  els.remoteContainer.querySelectorAll("[data-rn]").forEach((btn) => {
    btn.addEventListener("click", () => sendRemoteCommand({ type: "nav", action: btn.getAttribute("data-rn") }));
  });

  document.getElementById("btnExtRemSearch")?.addEventListener("click", () => {
    const q = document.getElementById("extRemSearchInp")?.value || "";
    sendRemoteCommand({ type: "search", query: q });
  });

  document.getElementById("extRemSearchInp")?.addEventListener("input", async (e) => {
    const q = foldAccents(e.target.value.trim());
    const box = document.getElementById("extRemHits");
    if (!box) return;
    if (q.length < 2) {
      box.innerHTML = "";
      return;
    }
    const pool = await loadSearchPool();
    const hits = pool.filter((it) => (it.sb || foldAccents(it.t || "")).includes(q)).slice(0, 6);
    box.innerHTML = hits.map((h) => `
      <div class="stat-row">
        <span>${escapeHtml(h.t)} (${escapeHtml(h.y || "-")})</span>
        <button class="btn btn-gold btn-sm" data-tv-play-id="${escapeHtml(h.id)}">▶ TV</button>
      </div>`).join("");
    box.querySelectorAll("[data-tv-play-id]").forEach((b) => {
      b.addEventListener("click", () => sendRemoteCommand({ type: "play_movie", movieId: b.getAttribute("data-tv-play-id") }));
    });
  });
}

/* ---- TAB 4: DOCTOR, GYEREKZÁR & BEÁLLÍTÁSOK ---- */
async function renderDoctorTab(force = false) {
  els.doctorContainer.innerHTML = `<p class="status-text">CSOROFLIX Doctor állapot lekérdezése...</p>`;
  try {
    const [st, doc] = await Promise.all([
      fetchCatalogJson("status.json", force),
      fetchCatalogJson("doctor_report.json", force)
    ]);
    const sc = doc?.status_counts || {};
    const dc = doc?.checks || {};
    const sleepLeftMin = appState.extState?.sleepTimerUntil > Date.now()
      ? Math.ceil((appState.extState.sleepTimerUntil - Date.now()) / 60000)
      : 0;

    els.doctorContainer.innerHTML = `
      <div class="panel-card">
        <div class="panel-title">Katalógus &amp; Doctor Állapot</div>
        <div class="stat-row"><span>Elérhető filmek</span><strong>${st?.total_movies || 0}</strong></div>
        <div class="stat-row"><span>Katalógus verzió</span><strong>${escapeHtml(st?.catalog_version || "-")}</strong></div>
        <div class="stat-row"><span>Utolsó frissítés</span><strong>${escapeHtml(st?.last_successful_update || "-")}</strong></div>
        <div class="doc-grid">
          <div class="doc-pill"><span>🟢 Ellenőrzött</span><strong>${sc.verified || 0}</strong></div>
          <div class="doc-pill"><span>🔵 TV-kompatibilis</span><strong>${sc.tv_compatible || 0}</strong></div>
          <div class="doc-pill"><span>🟡 Bizonytalan</span><strong>${sc.uncertain || 0}</strong></div>
          <div class="doc-pill"><span>🔴 Nem elérhető</span><strong>${sc.unavailable || 0}</strong></div>
        </div>
        <div class="stat-row"><span>Törölt / privát forrás szűrve</span><strong>${(dc.deleted_deactivated || 0) + (dc.private_hidden || 0)}</strong></div>
        <div class="stat-row"><span>Összevont duplikátumok</span><strong>${dc.duplicates_merged || 0}</strong></div>
        <div class="stat-row"><span>Javított cím / poszter / leírás</span><strong>${(dc.bad_title_repaired || 0) + (dc.missing_poster_repaired || 0) + (dc.missing_hu_overview_repaired || 0)}</strong></div>
        <div class="stat-row"><span>Visszaállási adatbázis-védelem</span><strong>Aktív</strong></div>
        <button id="btnDocReload" class="btn btn-gold btn-sm">↻ Katalógus újratöltése</button>
      </div>

      <div class="panel-card">
        <div class="panel-title">Gyerekzár, Elalvásidőzítő &amp; Adatvédelem</div>
        <div class="btn-row">
          <button id="btnDocToggleKids" class="btn btn-ghost btn-sm">${appState.extState.activeProfile === "kids" ? "🔓 Gyerekzár feloldása" : "🔒 Gyerekzár lezárása"}</button>
          <button id="btnDocChangePin" class="btn btn-ghost btn-sm">🔑 PIN-kód módosítása</button>
        </div>
        <div class="stat-row">
          <span>Elalvásidőzítő (${sleepLeftMin ? `${sleepLeftMin} perc van hátra` : "Kikapcsolva"})</span>
          <select id="selSleepTimer" class="ext-input" style="max-width:120px;padding:3px 6px;">
            <option value="0">Kikapcsolva</option>
            <option value="15">15 perc</option>
            <option value="30">30 perc</option>
            <option value="60">60 perc</option>
            <option value="90">90 perc</option>
          </select>
        </div>
        <div class="btn-row">
          <button id="btnPrivacyPage" class="btn btn-ghost btn-sm">📄 Adatvédelmi tájékoztató</button>
          <button id="btnClearExtData" class="btn btn-danger btn-sm">🗑 Helyi adatok törlése</button>
        </div>
      </div>

      <div class="panel-card">
        <div class="panel-title">${escapeHtml(DONATE_TEXT)}</div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
          <a href="${DONATE_URL}" target="_blank" rel="noopener noreferrer" class="btn btn-gold" style="display:inline-flex;align-items:center;text-decoration:none;">
            ${BEER_SVG} PayPal támogatás
          </a>
          <img src="assets/donate-qr.png" alt="PayPal QR" style="width:88px;height:88px;background:#fff;padding:4px;border-radius:8px;">
        </div>
      </div>`;

    document.getElementById("btnDocReload")?.addEventListener("click", () => renderDoctorTab(true));
    document.getElementById("btnDocToggleKids")?.addEventListener("click", handleToggleKidsMode);
    document.getElementById("btnDocChangePin")?.addEventListener("click", () => {
      promptPinAction(
        "PIN-kód módosítása",
        "Add meg a jelenlegi 4 számjegyű PIN-kódot:",
        "Tovább",
        async () => {
          showModal(
            "Új PIN-kód beállítása",
            `<p>Add meg az új 4 számjegyű PIN-kódot:</p><input id="newPinInp" type="password" inputmode="numeric" maxlength="4" class="ext-input" placeholder="Új 4 számjegy">`,
            [
              {
                label: "Mentés",
                primary: true,
                onClick: async () => {
                  const np = String(document.getElementById("newPinInp")?.value || "").trim();
                  if (!/^\d{4}$/.test(np)) return;
                  appState.extState = await window.CsoroflixExtStorage.setPinAndProfile(np, null);
                  closeModal();
                }
              },
              { label: "Mégse", onClick: closeModal }
            ]
          );
        }
      );
    });

    document.getElementById("selSleepTimer")?.addEventListener("change", async (e) => {
      const mins = Number(e.target.value) || 0;
      const resp = await chrome.runtime.sendMessage({ type: "setSleepTimer", minutes: mins });
      appState.extState.sleepTimerUntil = resp?.until || 0;
      await renderDoctorTab(false);
    });

    document.getElementById("btnPrivacyPage")?.addEventListener("click", async () => {
      await chrome.tabs.create({ url: "https://zsirafmix.github.io/csoroflix/webos-app/privacy.html" });
    });

    document.getElementById("btnClearExtData")?.addEventListener("click", async () => {
      appState.extState = await window.CsoroflixExtStorage.clearAllUserData();
      refreshProfileUi();
      await renderDoctorTab(false);
    });
  } catch (_e) {
    els.doctorContainer.innerHTML = `<div class="empty-state">Nem sikerült lekérni a Doctor riportot.</div>`;
  }
}

/* ---- VIDEÓFELISMERÉS AKTÍV FÜLÖN ---- */
function isSupportedVideoTabUrl(url) {
  const u = String(url || "").toLowerCase();
  if (!u.startsWith("http")) return false;
  return (
    u.includes("youtube.com/watch") ||
    u.includes("youtu.be/") ||
    u.includes("videa.hu/videok") ||
    u.includes("videa.hu/player") ||
    u.includes("videakid.hu/videok") ||
    u.includes("videakid.hu/player") ||
    u.includes("indavideo.hu/video") ||
    u.includes("archive.org/details") ||
    u.includes(".mp4") ||
    u.includes(".m3u8")
  );
}

async function inspectActiveTab() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !isSupportedVideoTabUrl(tab.url)) return;
    els.detectedUrl.textContent = tab.title || tab.url;
    els.detectedCard.classList.remove("hidden");
    els.btnOpenDetected.addEventListener("click", async () => {
      const cleanTitle = String(tab.title || "")
        .replace(/\s*[-|]\s*(YouTube|VideaKid|Videa|Indavideo|Internet Archive).*$/i, "")
        .trim();
      await openWebAppTab(`?addurl=${encodeURIComponent(tab.url)}${cleanTitle ? `&title=${encodeURIComponent(cleanTitle)}` : ""}`);
    });
  } catch (_e) {}
}

async function renderCurrentTab() {
  els.viewCatalog.classList.toggle("hidden", appState.activeTab !== "catalog");
  els.viewLive.classList.toggle("hidden", appState.activeTab !== "live");
  els.viewRemote.classList.toggle("hidden", appState.activeTab !== "remote");
  els.viewDoctor.classList.toggle("hidden", appState.activeTab !== "doctor");

  if (appState.activeTab !== "live") stopLiveTicker();

  if (appState.activeTab === "catalog") await renderCatalogTab();
  else if (appState.activeTab === "live") await renderLiveTab();
  else if (appState.activeTab === "remote") renderRemoteTab();
  else if (appState.activeTab === "doctor") await renderDoctorTab();
}

async function boot() {
  appState.extState = await window.CsoroflixExtStorage.loadState();
  els.chkAdBlock.checked = appState.extState.adBlockEnabled !== false;
  refreshProfileUi();

  els.mainTabs.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      els.mainTabs.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      appState.activeTab = btn.getAttribute("data-tab");
      await renderCurrentTab();
    });
  });

  els.catalogSubNav.querySelectorAll(".chip-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      els.catalogSubNav.querySelectorAll(".chip-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      appState.catalogMode = btn.getAttribute("data-mode");
      els.searchInput.value = "";
      els.btnSearchClear.classList.add("hidden");
      await renderCatalogTab();
    });
  });

  let debounce = null;
  els.searchInput.addEventListener("input", () => {
    els.btnSearchClear.classList.toggle("hidden", !els.searchInput.value.trim());
    clearTimeout(debounce);
    debounce = setTimeout(() => renderCatalogTab(), 180);
  });

  els.btnSearchClear.addEventListener("click", async () => {
    els.searchInput.value = "";
    els.btnSearchClear.classList.add("hidden");
    await renderCatalogTab();
  });

  els.btnAddCustom.addEventListener("click", () => {
    showModal(
      "Saját videólink hozzáadása",
      `<input id="custTitleInp" type="text" class="ext-input" placeholder="Filmcím">
       <input id="custUrlInp" type="url" class="ext-input" placeholder="Videa / YouTube / Indavideo / MP4 URL">`,
      [
        {
          label: "Hozzáadás",
          primary: true,
          onClick: async () => {
            const title = String(document.getElementById("custTitleInp")?.value || "").trim();
            const url = String(document.getElementById("custUrlInp")?.value || "").trim();
            if (!title || !url.startsWith("http")) return;
            appState.extState = await window.CsoroflixExtStorage.addCustomMovie({
              id: `custom-${Date.now()}`,
              hungarian_title: title,
              title,
              year: new Date().getFullYear(),
              rating: 0,
              genres: ["Saját lista"],
              categories: [],
              overview: "Felhasználó által hozzáadott videóhivatkozás.",
              sources: [{ label: "Saját forrás", watch_url: url, embed_url: url, language: "ismeretlen", quality: "Egyéni", doctor_status: "verified" }]
            });
            closeModal();
            await renderCatalogTab();
          }
        },
        { label: "Mégse", onClick: closeModal }
      ]
    );
  });

  els.btnRandomMovie.addEventListener("click", async () => {
    const pool = (appState.searchPool?.length ? appState.searchPool : appState.featured).filter(isMovieAllowedInKids);
    if (!pool.length) return;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    await openMovieDetail(pick);
  });

  els.btnRefreshLive.addEventListener("click", () => renderLiveTab(true));

  els.btnOpenWebApp.addEventListener("click", () => openWebAppTab(""));
  els.btnOpenFullTab.addEventListener("click", async () => {
    await chrome.tabs.create({ url: chrome.runtime.getURL("popup.html") });
  });
  els.btnOpenSidePanel.addEventListener("click", async () => {
    try {
      const win = await chrome.windows.getCurrent();
      if (win?.id && chrome.sidePanel) {
        await chrome.sidePanel.open({ windowId: win.id });
      }
    } catch (_e) {}
  });

  els.chkAdBlock.addEventListener("change", async () => {
    const enabled = !!els.chkAdBlock.checked;
    await chrome.runtime.sendMessage({ type: "setAdBlock", enabled });
  });

  els.btnFooterKids.addEventListener("click", handleToggleKidsMode);
  document.getElementById("btnFooterDonate")?.addEventListener("click", () => {
    showModal(
      "Támogatás",
      `<p style="white-space:pre-line;line-height:1.45;">${escapeHtml(DONATE_TEXT)}</p>
       <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:8px;flex-wrap:wrap;">
         <a href="${DONATE_URL}" target="_blank" rel="noopener noreferrer" class="btn btn-gold" style="display:inline-flex;align-items:center;text-decoration:none;">
           ${BEER_SVG} PayPal megnyitása
         </a>
         <a href="${FB_GROUP_URL}" target="_blank" rel="noopener noreferrer" class="btn" style="background:#1877F2;color:#fff;text-decoration:none;">FB csoport</a>
         <img src="assets/donate-qr.png" alt="PayPal QR" style="width:110px;height:110px;background:#fff;padding:6px;border-radius:8px;">
       </div>`,
      [{ label: "Bezárás", primary: true, onClick: closeModal }]
    );
  });

  await inspectActiveTab();
  await renderCurrentTab();
}

boot();
