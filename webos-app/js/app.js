/* CSOROFLIX - Main LG webOS TV Application Controller (ES5 compatible) */
(function (global) {
  "use strict";

  var APP_VERSION = "1.0.26";
  var DONATE_URL = "https://www.paypal.com/donate/?hosted_button_id=KB5DA4H36GB9W";
  var DISCORD_URL = "https://discord.com/invite/Y4k8C3bYBf";
  var DEFAULT_STATS_URL = "https://csoroflix.giraffeland.hu/api/stats.php";
  var ALL_CATEGORY_DEFS = [
    { slug: "kiemelt", name: "Kiemelt filmek", special: true },
    { slug: "folytasd", name: "Folytasd a filmnézést", special: true },
    { slug: "ujonnan", name: "Újonnan hozzáadott filmek", special: true },
    { slug: "nepszeru", name: "Népszerű filmek", special: true },
    { slug: "ajanlott", name: "Neked ajánljuk", special: true },
    { slug: "kedvencek", name: "Kedvenceim", special: true },
    { slug: "megnezendo", name: "Megnézendő filmek", special: true },
    { slug: "kozvetlen-lejatszas", name: "TV-n közvetlenül lejátszható (MP4 / Internet Archive)" },
    { slug: "horror", name: "Horror" },
    { slug: "scifi", name: "Sci-fi" },
    { slug: "akcio", name: "Akció" },
    { slug: "thriller", name: "Thriller" },
    { slug: "vigjatek", name: "Vígjáték" },
    { slug: "fantasy", name: "Fantasy" },
    { slug: "kaland", name: "Kaland" },
    { slug: "drama", name: "Dráma" },
    { slug: "bunugyi", name: "Bűnügyi" },
    { slug: "misztikus", name: "Misztikus" },
    { slug: "haborus", name: "Háborús" },
    { slug: "western", name: "Western" },
    { slug: "romantikus", name: "Romantikus" },
    { slug: "dokumentumfilm", name: "Dokumentumfilm" },
    { slug: "animacio", name: "Animáció" },
    { slug: "csaladi", name: "Családi filmek" },
    { slug: "magyar-filmek", name: "Magyar filmek" },
    { slug: "retro-mozi", name: "Retro mozi" },
    { slug: "klasszikus-filmek", name: "Klasszikus filmek" },
    { slug: "katasztrofafilmek", name: "Katasztrófafilmek" },
    { slug: "zombifilmek", name: "Zombifilmek" },
    { slug: "posztapokaliptikus", name: "Posztapokaliptikus filmek" }
  ];

  var viewContainer = document.getElementById("viewContainer");
  var modalOverlay = document.getElementById("modalOverlay");
  var modalTitleEl = document.getElementById("modalTitle");
  var modalBodyEl = document.getElementById("modalBody");
  var modalActionsEl = document.getElementById("modalActions");
  var dimmerOverlay = document.getElementById("dimmerOverlay");

  var currentRoute = { name: "home", params: {} };
  var viewStack = [];
  var unlockedCategoriesSession = {};
  var dimTimer = null;

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function updateBadges(meta) {
    var demoBadge = document.getElementById("demoModeBadge");
    var offlineBadge = document.getElementById("offlineBadge");
    var isDemo = !!(meta && meta.demo) || global.CsoroflixCatalog.isDemoOnly();
    var isOffline = !!(meta && meta.offline) || (typeof navigator !== "undefined" && navigator.onLine === false);
    if (demoBadge) {
      if (isDemo) demoBadge.classList.remove("hidden");
      else demoBadge.classList.add("hidden");
    }
    if (offlineBadge) {
      if (isOffline) offlineBadge.classList.remove("hidden");
      else offlineBadge.classList.add("hidden");
    }
  }

  function updateClock() {
    var el = document.getElementById("clockDisplay");
    if (!el) return;
    var d = new Date();
    el.textContent = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
  }

  function resetDimTimer() {
    if (!dimmerOverlay.classList.contains("hidden")) {
      dimmerOverlay.classList.add("hidden");
    }
    if (dimTimer) clearTimeout(dimTimer);
    var mins = global.CsoroflixStorage.getSettings().autoDimMinutes || 0;
    if (mins > 0 && !global.CsoroflixPlayer.isOpen()) {
      dimTimer = setTimeout(function () {
        if (!global.CsoroflixPlayer.isOpen()) {
          dimmerOverlay.classList.remove("hidden");
        }
      }, mins * 60000);
    }
  }

  function showModal(title, htmlBody, buttons) {
    global.CsoroflixNav.pushFocus();
    modalTitleEl.textContent = title || "Értesítés";
    modalBodyEl.innerHTML = htmlBody || "";
    modalActionsEl.innerHTML = "";
    var list = buttons && buttons.length ? buttons : [{ label: "RENDBEN", primary: true, onClick: closeModal }];
    for (var i = 0; i < list.length; i++) {
      var b = document.createElement("button");
      b.className = "tv-btn " + (b.primary || list[i].primary ? "tv-btn-primary " : "") + "focusable";
      b.setAttribute("data-focus-id", "modal-btn-" + i);
      b.textContent = list[i].label;
      b.onclick = list[i].onClick || closeModal;
      modalActionsEl.appendChild(b);
    }
    modalOverlay.classList.remove("hidden");
    global.CsoroflixNav.setScope("#modalOverlay");
    global.CsoroflixNav.focusById("modal-btn-0");
  }

  function closeModal() {
    modalOverlay.classList.add("hidden");
    global.CsoroflixNav.setScope(null);
    if (!global.CsoroflixNav.popFocus()) {
      global.CsoroflixNav.ensureFocus();
    }
  }

  function hideSplashScreen() {
    var sp = document.getElementById("splashScreen");
    if (!sp || sp.classList.contains("splash-hidden")) return;
    sp.classList.add("splash-hidden");
    setTimeout(function () {
      if (sp) sp.style.display = "none";
    }, 320);
  }

  function getOrderedCategoryDefs(includeHidden) {
    var prof = global.CsoroflixStorage.getActiveProfile();
    var order = prof.categoryOrder || [];
    var isAndroid = !!(global.CSOROFLIX_IS_ANDROID || global.CsoroflixAndroid);
    var bySlug = {};
    var i;
    for (i = 0; i < ALL_CATEGORY_DEFS.length; i++) {
      if (isAndroid && ALL_CATEGORY_DEFS[i].slug === "kozvetlen-lejatszas") continue;
      bySlug[ALL_CATEGORY_DEFS[i].slug] = ALL_CATEGORY_DEFS[i];
    }
    var result = [];
    for (i = 0; i < order.length; i++) {
      if (bySlug[order[i]]) {
        result.push(bySlug[order[i]]);
        delete bySlug[order[i]];
      }
    }
    for (i = 0; i < ALL_CATEGORY_DEFS.length; i++) {
      var slug = ALL_CATEGORY_DEFS[i].slug;
      if (bySlug[slug]) result.push(bySlug[slug]);
    }
    if (includeHidden) return result;
    return result.filter(function (c) {
      return prof.hiddenCategories.indexOf(c.slug) === -1;
    });
  }

  function fallbackPosterSvg(title, movie) {
    var t = String(title || "CSOROFLIX").replace(/[&<>"]/g, "").slice(0, 22);
    var yr = (movie && movie.year) ? String(movie.year) : "";
    var gn = (movie && movie.genres && movie.genres[0]) ? String(movie.genres[0]).replace(/[&<>"]/g, "").slice(0, 18) : "Teljes film";
    return "data:image/svg+xml;utf8," + encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" width="342" height="513">' +
      '<rect width="100%" height="100%" fill="#0C111B"/>' +
      '<rect x="0" y="0" width="342" height="12" fill="#FFB800"/>' +
      '<rect x="14" y="26" width="314" height="468" rx="16" fill="#202B3D" stroke="#FFB800" stroke-width="3"/>' +
      '<text x="30" y="72" fill="#FFB800" font-family="sans-serif" font-size="20" font-weight="bold">CSOROFLIX</text>' +
      '<text x="171" y="245" fill="#ffffff" font-family="sans-serif" font-size="26" font-weight="bold" text-anchor="middle">' + t + '</text>' +
      '<text x="171" y="305" fill="#FFB800" font-family="sans-serif" font-size="22" font-weight="bold" text-anchor="middle">' + yr + '</text>' +
      '<text x="171" y="455" fill="#CBD5E1" font-family="sans-serif" font-size="20" text-anchor="middle">' + gn + '</text>' +
      '</svg>'
    );
  }

  function createMovieCard(movie, focusSuffix) {
    var btn = document.createElement("button");
    btn.className = "poster-card focusable";
    btn.setAttribute("data-focus-id", "card-" + (focusSuffix || movie.id));

    var imgWrap = document.createElement("div");
    imgWrap.className = "poster-img-wrap";

    var img = document.createElement("img");
    img.alt = movie.title || movie.hungarian_title || "";
    img.src = movie.poster_url || fallbackPosterSvg(img.alt, movie);
    img.onerror = function () {
      img.onerror = null;
      img.src = fallbackPosterSvg(img.alt, movie);
    };
    imgWrap.appendChild(img);

    var badges = document.createElement("div");
    badges.className = "poster-badges";
    var ratingHtml = movie.rating ? '<span class="card-badge">★ ' + movie.rating + '</span>' : '';
    var qualHtml = (movie.quality && movie.quality !== "ismeretlen") ? '<span class="card-badge">' + escapeHtml(movie.quality) + '</span>' : '';
    badges.innerHTML = ratingHtml + qualHtml;
    imgWrap.appendChild(badges);

    var body = document.createElement("div");
    body.className = "poster-body";
    body.innerHTML =
      '<div class="poster-title">' + escapeHtml(movie.title || movie.hungarian_title || "Cím nélkül") + '</div>' +
      '<div class="poster-sub">' + escapeHtml(movie.year || "-") + ' • ' + escapeHtml((movie.genres || [])[0] || "Film") + '</div>';

    btn.appendChild(imgWrap);
    btn.appendChild(body);

    btn.onclick = function () {
      openMovieDetail(movie.id, { movieFallback: movie });
    };
    return btn;
  }

  function setActiveSidebarNav(name) {
    var items = document.querySelectorAll("#sidebarNav .nav-item");
    for (var i = 0; i < items.length; i++) {
      if (items[i].getAttribute("data-nav") === name) items[i].classList.add("active");
      else items[i].classList.remove("active");
    }
  }

  function navigate(name, params, pushHistory) {
    if (pushHistory !== false && currentRoute) {
      viewStack.push({
        route: currentRoute,
        focusId: global.CsoroflixNav.getCurrentFocus() ? global.CsoroflixNav.getCurrentFocus().getAttribute("data-focus-id") : null
      });
    }
    currentRoute = { name: name, params: params || {} };
    genreRowQueue = [];
    setActiveSidebarNav(name);
    var stage = document.getElementById("mainStage");
    if (stage) stage.scrollTop = 0;
    renderCurrentRoute();
  }

  function returnToMainMenuFromPlayer() {
    viewStack = [];
    navigate("home", {}, false);
  }

  function goBack() {
    var sb = document.getElementById("sidebar");
    if (sb && sb.classList.contains("drawer-open")) {
      closeMobileDrawer();
      return;
    }
    if (!modalOverlay.classList.contains("hidden")) {
      closeModal();
      return;
    }
    if (global.CsoroflixPlayer.isOpen()) {
      if (global.CsoroflixPlayer.exitIframeInteractive && global.CsoroflixPlayer.exitIframeInteractive()) {
        return;
      }
      global.CsoroflixPlayer.close();
      if (currentRoute && currentRoute.name !== "home") {
        returnToMainMenuFromPlayer();
      }
      return;
    }
    if (viewStack.length > 0) {
      var prev = viewStack.pop();
      currentRoute = prev.route;
      setActiveSidebarNav(currentRoute.name);
      renderCurrentRoute(prev.focusId);
      return;
    }
    if (currentRoute.name !== "home") {
      navigate("home", {}, false);
      return;
    }
    confirmExit();
  }

  function confirmExit() {
    showModal("Kilépés", "<p>Biztosan ki szeretne lépni a CSOROFLIX alkalmazásból?</p>", [
      {
        label: "KILÉPÉS",
        primary: true,
        onClick: function () {
          closeModal();
          if (global.CsoroflixAndroid && global.CsoroflixAndroid.exitApp) {
            global.CsoroflixAndroid.exitApp();
          } else if (global.webOS && global.webOS.platformBack) {
            global.webOS.platformBack();
          } else if (global.PalmSystem && global.PalmSystem.platformBack) {
            global.PalmSystem.platformBack();
          } else {
            window.close();
          }
        }
      },
      { label: "MÉGSE", onClick: closeModal }
    ]);
  }

  function renderErrorCard(title, message, retryFn) {
    viewContainer.innerHTML =
      '<div class="error-banner">' +
        '<h1 class="page-title" style="color:#fff;">' + escapeHtml(title) + '</h1>' +
        '<p class="error-message-text" style="padding:0;border:0;background:transparent;">' + escapeHtml(message) + '</p>' +
        '<div style="display:flex;gap:16px;margin-top:24px;">' +
          '<button id="btnErrRetry" class="tv-btn tv-btn-primary focusable" data-focus-id="err-retry">ÚJRAPRÓBÁLKOZÁS</button>' +
          '<button id="btnErrBack" class="tv-btn focusable" data-focus-id="err-back">VISSZA</button>' +
        '</div>' +
      '</div>';
    document.getElementById("btnErrRetry").onclick = retryFn;
    document.getElementById("btnErrBack").onclick = goBack;
    global.CsoroflixNav.focusById("err-retry");
  }

  function promptPinAction(title, description, confirmLabel, allowSetIfDefault, onVerified) {
    showModal(
      title,
      '<p>' + escapeHtml(description) + '</p>' +
      '<input id="pinPromptInput" type="password" inputmode="numeric" maxlength="4" class="tv-input focusable" data-focus-id="modal-pin-inp" placeholder="4 jegyű PIN-kód">' +
      '<p id="pinPromptError" style="color:#fca5a5;margin-top:8px;display:none;"></p>',
      [
        {
          label: confirmLabel || "RENDBEN",
          primary: true,
          onClick: function () {
            var inp = document.getElementById("pinPromptInput");
            var errEl = document.getElementById("pinPromptError");
            var val = inp ? String(inp.value || "").replace(/^\s+|\s+$/g, "") : "";
            if (!/^\d{4}$/.test(val)) {
              if (errEl) {
                errEl.textContent = "Adjon meg pontosan 4 számjegyet!";
                errEl.style.display = "block";
              }
              return;
            }
            if (allowSetIfDefault && global.CsoroflixStorage.isDefaultPin && global.CsoroflixStorage.isDefaultPin()) {
              global.CsoroflixStorage.setPinCode(val);
              closeModal();
              onVerified(val);
              return;
            }
            if (global.CsoroflixStorage.verifyPin(val)) {
              closeModal();
              onVerified(val);
            } else if (errEl) {
              errEl.textContent = "Hibás PIN-kód!";
              errEl.style.display = "block";
              if (inp) inp.value = "";
            }
          }
        },
        { label: "MÉGSE", onClick: closeModal }
      ]
    );
    var pInp = document.getElementById("pinPromptInput");
    if (pInp) {
      pInp.onkeydown = function (ev) {
        if ((ev.keyCode || ev.which) === 13) {
          ev.preventDefault();
          var primaryBtn = modalOverlay.querySelector(".tv-btn-primary");
          if (primaryBtn) primaryBtn.click();
        }
      };
    }
    global.CsoroflixNav.focusById("modal-pin-inp");
  }

  function checkPinBeforeCategory(slug, onAllowed) {
    var prof = global.CsoroflixStorage.getActiveProfile();
    if (!prof.lockedCategories[slug] || unlockedCategoriesSession[slug]) {
      onAllowed();
      return;
    }
    promptPinAction(
      "PIN-kóddal zárolt kategória",
      "Adja meg a 4 számjegyű PIN-kódot a kategória feloldásához:",
      "FELOLDÁS",
      false,
      function () {
        unlockedCategoriesSession[slug] = true;
        onAllowed();
      }
    );
  }

  var activeHeroIdx = 0;
  var heroRotateTimer = null;

  function clearHeroRotateTimer() {
    if (heroRotateTimer) {
      clearInterval(heroRotateTimer);
      heroRotateTimer = null;
    }
  }

  function pickVariedHeroSlides(featuredItems, latestItems, popItems) {
    var combined = featuredItems.concat(popItems).concat(latestItems);
    var seen = {};
    var pool = [];
    for (var i = 0; i < combined.length; i++) {
      var item = combined[i];
      if (!item || !item.id || seen[item.id]) continue;
      seen[item.id] = true;
      pool.push(item);
    }
    var candidates = pool.slice(0, 40);
    for (var j = candidates.length - 1; j > 0; j--) {
      var k = Math.floor(Math.random() * (j + 1));
      var tmp = candidates[j];
      candidates[j] = candidates[k];
      candidates[k] = tmp;
    }
    var slides = candidates.slice(0, 5);
    var lastId = global.CsoroflixStorage.getLastHeroId ? global.CsoroflixStorage.getLastHeroId() : "";
    if (lastId && slides.length > 1 && slides[0].id === lastId) {
      var swap = slides[0];
      slides[0] = slides[1];
      slides[1] = swap;
    }
    return slides;
  }

  function renderHome(restoreFocusId) {
    global.CsoroflixSettings.applyVisualSettings();
    viewContainer.innerHTML = '<h1 class="page-title">Kezdőlap</h1><p class="info-text">Katalógus betöltése...</p>';

    global.CsoroflixCatalog.fetchEndpoint("featured.json", { allowDemoFallback: true }, function (fErr, featData, fMeta) {
      updateBadges(fMeta);
      if (fErr && !featData) {
        hideSplashScreen();
        renderErrorCard("Nem érhető el az online katalógus", fErr.message, function () { renderHome(); });
        return;
      }

      global.CsoroflixCatalog.fetchEndpoint("latest.json", { allowDemoFallback: true }, function (lErr, latestData) {
        global.CsoroflixCatalog.fetchEndpoint("popular.json", { allowDemoFallback: true }, function (pErr, popData) {
          global.CsoroflixCatalog.fetchEndpoint("genres.json", { allowDemoFallback: true }, function (gErr, genresData) {
            hideSplashScreen();
            var isAndroid = global.CsoroflixCatalog.isAndroidApp();
            var featuredItems = (featData && featData.items) ? featData.items.filter(global.CsoroflixStorage.passesProfileFilter) : [];
            var latestItems = (latestData && latestData.items) ? latestData.items.filter(global.CsoroflixStorage.passesProfileFilter) : [];
            var popItems = (popData && popData.items) ? popData.items.filter(global.CsoroflixStorage.passesProfileFilter) : [];
            var prof = global.CsoroflixStorage.getActiveProfile();
            var customs = global.CsoroflixStorage.getCustomMovies();
            if (isAndroid) {
              customs = customs.filter(function (m) { return !global.CsoroflixCatalog.isArchiveMovie(m); });
            }

            // Supplement latestItems if filtering Archive removed most top entries
            if (latestItems.length < 10) {
              var seenLatest = {};
              for (var li = 0; li < latestItems.length; li++) seenLatest[latestItems[li].id] = true;
              var sup = featuredItems.concat(popItems);
              for (var si = 0; si < sup.length && latestItems.length < 12; si++) {
                if (!seenLatest[sup[si].id]) {
                  seenLatest[sup[si].id] = true;
                  latestItems.push(sup[si]);
                }
              }
            }

            clearHeroRotateTimer();
            viewContainer.innerHTML = "";

            // Hero Banner + Multi-Featured Carousel (always varied on each launch / visit)
            var heroSlides = pickVariedHeroSlides(featuredItems, latestItems, popItems);
            if (heroSlides.length > 0) {
              activeHeroIdx = 0;
              var heroHost = document.createElement("div");
              heroHost.id = "heroHost";
              viewContainer.appendChild(heroHost);

              var paintHero = function (idx) {
                activeHeroIdx = idx;
                var hero = heroSlides[idx] || heroSlides[0];
                if (hero && hero.id && global.CsoroflixStorage.setLastHeroId) {
                  global.CsoroflixStorage.setLastHeroId(hero.id);
                }
                var metaText = escapeHtml((hero.genres || []).slice(0, 2).join(", ") || "Film") +
                  " • " + escapeHtml(hero.year || "-") +
                  " • ★ " + escapeHtml(hero.rating || "-") +
                  (hero.demo ? " • MINTA" : "");
                var dotsHtml = "";
                if (heroSlides.length > 1) {
                  dotsHtml = '<div class="hero-dots">';
                  for (var d = 0; d < heroSlides.length; d++) {
                    dotsHtml += '<button class="hero-dot focusable' + (d === idx ? ' active' : '') + '" data-hero-dot="' + d + '" data-focus-id="hero-dot-' + d + '" aria-label="Kiemelt film ' + (d + 1) + '"></button>';
                  }
                  dotsHtml += '</div>';
                }
                heroHost.innerHTML =
                  '<section class="hero-banner">' +
                    '<img class="hero-bg" src="' + escapeHtml(hero.backdrop_url || hero.poster_url || "") + '" alt="">' +
                    '<div class="hero-scrim">' +
                      '<h1 class="hero-title">' + escapeHtml(hero.title || hero.hungarian_title) + '</h1>' +
                      '<div class="hero-meta">' + metaText + '</div>' +
                      '<p class="hero-overview">' + escapeHtml(hero.overview || "Indítsa el a lejátszást vagy tekintse meg a film részletes adatlapját.") + '</p>' +
                      '<div class="hero-actions">' +
                        '<button id="heroPlayBtn" class="tv-btn tv-btn-primary focusable" data-focus-id="hero-play">&#9654; LEJÁTSZÁS</button>' +
                        '<button id="heroDetailBtn" class="tv-btn focusable" data-focus-id="hero-detail">&#9432; RÉSZLETEK</button>' +
                      '</div>' +
                    '</div>' +
                  '</section>' +
                  dotsHtml;

                document.getElementById("heroPlayBtn").onclick = function () {
                  openMovieDetail(hero.id, { autoPlay: true, movieFallback: hero });
                };
                document.getElementById("heroDetailBtn").onclick = function () {
                  openMovieDetail(hero.id, { movieFallback: hero });
                };
                var dotBtns = heroHost.querySelectorAll("[data-hero-dot]");
                for (var db = 0; db < dotBtns.length; db++) {
                  dotBtns[db].onclick = (function (targetIdx) {
                    return function () {
                      paintHero(targetIdx);
                      startHeroRotate();
                      global.CsoroflixNav.focusById("hero-dot-" + targetIdx);
                    };
                  })(parseInt(dotBtns[db].getAttribute("data-hero-dot"), 10));
                }
              };

              var startHeroRotate = function () {
                clearHeroRotateTimer();
                if (heroSlides.length <= 1) return;
                if (global.CsoroflixStorage.getSettings().energySave) return;
                heroRotateTimer = setInterval(function () {
                  if (currentRoute.name !== "home") {
                    clearHeroRotateTimer();
                    return;
                  }
                  if (global.CsoroflixPlayer && global.CsoroflixPlayer.isOpen()) return;
                  if (modalOverlay && !modalOverlay.classList.contains("hidden")) return;
                  var curFocus = global.CsoroflixNav.getCurrentFocus ? global.CsoroflixNav.getCurrentFocus() : null;
                  var fid = curFocus ? curFocus.getAttribute("data-focus-id") : "";
                  if (fid === "hero-play" || fid === "hero-detail" || (fid && fid.indexOf("hero-dot-") === 0)) {
                    return;
                  }
                  paintHero((activeHeroIdx + 1) % heroSlides.length);
                }, 10000);
              };

              paintHero(0);
              startHeroRotate();
            }

            // Custom added local links row if user added any
            if (customs.length > 0) {
              appendMovieRow("Saját hozzáadott filmjeim", "custom", customs, null);
            }

            var allPool = latestItems.concat(popItems).concat(featuredItems);
            var uniqueMap = {};
            var dedupPool = [];
            for (var i = 0; i < allPool.length; i++) {
              if (!uniqueMap[allPool[i].id]) {
                uniqueMap[allPool[i].id] = allPool[i];
                dedupPool.push(allPool[i]);
              }
            }

            var cats = getOrderedCategoryDefs(false);
            for (var c = 0; c < cats.length; c++) {
              var cat = cats[c];
              if (prof.lockedCategories[cat.slug] && !unlockedCategoriesSession[cat.slug]) {
                appendLockedCategoryRow(cat);
                continue;
              }
              if (cat.slug === "kiemelt") {
                appendMovieRow(cat.name, cat.slug, featuredItems.slice(0, 16), null);
              } else if (cat.slug === "folytasd") {
                var histItems = prof.history;
                if (isAndroid) histItems = histItems.filter(function (m) { return !global.CsoroflixCatalog.isArchiveMovie(m); });
                if (histItems.length > 0) appendMovieRow(cat.name, cat.slug, histItems.slice(0, 16), null);
              } else if (cat.slug === "ujonnan") {
                appendMovieRow(cat.name, cat.slug, latestItems.slice(0, 16), null);
              } else if (cat.slug === "nepszeru") {
                appendMovieRow(cat.name, cat.slug, popItems.slice(0, 16), null);
              } else if (cat.slug === "ajanlott") {
                var recs = global.CsoroflixRecommendations.rankForUser(dedupPool, 16);
                appendMovieRow(cat.name, cat.slug, recs, null);
              } else if (cat.slug === "kedvencek") {
                var favs = dedupPool.filter(function (m) { return prof.favorites.indexOf(m.id) !== -1; });
                if (favs.length > 0) appendMovieRow(cat.name, cat.slug, favs, null);
              } else if (cat.slug === "megnezendo") {
                var wls = dedupPool.filter(function (m) { return prof.watchLater.indexOf(m.id) !== -1; });
                if (wls.length > 0) appendMovieRow(cat.name, cat.slug, wls, null);
              } else {
                appendLazyGenreRow(cat, genresData);
              }
            }

            if (restoreFocusId && global.CsoroflixNav.focusById(restoreFocusId)) return;
            if (!global.CsoroflixNav.focusById("hero-play")) global.CsoroflixNav.ensureFocus();
          });
        });
      });
    });
  }

  function appendLockedCategoryRow(cat) {
    var sec = document.createElement("section");
    sec.className = "category-row";
    sec.innerHTML =
      '<div class="row-header">' +
        '<h2 class="category-title">' + escapeHtml(cat.name) + ' (PIN-zárolt)</h2>' +
        '<button class="tv-btn focusable" data-focus-id="unlock-' + cat.slug + '">Feloldás PIN-kóddal</button>' +
      '</div>';
    sec.querySelector("button").onclick = function () {
      checkPinBeforeCategory(cat.slug, function () { renderHome("unlock-" + cat.slug); });
    };
    viewContainer.appendChild(sec);
  }

  function appendMovieRow(title, slug, items, totalCount) {
    if (!items || !items.length) return;
    var sec = document.createElement("section");
    sec.className = "category-row";
    var hdr = document.createElement("div");
    hdr.className = "row-header";
    hdr.innerHTML = '<h2 class="category-title">' + escapeHtml(title) + (totalCount ? ' (' + totalCount + ')' : '') + '</h2>';
    if (slug !== "custom") {
      var moreBtn = document.createElement("button");
      moreBtn.className = "tv-btn focusable";
      moreBtn.setAttribute("data-focus-id", "more-" + slug);
      moreBtn.textContent = "Mind mutatása";
      moreBtn.onclick = function () {
        if (slug === "ujonnan") navigate("latest");
        else if (slug === "nepszeru") navigate("popular");
        else if (slug === "kedvencek") navigate("favorites");
        else if (slug === "megnezendo") navigate("watchlater");
        else if (slug === "folytasd") navigate("history");
        else if (slug === "kiemelt" || slug === "ajanlott") navigate("all");
        else navigate("genre", { slug: slug, name: title, page: 1 });
      };
      hdr.appendChild(moreBtn);
    }
    sec.appendChild(hdr);

    var track = document.createElement("div");
    track.className = "row-track";
    var limit = Math.min(items.length, 16);
    var preload = [];
    for (var i = 0; i < limit; i++) {
      track.appendChild(createMovieCard(items[i], slug + "-" + i));
      if (items[i].poster_url) preload.push(items[i].poster_url);
    }
    global.CsoroflixCatalog.preloadImages(preload);
    sec.appendChild(track);
    viewContainer.appendChild(sec);
  }

  var genreRowQueue = [];
  var genreRowsInFlight = 0;

  function pumpGenreRowQueue() {
    if (global.CsoroflixPlayer.isOpen()) return;
    while (genreRowsInFlight < 3 && genreRowQueue.length > 0) {
      var task = genreRowQueue.shift();
      genreRowsInFlight++;
      (function (t) {
        global.CsoroflixCatalog.fetchEndpoint("genres/" + t.cat.slug + "/page-001.json", { allowDemoFallback: true }, function (err, pageData) {
          genreRowsInFlight--;
          pumpGenreRowQueue();
          if (!document.body.contains(t.placeholder)) return;
          if (err || !pageData || !pageData.items) {
            if (t.placeholder.parentNode) t.placeholder.parentNode.removeChild(t.placeholder);
            return;
          }
          var filtered = pageData.items.filter(global.CsoroflixStorage.passesProfileFilter);
          if (!filtered.length) {
            if (t.placeholder.parentNode) t.placeholder.parentNode.removeChild(t.placeholder);
            return;
          }
          var hdr = t.placeholder.querySelector(".row-header");
          var moreBtn = document.createElement("button");
          moreBtn.className = "tv-btn focusable";
          moreBtn.setAttribute("data-focus-id", "more-" + t.cat.slug);
          moreBtn.textContent = "Mind (" + t.count + ")";
          moreBtn.onclick = function () { navigate("genre", { slug: t.cat.slug, name: t.cat.name, page: 1 }); };
          hdr.appendChild(moreBtn);

          var track = t.placeholder.querySelector(".row-track");
          for (var j = 0; j < filtered.length && j < 10; j++) {
            track.appendChild(createMovieCard(filtered[j], t.cat.slug + "-" + j));
          }
        });
      })(task);
    }
  }

  function appendLazyGenreRow(cat, genresData) {
    var count = 0;
    if (genresData && genresData.categories) {
      for (var i = 0; i < genresData.categories.length; i++) {
        if (genresData.categories[i].slug === cat.slug) {
          count = genresData.categories[i].count || 0;
          break;
        }
      }
    }
    if (!count) return;
    var placeholder = document.createElement("section");
    placeholder.className = "category-row";
    placeholder.innerHTML = '<div class="row-header"><h2 class="category-title">' + escapeHtml(cat.name) + ' (' + count + ')</h2></div><div class="row-track"></div>';
    viewContainer.appendChild(placeholder);

    genreRowQueue.push({ cat: cat, count: count, placeholder: placeholder });
    pumpGenreRowQueue();
  }

  function renderPaginatedGrid(title, endpoint, page, navRouteName, navParams) {
    viewContainer.innerHTML = '<h1 class="page-title">' + escapeHtml(title) + '</h1><p class="info-text">Betöltés...</p>';
    global.CsoroflixCatalog.fetchEndpoint(endpoint, { allowDemoFallback: true }, function (err, data, meta) {
      updateBadges(meta);
      if (err || !data) {
        renderErrorCard("Hiba a lista betöltésekor", err ? err.message : "Ismeretlen hiba", function () {
          renderPaginatedGrid(title, endpoint, page, navRouteName, navParams);
        });
        return;
      }
      var items = (data.items || []).filter(global.CsoroflixStorage.passesProfileFilter);
      var totalPages = data.total_pages || 1;
      var curPage = data.page || page || 1;

      viewContainer.innerHTML =
        '<h1 class="page-title">' + escapeHtml(title) + '</h1>' +
        '<div id="gridBox" class="movies-grid"></div>' +
        '<div id="pagBar" class="pagination-bar"></div>';

      var grid = document.getElementById("gridBox");
      if (!items.length) {
        grid.innerHTML = '<p class="info-text">Ebben a kategóriában jelenleg nincs megjeleníthető film az aktuális profilszűrőkkel.</p>';
      } else {
        for (var i = 0; i < items.length; i++) {
          grid.appendChild(createMovieCard(items[i], "grid-" + i));
        }
      }

      if (totalPages > 1) {
        var bar = document.getElementById("pagBar");
        bar.innerHTML =
          '<button id="btnPrevPage" class="tv-btn focusable" data-focus-id="pg-prev"' + (curPage <= 1 ? ' disabled' : '') + '>Előző oldal</button>' +
          '<span class="info-text">Oldal: ' + curPage + ' / ' + totalPages + '</span>' +
          '<button id="btnNextPage" class="tv-btn focusable" data-focus-id="pg-next"' + (curPage >= totalPages ? ' disabled' : '') + '>Következő oldal</button>';
        if (curPage > 1) {
          document.getElementById("btnPrevPage").onclick = function () {
            var np = {};
            for (var k in navParams) np[k] = navParams[k];
            np.page = curPage - 1;
            navigate(navRouteName, np, false);
          };
        }
        if (curPage < totalPages) {
          document.getElementById("btnNextPage").onclick = function () {
            var np = {};
            for (var k in navParams) np[k] = navParams[k];
            np.page = curPage + 1;
            navigate(navRouteName, np, false);
          };
        }
      }
      global.CsoroflixNav.ensureFocus();
    });
  }

  function renderGenresHub() {
    viewContainer.innerHTML = '<h1 class="page-title">Műfajok és gyűjtemények</h1><p class="info-text">Betöltés...</p>';
    global.CsoroflixCatalog.fetchEndpoint("genres.json", { allowDemoFallback: true }, function (err, data) {
      if (err || !data) {
        renderErrorCard("Műfajok betöltése sikertelen", err ? err.message : "Hiba", renderGenresHub);
        return;
      }
      var list = data.categories || [];
      viewContainer.innerHTML = '<h1 class="page-title">Műfajok és gyűjtemények</h1><div id="genresBtnGrid" class="genres-btn-grid"></div>';
      var grid = document.getElementById("genresBtnGrid");
      for (var i = 0; i < list.length; i++) {
        var c = list[i];
        var b = document.createElement("button");
        b.className = "tv-btn genre-hub-btn focusable";
        b.setAttribute("data-focus-id", "gbtn-" + c.slug);
        b.innerHTML = '<span class="genre-hub-name">' + escapeHtml(c.name) + '</span>' +
          '<span class="genre-hub-count">' + escapeHtml(String(c.count != null ? c.count : 0)) + ' db</span>';
        b.onclick = (function (cat) {
          return function () {
            checkPinBeforeCategory(cat.slug, function () {
              navigate("genre", { slug: cat.slug, name: cat.name, page: 1 });
            });
          };
        })(c);
        grid.appendChild(b);
      }
      global.CsoroflixNav.ensureFocus();
    });
  }

  function renderLocalCollection(title, ids, isHistory) {
    var prof = global.CsoroflixStorage.getActiveProfile();
    if (isHistory) {
      viewContainer.innerHTML = '<h1 class="page-title">' + escapeHtml(title) + '</h1><div id="localGrid" class="movies-grid"></div>';
      var g = document.getElementById("localGrid");
      var histList = prof.history || [];
      if (global.CsoroflixCatalog.isAndroidApp()) {
        histList = histList.filter(function (m) { return !global.CsoroflixCatalog.isArchiveMovie(m); });
      }
      if (!histList.length) {
        g.innerHTML = '<p class="info-text">Még nincs filmnézési előzmény ezen a profilon.</p>';
        return;
      }
      for (var i = 0; i < histList.length; i++) {
        g.appendChild(createMovieCard(histList[i], "hist-" + i));
      }
      global.CsoroflixNav.ensureFocus();
      return;
    }

    viewContainer.innerHTML = '<h1 class="page-title">' + escapeHtml(title) + '</h1><div id="localGrid" class="movies-grid"></div>';
    var grid = document.getElementById("localGrid");
    if (!ids.length) {
      grid.innerHTML = '<p class="info-text">Ez a lista jelenleg üres. A filmadatlapon adhat hozzá filmeket.</p>';
      return;
    }
    var loaded = 0;
    for (var j = 0; j < ids.length && j < 30; j++) {
      (function (id, idx) {
        global.CsoroflixCatalog.fetchEndpoint("movies/" + id + ".json", { allowDemoFallback: true }, function (err, movie) {
          if (!err && movie) {
            grid.appendChild(createMovieCard({
              id: movie.id,
              title: movie.hungarian_title || movie.title,
              year: movie.year,
              genres: movie.genres,
              rating: movie.rating,
              quality: movie.best_quality,
              poster_url: movie.poster_url
            }, "loc-" + idx));
            if (loaded === 0) global.CsoroflixNav.ensureFocus();
            loaded++;
          }
        });
      })(ids[j], j);
    }
  }

  function openMovieDetail(movieId, opts) {
    opts = opts || {};
    navigate("detail", {
      movieId: movieId,
      autoPlay: !!opts.autoPlay,
      randomMode: opts.randomMode || null,
      movieFallback: opts.movieFallback || null,
      liveStartSec: opts.liveStartSec || 0,
      liveChannel: opts.liveChannel || ""
    });
  }

  function formatDoctorBadge(docStatus) {
    if (docStatus === "tv_compatible") return "🔵 TV-kompatibilis";
    if (docStatus === "verified") return "🟢 Ellenőrzött, működő";
    if (docStatus === "uncertain") return "🟡 Bizonytalan";
    if (docStatus === "unavailable") return "🔴 Nem elérhető";
    return "⚪ Ellenőrzés alatt";
  }

  function renderMovieDetail(params) {
    viewContainer.innerHTML = '<h1 class="page-title">Filmadatlap betöltése...</h1>';
    global.CsoroflixCatalog.fetchEndpoint("movies/" + params.movieId + ".json", { allowDemoFallback: true }, function (err, movie) {
      if (err || !movie) {
        renderErrorCard("A filmadatlap nem tölthető be", err ? err.message : "Hiányzó filmadat", function () {
          renderMovieDetail(params);
        });
        return;
      }

      var sources = movie.sources || [];
      var selectedSourceIdx = 0;
      var resumeSec = global.CsoroflixStorage.getPlaybackPosition(movie.id);
      var isFav = global.CsoroflixStorage.isFavorite(movie.id);
      var isWl = global.CsoroflixStorage.isWatchLater(movie.id);

      var sourcePills = "";
      var profReps = (global.CsoroflixStorage.getActiveProfile().reportedErrors || []);
      for (var i = 0; i < sources.length; i++) {
        var docStat = sources[i].doctor_status || (sources[i].tv_compatible ? "tv_compatible" : (sources[i].status === "unavailable" ? "unavailable" : "verified"));
        for (var reIdx = 0; reIdx < profReps.length; reIdx++) {
          if (profReps[reIdx].movieId === movie.id && (!sources[i].vcode || profReps[reIdx].vcode === sources[i].vcode)) {
            docStat = "uncertain";
            break;
          }
        }
        sourcePills += '<span class="pill">' + (i + 1) + '. ' + escapeHtml(sources[i].quality || "ismeretlen") + ' • ' + escapeHtml(sources[i].language || "ismeretlen") +
          (sources[i].subtitles && sources[i].subtitles !== "nincs" ? " • Felirat: " + escapeHtml(sources[i].subtitles) : "") +
          ' • ' + formatDoctorBadge(docStat) + '</span>';
      }

      var buttonsHtml = "";
      if (resumeSec > 10) {
        var mins = Math.floor(resumeSec / 60);
        buttonsHtml += '<button id="btnDetResume" class="tv-btn tv-btn-primary focusable" data-focus-id="det-resume">FOLYTATÁS (' + mins + ' perctől)</button>';
        buttonsHtml += '<button id="btnDetRestart" class="tv-btn focusable" data-focus-id="det-restart">ÚJRAKEZDÉS</button>';
      } else {
        buttonsHtml += '<button id="btnDetPlay" class="tv-btn tv-btn-primary focusable" data-focus-id="det-play">LEJÁTSZÁS</button>';
      }
      buttonsHtml +=
        '<button id="btnDetFav" class="tv-btn focusable" data-focus-id="det-fav">' + (isFav ? "ELTÁVOLÍTÁS A KEDVENCEKBŐL" : "HOZZÁADÁS A KEDVENCEKHEZ") + '</button>' +
        '<button id="btnDetWl" class="tv-btn focusable" data-focus-id="det-wl">' + (isWl ? "ELTÁVOLÍTÁS A LISTÁBÓL" : "MEGNÉZEM KÉSŐBB") + '</button>' +
        '<button id="btnDetAlt" class="tv-btn focusable" data-focus-id="det-alt">MÁS ELÉRHETŐ VÁLTOZAT (' + sources.length + ')</button>' +
        '<button id="btnDetReport" class="tv-btn focusable" data-focus-id="det-report">HIBA JELENTÉSE</button>';

      if (params.randomMode) {
        buttonsHtml += '<button id="btnDetAnother" class="tv-btn tv-btn-accent focusable" data-focus-id="det-another">MUTASS MÁSIKAT</button>';
      }
      buttonsHtml += '<button id="btnDetBack" class="tv-btn focusable" data-focus-id="det-back">VISSZA</button>';

      viewContainer.innerHTML =
        '<section class="detail-screen">' +
          '<img class="detail-backdrop" src="' + escapeHtml(movie.backdrop_url || movie.poster_large_url || movie.poster_url || "") + '" alt="">' +
          '<div class="detail-scrim">' +
            '<div class="detail-top">' +
              '<img class="detail-poster" src="' + escapeHtml(movie.poster_large_url || movie.poster_url || fallbackPosterSvg(movie.hungarian_title, movie)) + '" alt="">' +
              '<div>' +
                '<h1 class="detail-title">' + escapeHtml(movie.hungarian_title || movie.title) + '</h1>' +
                '<div class="detail-orig">' + escapeHtml(movie.original_title || "") + (movie.demo ? " • [MINTAADATBÁZIS]" : "") + '</div>' +
                '<div class="detail-meta-row">' +
                  '<span class="pill">' + escapeHtml(movie.year || "-") + '</span>' +
                  '<span class="pill">' + (movie.runtime ? movie.runtime + " perc" : "Ismeretlen hossz") + '</span>' +
                  '<span class="pill">★ ' + escapeHtml(movie.rating || "-") + '</span>' +
                  '<span class="pill">Korhatár: ' + escapeHtml(movie.certification || "KN") + '</span>' +
                  '<span class="pill">' + escapeHtml((movie.genres || []).join(", ") || "Film") + '</span>' +
                '</div>' +
                '<p class="detail-overview">' + escapeHtml(movie.overview || "") + '</p>' +
                '<p class="info-text">Rendező: <strong>' + escapeHtml(movie.director || "Ismeretlen") + '</strong> • Szereplők: ' + escapeHtml((movie.cast || []).join(", ") || "Ismeretlen") + '</p>' +
                '<div class="detail-meta-row" style="margin-top:12px;">' + sourcePills + '</div>' +
              '</div>' +
            '</div>' +
            '<div class="detail-actions">' + buttonsHtml + '</div>' +
            '<p class="info-text" style="font-size:22px;">Forrásmegjelölés: Ez a termék a TMDB API-t használja, de a TMDB nem támogatja és nem tanúsítja. Videóforrás: Videa.hu.</p>' +
            '<div id="similarSection" style="margin-top:26px;"></div>' +
          '</div>' +
        '</section>';

      function startPlayback(sec) {
        trackAnalyticsEvent("play", { movieId: movie.id || "", movieTitle: movie.hungarian_title || movie.title || "" });
        global.CsoroflixPlayer.open(movie, selectedSourceIdx, sec, returnToMainMenuFromPlayer);
      }

      if (document.getElementById("btnDetPlay")) {
        document.getElementById("btnDetPlay").onclick = function () { startPlayback(0); };
      }
      if (document.getElementById("btnDetResume")) {
        document.getElementById("btnDetResume").onclick = function () { startPlayback(resumeSec); };
      }
      if (document.getElementById("btnDetRestart")) {
        document.getElementById("btnDetRestart").onclick = function () { startPlayback(0); };
      }

      document.getElementById("btnDetFav").onclick = function () {
        global.CsoroflixStorage.toggleFavorite(movie.id);
        renderMovieDetail(params);
        global.CsoroflixNav.focusById("det-fav");
      };
      document.getElementById("btnDetWl").onclick = function () {
        global.CsoroflixStorage.toggleWatchLater(movie.id);
        renderMovieDetail(params);
        global.CsoroflixNav.focusById("det-wl");
      };
      document.getElementById("btnDetAlt").onclick = function () {
        if (sources.length <= 1) {
          showModal("Videóváltozatok", "<p>Ehhez a filmhez jelenleg 1 elérhető Videa-változat szerepel az adatbázisban.</p>");
          return;
        }
        var html = '<div style="display:flex;flex-direction:column;gap:12px;">';
        for (var s = 0; s < sources.length; s++) {
          html += '<button class="tv-btn focusable" data-pick-src="' + s + '" data-focus-id="pick-src-' + s + '">' +
            (s + 1) + '. ' + escapeHtml(sources[s].label || sources[s].quality) + ' (' + escapeHtml(sources[s].language) + ')</button>';
        }
        html += '</div>';
        showModal("Válasszon videóváltozatot", html, [{ label: "MÉGSE", onClick: closeModal }]);
        var picks = modalBodyEl.querySelectorAll("[data-pick-src]");
        for (var p = 0; p < picks.length; p++) {
          picks[p].onclick = (function (btn) {
            return function () {
              selectedSourceIdx = parseInt(btn.getAttribute("data-pick-src"), 10);
              closeModal();
              startPlayback(0);
            };
          })(picks[p]);
        }
        global.CsoroflixNav.focusById("pick-src-0");
      };
      document.getElementById("btnDetReport").onclick = function () {
        var curSrc = sources[selectedSourceIdx] || {};
        var vc = curSrc.vcode || curSrc.provider_id || "";
        global.CsoroflixStorage.reportBrokenSource(movie.id, vc, "Felhasználói hibajelentés");
        var repBtns = [];
        if (sources.length > 1) {
          repBtns.push({
            label: "MÁS FORRÁS INDÍTÁSA",
            primary: true,
            onClick: function () {
              closeModal();
              selectedSourceIdx = (selectedSourceIdx + 1) % sources.length;
              startPlayback(0);
            }
          });
        }
        repBtns.push({
          label: "RENDBEN",
          primary: sources.length <= 1,
          onClick: function () { closeModal(); renderMovieDetail(params); }
        });
        showModal(
          "Hibajelentés rögzítve (CSOROFLIX Doctor)",
          "<p>A forrás helyben <strong>🟡 Bizonytalan</strong> jelölést kapott, és bekerült a javítási sorba.</p>",
          repBtns
        );
      };
      if (document.getElementById("btnDetAnother")) {
        document.getElementById("btnDetAnother").onclick = function () {
          pickRandomMovie(params.randomMode);
        };
      }
      document.getElementById("btnDetBack").onclick = goBack;

      var sim = movie.similar_movies || [];
      if (sim.length > 0) {
        var simSec = document.getElementById("similarSection");
        simSec.innerHTML = '<h2 class="category-title">Hasonló filmek</h2><div id="simTrack" class="row-track"></div>';
        var track = document.getElementById("simTrack");
        for (var j = 0; j < sim.length; j++) {
          track.appendChild(createMovieCard(sim[j], "sim-" + j));
        }
      }

      if (params.autoPlay) {
        startPlayback(params.liveStartSec > 10 ? params.liveStartSec : (resumeSec > 10 ? resumeSec : 0));
      } else {
        global.CsoroflixNav.focusById(resumeSec > 10 ? "det-resume" : "det-play");
      }
    });
  }

  function pickRandomMovie(mode) {
    var prof = global.CsoroflixStorage.getActiveProfile();
    var targetEndpoint = "genres/all/page-001.json";
    if (mode === "horror") targetEndpoint = "genres/horror/page-001.json";
    else if (mode === "scifi") targetEndpoint = "genres/scifi/page-001.json";
    else if (mode === "akcio") targetEndpoint = "genres/akcio/page-001.json";
    else if (mode === "klasszikus") targetEndpoint = "genres/klasszikus-filmek/page-001.json";

    global.CsoroflixCatalog.fetchEndpoint(targetEndpoint, { allowDemoFallback: true }, function (err, data) {
      if (err || !data || !data.items) {
        showModal("Nincs találat", "<p>Nem sikerült véletlenszerű filmet választani.</p>");
        return;
      }
      var pool = data.items.filter(global.CsoroflixStorage.passesProfileFilter);
      if (mode === "favorites") {
        pool = pool.filter(function (m) { return prof.favorites.indexOf(m.id) !== -1; });
      } else if (mode === "unwatched") {
        pool = pool.filter(function (m) { return !global.CsoroflixStorage.isWatched(m.id); });
      }
      if (!pool.length) {
        showModal("Üres választék", "<p>Ebben a szűrési módban jelenleg nincs választható film.</p>");
        return;
      }
      var picked = pool[Math.floor(Math.random() * pool.length)];
      navigate("detail", { movieId: picked.id, randomMode: mode, movieFallback: picked }, false);
    });
  }

  function renderRandomView() {
    var modes = [
      { id: "any", label: "Véletlenszerű film" },
      { id: "horror", label: "Véletlenszerű horror" },
      { id: "scifi", label: "Véletlenszerű sci-fi" },
      { id: "akcio", label: "Véletlenszerű akciófilm" },
      { id: "klasszikus", label: "Véletlenszerű klasszikus" },
      { id: "favorites", label: "Véletlenszerű film a kedvenceim közül" },
      { id: "unwatched", label: "Véletlenszerű, még nem látott film" }
    ];
    var html = '<h1 class="page-title">Véletlenszerű filmválasztó</h1><p class="info-text" style="margin-bottom:24px;">Válasszon hangulatot, és a rendszer teljes képernyős adatlapon ajánl egy filmet:</p><div class="movies-grid">';
    for (var i = 0; i < modes.length; i++) {
      html += '<button class="tv-btn tv-btn-primary focusable" style="min-width:440px;" data-rnd-mode="' + modes[i].id + '" data-focus-id="rnd-' + i + '">' + modes[i].label + '</button>';
    }
    html += '</div>';
    viewContainer.innerHTML = html;
    var btns = viewContainer.querySelectorAll("[data-rnd-mode]");
    for (var b = 0; b < btns.length; b++) {
      btns[b].onclick = (function (btn) {
        return function () { pickRandomMovie(btn.getAttribute("data-rnd-mode")); };
      })(btns[b]);
    }
    global.CsoroflixNav.focusById("rnd-0");
  }

  function extractVideaCode(input) {
    var val = String(input || "").replace(/^\s+|\s+$/g, "");
    if (/^[A-Za-z0-9]{16}$/.test(val)) return val;
    var m = val.match(/(?:[?&]v=|\/player\/v\/|-)([A-Za-z0-9]{16})(?:[\/?#&]|$)/);
    return m ? m[1] : null;
  }

  function extractYoutubeId(input) {
    var val = String(input || "").replace(/^\s+|\s+$/g, "");
    var m = val.match(/(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|embed\/|v\/|shorts\/)|youtu\.be\/)([A-Za-z0-9_-]{11})/i);
    if (m) return m[1];
    if (/^[A-Za-z0-9_-]{11}$/.test(val)) return val;
    return null;
  }

  function extractArchiveId(input) {
    var m = String(input || "").match(/archive\.org\/(?:details|download)\/([A-Za-z0-9._-]+)/i);
    return m ? m[1] : null;
  }

  function isDirectMediaUrl(input) {
    return /^https?:\/\/.+\.(mp4|webm|m3u8)(\?|#|$)/i.test(String(input || "").replace(/^\s+|\s+$/g, ""));
  }

  function resolveArchiveAndSave(archiveId, userTitle, userYear) {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "https://archive.org/metadata/" + encodeURIComponent(archiveId), true);
    xhr.timeout = 10000;
    xhr.onreadystatechange = function () {
      if (xhr.readyState !== 4) return;
      if (xhr.status < 200 || xhr.status >= 300) {
        showModal("Internet Archive hiba", "<p>Nem sikerült lekérni az Internet Archive film adatait (HTTP " + xhr.status + ").</p>");
        return;
      }
      try {
        var data = JSON.parse(xhr.responseText);
        var files = data.files || [];
        var best = null;
        for (var i = 0; i < files.length; i++) {
          var f = files[i];
          if (f.name && /\.mp4$/i.test(f.name) && !/sample|trailer/i.test(f.name)) {
            if (!best || Number(f.height || 0) > Number(best.height || 0)) best = f;
          }
        }
        if (!best) {
          showModal("Nincs MP4 fájl", "<p>Ehhez az Internet Archive tételhez nem található közvetlenül lejátszható MP4 videófájl.</p>");
          return;
        }
        var meta = data.metadata || {};
        var rawTitle = userTitle || (Array.isArray(meta.title) ? meta.title[0] : meta.title) || archiveId;
        var yMatch = String(meta.year || meta.date || "").match(/(19\d{2}|20\d{2})/);
        var yr = !isNaN(userYear) ? userYear : (yMatch ? parseInt(yMatch[1], 10) : null);
        var mp4Url = "https://archive.org/download/" + encodeURIComponent(archiveId) + "/" + encodeURIComponent(best.name);
        var thumb = "https://archive.org/services/img/" + encodeURIComponent(archiveId);
        var movieObj = {
          id: "local-arc-" + archiveId.slice(0, 24),
          tmdb_id: null,
          hungarian_title: rawTitle,
          original_title: rawTitle,
          year: yr,
          genres: ["Közvetlen MP4", "Internet Archive"],
          categories: ["kozvetlen-lejatszas"],
          overview: "Közvetlenül lejátszható MP4 film az Internet Archive gyűjteményéből.",
          runtime: Math.round(Number(best.length || 0) / 60),
          rating: 0,
          certification: "KN",
          director: "Internet Archive",
          cast: [],
          poster_url: thumb,
          poster_large_url: thumb,
          backdrop_url: thumb,
          sources: [{
            vcode: "",
            provider: "archive",
            stream_type: "video",
            label: "Közvetlen MP4 (Internet Archive)",
            watch_url: "https://archive.org/details/" + encodeURIComponent(archiveId),
            embed_url: mp4Url,
            language: "eredeti",
            subtitles: "nincs",
            quality: Number(best.height || 0) >= 700 ? "720p" : "480p",
            status: "available"
          }],
          available_languages: ["eredeti"],
          subtitles: ["nincs"],
          best_quality: Number(best.height || 0) >= 700 ? "720p" : "480p",
          similar_movies: []
        };
        global.CsoroflixStorage.addCustomMovie(movieObj);
        showModal("MP4 film hozzáadva", "<p>Az Internet Archive MP4 film bekerült a listába és teljes képernyőn lejátszható a TV-n.</p>", [
          { label: "LEJÁTSZÁS TELJES KÉPERNYŐN", primary: true, onClick: function () { closeModal(); openMovieDetail(movieObj.id, { autoPlay: true }); } },
          { label: "FILMADATLAP", onClick: function () { closeModal(); openMovieDetail(movieObj.id); } }
        ]);
      } catch (e) {
        showModal("Feldolgozási hiba", "<p>Hibás JSON válasz érkezett az Internet Archive szerverétől.</p>");
      }
    };
    xhr.send(null);
  }

  function renderAddMovieView(params) {
    params = params || {};
    var isAndroid = global.CsoroflixCatalog.isAndroidApp();
    var titleText = isAndroid
      ? "Film hozzáadása (Videa / Indavideo / YouTube / MP4)"
      : "Film hozzáadása (MP4 / NAS / YouTube / Videa)";
    var helpText = isAndroid
      ? 'Illesszen be <strong>Videa.hu</strong> linket/kódot, <strong>YouTube</strong> videólinket vagy közvetlen <strong>.mp4 / .m3u8</strong> linket (pl. saját NAS, Jellyfin stream).'
      : 'Illesszen be közvetlen <strong>.mp4 / .m3u8</strong> linket, <strong>YouTube</strong> videólinket, <strong>Internet Archive</strong> oldalt vagy <strong>Videa.hu</strong> linket.';
    var placeholderText = isAndroid
      ? "Videa / YouTube link vagy közvetlen .mp4 / .m3u8 URL"
      : "https://...mp4 / .m3u8 / YouTube / Archive / Videa link";

    viewContainer.innerHTML =
      '<h1 class="page-title">' + titleText + '</h1>' +
      '<div class="panel-box">' +
        '<p class="info-text" style="margin-bottom:14px;">' + helpText + '</p>' +
        '<input id="addVideaUrl" type="text" class="tv-input focusable" placeholder="' + placeholderText + '" data-focus-id="add-url">' +
        '<input id="addMovieTitle" type="text" class="tv-input focusable" placeholder="Film címe (pl. Saját filmem)" data-focus-id="add-title">' +
        '<div style="display:flex;gap:14px;flex-wrap:wrap;">' +
          '<input id="addMovieYear" type="text" class="tv-input focusable" style="max-width:260px;" placeholder="Év (pl. 2024)" data-focus-id="add-year">' +
          '<button id="btnSaveCustomMovie" class="tv-btn tv-btn-primary focusable" data-focus-id="add-save">HOZZÁADÁS SAJÁT LISTÁHOZ</button>' +
          (isAndroid ? '' : '<button id="btnFillArchiveDemo" class="tv-btn focusable" data-focus-id="add-arc-demo">Minta Internet Archive MP4 betöltése</button>') +
        '</div>' +
      '</div>';

    if (params.prefillUrl) {
      var uInp = document.getElementById("addVideaUrl");
      if (uInp) uInp.value = params.prefillUrl;
    }
    if (params.prefillTitle) {
      var tInp = document.getElementById("addMovieTitle");
      if (tInp) tInp.value = params.prefillTitle;
    }

    var arcDemoBtn = document.getElementById("btnFillArchiveDemo");
    if (arcDemoBtn) {
      arcDemoBtn.onclick = function () {
        document.getElementById("addVideaUrl").value = "https://archive.org/details/house_on_haunted_hill_ipod";
        document.getElementById("addMovieTitle").value = "House on Haunted Hill (Közvetlen MP4)";
        document.getElementById("addMovieYear").value = "1959";
        global.CsoroflixNav.focusById("add-save");
      };
    }

    document.getElementById("btnSaveCustomMovie").onclick = function () {
      var rawUrl = (document.getElementById("addVideaUrl").value || "").replace(/^\s+|\s+$/g, "");
      var title = (document.getElementById("addMovieTitle").value || "").replace(/^\s+|\s+$/g, "");
      var yearRaw = parseInt(document.getElementById("addMovieYear").value, 10);

      if (isAndroid && extractArchiveId(rawUrl)) {
        showModal("Nem támogatott forrás", "<p>Az Internet Archive forrás az Android verzióban ki lett kapcsolva. Adjon meg Videa.hu vagy közvetlen .mp4/.m3u8 linket.</p>");
        return;
      }

      if (isDirectMediaUrl(rawUrl)) {
        var cleanTitle = title || "Közvetlen videófolyam";
        var directId = "local-vid-" + new Date().getTime();
        var directObj = {
          id: directId,
          tmdb_id: null,
          hungarian_title: cleanTitle,
          original_title: cleanTitle,
          year: isNaN(yearRaw) ? null : yearRaw,
          genres: ["Saját MP4 / NAS"],
          categories: ["egyeb"],
          overview: "Helyben hozzáadott közvetlen MP4/HLS videófolyam (NAS / Jellyfin / Internet).",
          runtime: 0,
          rating: 0,
          certification: "KN",
          director: "Saját forrás",
          cast: [],
          poster_url: "",
          poster_large_url: "",
          backdrop_url: "",
          sources: [{
            vcode: "",
            provider: "direct",
            stream_type: "video",
            label: "Közvetlen MP4 / HLS",
            watch_url: rawUrl,
            embed_url: rawUrl,
            language: "magyar",
            subtitles: "ismeretlen",
            quality: "HD",
            status: "available"
          }],
          available_languages: ["magyar"],
          subtitles: ["ismeretlen"],
          best_quality: "HD",
          similar_movies: []
        };
        global.CsoroflixStorage.addCustomMovie(directObj);
        showModal("Film hozzáadva", "<p>A közvetlen MP4/HLS forrás elmentve. Teljes képernyőn indítható a lejátszóval.</p>", [
          { label: "LEJÁTSZÁS TELJES KÉPERNYŐN", primary: true, onClick: function () { closeModal(); openMovieDetail(directObj.id, { autoPlay: true }); } },
          { label: "FILMADATLAP", onClick: function () { closeModal(); openMovieDetail(directObj.id); } }
        ]);
        return;
      }

      var arcId = !isAndroid ? extractArchiveId(rawUrl) : null;
      if (arcId) {
        resolveArchiveAndSave(arcId, title, yearRaw);
        return;
      }

      var ytId = extractYoutubeId(rawUrl);
      if (ytId) {
        var ytTitle = title || ("YouTube film (" + ytId + ")");
        var ytWatchBase = global.CsoroflixCrypto ? global.CsoroflixCrypto.decryptText("CSRX1:fGfFvPgTG6ObzlROy0bsHw==:9gYpN4NbNAE62ssZNAEj+Ml/8yLLlij7qyLFO8itHw8=:3jxDjMOK3ZABX5ihJ+isKvgPn7SAQVDTXd4+RJDWDxM=") : "";
        var ytEmbedBase = global.CsoroflixCrypto ? global.CsoroflixCrypto.decryptText("CSRX1:8L352QUh+iggPbNzeYjCBQ==:8/YJFM+y95g7YEHuXjBC30OIR5v3Av5VxFW3spC6uxU=:kiI91iW62deMclGyAWiXHqWL/AkxIDUTzS4D2P9d") : "";
        var ytObj = {
          id: "local-yt-" + ytId,
          tmdb_id: null,
          hungarian_title: ytTitle,
          original_title: ytTitle,
          year: isNaN(yearRaw) ? null : yearRaw,
          genres: ["Saját lista"],
          categories: ["egyeb"],
          overview: "A felhasználó által helyben hozzáadott YouTube-film.",
          runtime: 0,
          rating: 0,
          certification: "KN",
          director: "YouTube",
          cast: [],
          poster_url: "",
          poster_large_url: "",
          backdrop_url: "",
          sources: [{
            vcode: "",
            provider: "youtube",
            provider_id: ytId,
            stream_type: "iframe",
            label: "YouTube (beágyazott lejátszó)",
            watch_url: ytWatchBase + ytId,
            embed_url: ytEmbedBase + ytId,
            language: "magyar",
            subtitles: "ismeretlen",
            quality: "HD",
            status: "available"
          }],
          available_languages: ["magyar"],
          subtitles: ["ismeretlen"],
          best_quality: "HD",
          similar_movies: []
        };
        global.CsoroflixStorage.addCustomMovie(ytObj);
        showModal("YouTube film hozzáadva", "<p>A YouTube film sikeresen bekerült a helyi listába.</p>", [
          { label: "LEJÁTSZÁS", primary: true, onClick: function () { closeModal(); openMovieDetail(ytObj.id, { autoPlay: true }); } },
          { label: "FILMADATLAP", onClick: function () { closeModal(); openMovieDetail(ytObj.id); } }
        ]);
        return;
      }

      var vcode = extractVideaCode(rawUrl);
      if (!vcode) {
        var errHtml = isAndroid
          ? "<p>Adjon meg <strong>Videa.hu</strong> linket/kódot, <strong>YouTube</strong> videólinket vagy közvetlen <code>.mp4</code> / <code>.m3u8</code> linket.</p>"
          : "<p>Adjon meg közvetlen <code>.mp4</code> / <code>.m3u8</code> linket, YouTube linket, Internet Archive linket, vagy Videa.hu azonosítót.</p>";
        showModal("Érvénytelen hivatkozás", errHtml);
        return;
      }
      var finalTitle = title || ((rawUrl.toLowerCase().indexOf("videakid.hu") !== -1 ? "VideaKid film (" : "Videa film (") + vcode + ")");
      var isVideaKid = rawUrl.toLowerCase().indexOf("videakid.hu") !== -1;
      var embedBase = isVideaKid
        ? "https://videakid.hu/player?v="
        : (global.CsoroflixCrypto ? global.CsoroflixCrypto.decryptText("CSRX1:N7YuLw1NsnXUkrEbp5P9rw==:7cXLGa0LhbvYc/HcoAfFCMBQ/85lAhOUPOuRAUQtuus=:Hi2as520hRjAw061crBnsnxVvsqO1i1RZfo=") : "");
      var movieObj = {
        id: "local-" + vcode,
        tmdb_id: null,
        hungarian_title: finalTitle,
        original_title: finalTitle,
        year: isNaN(yearRaw) ? null : yearRaw,
        genres: isVideaKid ? ["Animáció", "Családi"] : ["Saját lista"],
        categories: isVideaKid ? ["animacio", "csaladi"] : ["egyeb"],
        overview: isVideaKid ? "A felhasználó által helyben hozzáadott VideaKid gyermek- és mesefilm." : "A felhasználó által helyben hozzáadott Videa-hivatkozás.",
        runtime: 0,
        rating: 0,
        certification: isVideaKid ? "6" : "KN",
        director: "Helyi hivatkozás",
        cast: [],
        poster_url: "",
        poster_large_url: "",
        backdrop_url: "",
        sources: [{
          vcode: vcode,
          provider: isVideaKid ? "videakid" : "videa",
          label: isVideaKid ? "Saját VideaKid-forrás" : "Saját Videa-forrás",
          watch_url: embedBase + vcode,
          embed_url: embedBase + vcode,
          language: "ismeretlen",
          subtitles: "ismeretlen",
          quality: "ismeretlen",
          status: "available"
        }],
        available_languages: ["ismeretlen"],
        subtitles: ["ismeretlen"],
        best_quality: "ismeretlen",
        similar_movies: []
      };
      global.CsoroflixStorage.addCustomMovie(movieObj);
      showModal("Film hozzáadva", "<p>A film sikeresen bekerült a saját helyi listájába. Most megnyithatja a filmadatlapot.</p>", [
        { label: "FILMADATLAP MEGNYITÁSA", primary: true, onClick: function () { closeModal(); openMovieDetail(movieObj.id); } },
        { label: "BEZÁRÁS", onClick: closeModal }
      ]);
    };
    global.CsoroflixNav.focusById("add-url");
  }

  function renderServerStatusView() {
    viewContainer.innerHTML = '<h1 class="page-title">Szerverállapot és Doctor</h1><p class="info-text">Állapot lekérdezése...</p>';
    global.CsoroflixCatalog.fetchEndpoint("status.json", { forceRefresh: true, allowDemoFallback: true }, function (err, st, meta) {
      global.CsoroflixCatalog.fetchEndpoint("doctor_report.json", { forceRefresh: true, allowDemoFallback: true }, function (_dErr, doc) {
        updateBadges(meta);
        var baseUrl = global.CsoroflixCatalog.getBaseUrl();
        var onlineNet = (typeof navigator === "undefined" || navigator.onLine !== false);
        var pagesReachable = !!(meta && meta.source === "online");
        var sc = (doc && doc.status_counts) ? doc.status_counts : {};
        var dc = (doc && doc.checks) ? doc.checks : {};
        viewContainer.innerHTML =
          '<h1 class="page-title">Szerverállapot és CSOROFLIX Doctor</h1>' +
          '<div class="panel-box">' +
            '<div class="settings-row"><span class="info-text">Állapot</span><strong class="info-text" style="color:#FFB800;">' + (pagesReachable ? "Online (GitHub Pages)" : (meta && meta.demo ? "Demonstrációs (MINTAADATBÁZIS)" : "Offline / Gyorsítótár")) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Internetkapcsolat</span><strong class="info-text">' + (onlineNet ? "Aktív" : "Nincs internetkapcsolat") + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">GitHub Pages elérhetősége</span><strong class="info-text">' + (baseUrl ? (pagesReachable ? "Elérhető" : "Nem elérhető") : "Nincs beállítva (Demó mód)") + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Utolsó sikeres frissítés</span><strong class="info-text">' + escapeHtml(st ? st.last_successful_update : "-") + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Elérhető filmek száma</span><strong class="info-text">' + (st ? st.total_movies : 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Új filmek száma</span><strong class="info-text">' + (st ? st.new_movies_count : 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Katalógus verziója</span><strong class="info-text">' + escapeHtml(st ? st.catalog_version : "-") + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Alkalmazás verziója</span><strong class="info-text">' + APP_VERSION + '</strong></div>' +
            '<h2 class="category-title" style="margin-top:20px;">CSOROFLIX Doctor – Forrásminőségi állapotjelzők</h2>' +
            '<div class="doctor-stats-grid">' +
              '<div class="doctor-stat-pill"><span>🟢 Ellenőrzött</span><strong>' + (sc.verified || 0) + '</strong></div>' +
              '<div class="doctor-stat-pill"><span>🔵 TV-kompatibilis</span><strong>' + (sc.tv_compatible || 0) + '</strong></div>' +
              '<div class="doctor-stat-pill"><span>🟡 Bizonytalan</span><strong>' + (sc.uncertain || 0) + '</strong></div>' +
              '<div class="doctor-stat-pill"><span>🔴 Nem elérhető</span><strong>' + (sc.unavailable || 0) + '</strong></div>' +
              '<div class="doctor-stat-pill"><span>⚪ Ellenőrzés alatt</span><strong>' + (sc.pending || 0) + '</strong></div>' +
            '</div>' +
            '<h2 class="category-title">Automatikus karbantartási napló (Doctor)</h2>' +
            '<div class="settings-row"><span class="info-text">Törölt videó → forrás inaktiválása</span><strong class="info-text">' + (dc.deleted_deactivated || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Privát videó → elrejtve</span><strong class="info-text">' + (dc.private_hidden || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Hibás filmcím → metaadat tisztítás</span><strong class="info-text">' + (dc.bad_title_repaired || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Duplikált film → források összevonása</span><strong class="info-text">' + (dc.duplicates_merged || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Hiányzó poszter / magyar leírás pótlása</span><strong class="info-text">' + ((dc.missing_poster_repaired || 0) + " / " + (dc.missing_hu_overview_repaired || 0)) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Hibás játékidő (gyanúsként jelölve)</span><strong class="info-text">' + (dc.bad_runtime_flagged || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">Nem működő beágyazás (prioritás/csere)</span><strong class="info-text">' + (dc.broken_embed_alternatives || 0) + '</strong></div>' +
            '<div class="settings-row"><span class="info-text">TV-kompatibilitás ellenőrzés + visszaállási védelem</span><strong class="info-text">' + (dc.tv_compatibility_tagged || 0) + ' jelölve / Védelem aktív</strong></div>' +
            '<div style="margin-top:24px;"><button id="btnReloadDb" class="tv-btn tv-btn-primary focusable" data-focus-id="st-reload">ADATBÁZIS ÚJRATÖLTÉSE</button></div>' +
          '</div>';
        document.getElementById("btnReloadDb").onclick = reloadCatalog;
        global.CsoroflixNav.focusById("st-reload");
      });
    });
  }

  function openExternalUrl(url) {
    if (!url) return;
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.openExternalUrl) {
      try {
        global.CsoroflixAndroid.openExternalUrl(url);
        return;
      } catch (e) {}
    }
    try {
      global.open(url, "_blank", "noopener,noreferrer");
    } catch (e2) {}
  }

  function openDonateExternally() {
    openExternalUrl(DONATE_URL);
  }

  function getStatsApiUrl() {
    try {
      if (global.location && (global.location.protocol === "http:" || global.location.protocol === "https:") &&
          global.location.hostname && global.location.hostname.indexOf("github.io") === -1 &&
          global.location.hostname !== "appassets.androidplatform.net" &&
          global.location.hostname !== "localhost" && global.location.hostname !== "127.0.0.1") {
        return "./api/stats.php";
      }
    } catch (e) {}
    return DEFAULT_STATS_URL;
  }

  function getAnonClientId() {
    var key = "csoroflix_anon_uid";
    try {
      var cur = global.localStorage.getItem(key);
      if (cur) return cur;
      var gen = "u_" + Math.random().toString(36).slice(2, 10) + "_" + Date.now().toString(36);
      global.localStorage.setItem(key, gen);
      return gen;
    } catch (e) {
      return "u_ephemeral";
    }
  }

  function detectClientPlatformLabel() {
    if (global.CsoroflixAndroid) {
      return global.CSOROFLIX_IS_GENUINE_TV ? "Android TV" : "Android Mobil";
    }
    if (global.webOS && global.webOS.platform && global.webOS.platform.tv) {
      return "LG webOS TV";
    }
    return global.CSOROFLIX_IS_MOBILE ? "Web / Mobil" : "Web / Asztali";
  }

  function trackAnalyticsEvent(type, extra) {
    var url = getStatsApiUrl() + "?action=track";
    var payload = {
      type: type || "heartbeat",
      clientId: getAnonClientId(),
      platform: detectClientPlatformLabel(),
      version: APP_VERSION,
      screen: String(global.innerWidth || 0) + "x" + String(global.innerHeight || 0)
    };
    if (extra) {
      for (var k in extra) {
        if (Object.prototype.hasOwnProperty.call(extra, k)) payload[k] = extra[k];
      }
    }
    try {
      var xhr = new XMLHttpRequest();
      xhr.open("POST", url, true);
      xhr.timeout = 4000;
      xhr.setRequestHeader("Content-Type", "application/json");
      xhr.send(JSON.stringify(payload));
    } catch (e) {}
  }

  function fetchServerUserStats(cb) {
    var url = getStatsApiUrl() + "?action=summary&_t=" + Date.now();
    try {
      var xhr = new XMLHttpRequest();
      xhr.open("GET", url, true);
      xhr.timeout = 5000;
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4) return;
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            var data = JSON.parse(xhr.responseText);
            cb(null, data);
            return;
          } catch (pe) {}
        }
        cb({ message: "HTTP " + xhr.status }, null);
      };
      xhr.ontimeout = function () { cb({ message: "Időtúllépés" }, null); };
      xhr.onerror = function () { cb({ message: "Hálózati hiba" }, null); };
      xhr.send(null);
    } catch (e) {
      cb(e, null);
    }
  }

  function formatBytesHu(bytes) {
    var b = Number(bytes || 0);
    if (b < 1024) return b + " B";
    if (b < 1024 * 1024) return (b / 1024).toFixed(1) + " KB";
    return (b / (1024 * 1024)).toFixed(2) + " MB";
  }

  function renderAdminBarRows(items, labelKey, countKey, totalRef) {
    if (!items || !items.length) return '<p class="info-text">Nincs adat.</p>';
    var maxVal = 1;
    var sum = 0;
    for (var i = 0; i < items.length; i++) {
      var v = Number(items[i][countKey] || 0);
      if (v > maxVal) maxVal = v;
      sum += v;
    }
    var denom = totalRef || sum || 1;
    var html = '<div class="admin-bars">';
    for (var j = 0; j < items.length; j++) {
      var lbl = String(items[j][labelKey] || "-");
      var cnt = Number(items[j][countKey] || 0);
      var pct = Math.max(2, Math.round((cnt / maxVal) * 100));
      var share = Math.round((cnt / denom) * 100);
      html +=
        '<div class="admin-bar-row">' +
          '<div class="admin-bar-head"><span>' + escapeHtml(lbl) + '</span><strong>' + cnt + ' db (' + share + '%)</strong></div>' +
          '<div class="admin-bar-track"><div class="admin-bar-fill" style="width:' + pct + '%;"></div></div>' +
        '</div>';
    }
    html += '</div>';
    return html;
  }

  function mapToSortedRows(obj, labelKey, countKey) {
    var out = [];
    if (!obj) return out;
    for (var k in obj) {
      if (Object.prototype.hasOwnProperty.call(obj, k)) {
        var row = {};
        row[labelKey] = k;
        row[countKey] = Number(obj[k] || 0);
        out.push(row);
      }
    }
    out.sort(function (a, b) { return b[countKey] - a[countKey]; });
    return out;
  }

  function renderAdminView() {
    viewContainer.innerHTML =
      '<div class="admin-head-row">' +
        '<h1 class="page-title">Admin statisztikák</h1>' +
        '<div class="admin-head-actions">' +
          '<button id="btnAdminRefresh" class="tv-btn tv-btn-primary focusable" data-focus-id="adm-refresh">Frissítés</button>' +
          '<button id="btnAdminBack" class="tv-btn focusable" data-focus-id="adm-back">Vissza</button>' +
        '</div>' +
      '</div>' +
      '<p class="info-text">Indexelt filmadatbázis és felhasználói statisztikák betöltése...</p>';

    var bBack = document.getElementById("btnAdminBack");
    if (bBack) bBack.onclick = goBack;

    var doneCount = 0;
    var stateBag = { st: null, rep: null, doc: null, usr: null, usrErr: null };

    function maybeRender() {
      doneCount++;
      if (doneCount < 4) return;
      var st = stateBag.st || {};
      var rep = stateBag.rep || {};
      var doc = stateBag.doc || {};
      var usr = stateBag.usr;
      var sc = doc.status_counts || {};
      var dc = doc.checks || {};
      var profiles = (global.CsoroflixStorage && global.CsoroflixStorage.listProfiles) ? global.CsoroflixStorage.listProfiles() : [];

      var localTotalMin = 0;
      var localTotalStarted = 0;
      var localTotalCompleted = 0;
      var localTotalFavs = 0;
      var profRowsHtml = "";
      for (var p = 0; p < profiles.length; p++) {
        var pr = profiles[p];
        var pst = pr.stats || {};
        localTotalMin += Number(pst.totalMinutes || 0);
        localTotalStarted += Number(pst.startedCount || 0);
        localTotalCompleted += Number(pst.completedCount || 0);
        localTotalFavs += (pr.favorites || []).length;
        profRowsHtml +=
          '<div class="admin-list-row">' +
            '<div><strong>' + escapeHtml(pr.name) + '</strong> ' + (pr.isChild ? '<span class="admin-tag">Gyerek (' + (pr.maxAgeRating || 12) + '+)</span>' : '<span class="admin-tag">Felnőtt</span>') + '</div>' +
            '<div class="admin-row-meta">Indítás: <strong>' + (pst.startedCount || 0) + '</strong> • Végignézve: <strong>' + (pst.completedCount || 0) + '</strong> • Idő: <strong>' + (pst.totalMinutes || 0) + ' p</strong> • Kedvencek: <strong>' + (pr.favorites || []).length + '</strong> • Előzmény: <strong>' + (pr.history || []).length + '</strong></div>' +
          '</div>';
      }

      var providerRows = (rep.provider_stats || []).map(function (pv) {
        var nm = String(pv.provider || "egyéb").toUpperCase();
        if (nm === "VIDEA") nm = "Videa.hu";
        else if (nm === "VIDEAKID") nm = "VideaKid.hu";
        else if (nm === "INDAVIDEO") nm = "Indavideo";
        else if (nm === "YOUTUBE") nm = "YouTube";
        else if (nm === "OKRU") nm = "OK.ru";
        else if (nm === "ARCHIVE") nm = "Internet Archive (MP4)";
        return { name: nm, count: pv.sources || pv.movies || 0 };
      });

      var userSectionHtml = "";
      if (usr && usr.ok) {
        var platRows = mapToSortedRows(usr.platforms, "name", "count");
        var verRows = mapToSortedRows(usr.versions, "name", "count");
        var dailyArr = usr.daily || [];
        var maxDaily = 1;
        for (var d = 0; d < dailyArr.length; d++) {
          if ((dailyArr[d].plays || 0) > maxDaily) maxDaily = dailyArr[d].plays;
          if ((dailyArr[d].unique_users || 0) > maxDaily) maxDaily = dailyArr[d].unique_users;
        }
        var dailyBarsHtml = '<div class="admin-daily-chart">';
        for (var di = 0; di < dailyArr.length; di++) {
          var dr = dailyArr[di];
          var hPct = Math.max(8, Math.round((((dr.unique_users || 0) + (dr.plays || 0)) / Math.max(1, maxDaily * 1.5)) * 100));
          dailyBarsHtml +=
            '<div class="admin-day-col" title="' + escapeHtml(dr.date) + ': ' + dr.unique_users + ' felhasználó, ' + dr.plays + ' indítás">' +
              '<div class="admin-day-bar" style="height:' + hPct + '%;"></div>' +
              '<span class="admin-day-val">' + dr.unique_users + '</span>' +
              '<span class="admin-day-lbl">' + escapeHtml((dr.date || "").slice(5)) + '</span>' +
            '</div>';
        }
        dailyBarsHtml += '</div>';

        var topMovHtml = (usr.top_movies || []).length
          ? (usr.top_movies || []).map(function (tm, idx) {
              return '<div class="admin-list-row"><span>' + (idx + 1) + '. ' + escapeHtml(tm.title) + '</span><strong>' + tm.plays + ' indítás</strong></div>';
            }).join("")
          : '<p class="info-text">Még nincs rögzített globális lejátszás.</p>';

        var topSrchHtml = (usr.top_searches || []).length
          ? (usr.top_searches || []).map(function (ts) {
              return '<div class="admin-chip-stat"><span>' + escapeHtml(ts.query) + '</span><strong>' + ts.count + '×</strong></div>';
            }).join("")
          : '<p class="info-text">Még nincs rögzített keresés.</p>';

        var ipA = usr.ip_analysis || {};
        var topSubnets = (ipA.top_subnets || []).map(function (sb) {
          return { name: sb.subnet + " (" + sb.unique_ips + " IP)", count: sb.hits || 0 };
        });
        var countryRows = mapToSortedRows(ipA.countries, "name", "count");
        var cityRows = mapToSortedRows(ipA.cities, "name", "count");
        var ispRows = mapToSortedRows(ipA.isps, "name", "count");
        var osRows = mapToSortedRows(ipA.operating_systems, "name", "count");
        var browserRows = mapToSortedRows(ipA.browsers, "name", "count");
        var formatIpDetailRow = function (ipRow, rankIdx) {
          var prefix = typeof rankIdx === "number" ? ((rankIdx + 1) + ". ") : "";
          var geoParts = [];
          if (ipRow.country) geoParts.push(ipRow.country + (ipRow.country_code ? " (" + ipRow.country_code + ")" : ""));
          if (ipRow.region) geoParts.push(ipRow.region);
          if (ipRow.city) geoParts.push((ipRow.zip ? ipRow.zip + " " : "") + ipRow.city);
          var geoStr = geoParts.length ? geoParts.join(" • ") : "Helyadat feldolgozás alatt / ismeretlen";
          var netBadges = [];
          if (ipRow.isp) netBadges.push("ISP: " + ipRow.isp);
          if (ipRow.org && ipRow.org !== ipRow.isp) netBadges.push("Org: " + ipRow.org);
          if (ipRow.as) netBadges.push(ipRow.as);
          if (ipRow.timezone) netBadges.push("Időzóna: " + ipRow.timezone);
          if (ipRow.lat !== null && ipRow.lat !== undefined && ipRow.lon !== null && ipRow.lon !== undefined) {
            netBadges.push("GPS: " + ipRow.lat + ", " + ipRow.lon);
          }
          var devParts = [];
          if (ipRow.os) devParts.push(ipRow.os);
          if (ipRow.browser) devParts.push(ipRow.browser);
          if (ipRow.device_model) devParts.push(ipRow.device_model);
          if (ipRow.screen) devParts.push(ipRow.screen);
          if (ipRow.accept_lang) devParts.push("Nyelv: " + ipRow.accept_lang);
          var flagTags = '<span class="admin-tag">' + escapeHtml(ipRow.ip_version || "IPv4") + ' • ' + escapeHtml(ipRow.platform || "-") + '</span>';
          if (ipRow.mobile) flagTags += ' <span class="admin-tag">Mobilnet</span>';
          if (ipRow.proxy) flagTags += ' <span class="admin-tag">VPN / Proxy</span>';
          if (ipRow.hosting) flagTags += ' <span class="admin-tag">Adatközpont / Hosting</span>';
          var activityLine = '';
          if (ipRow.recent_movies && ipRow.recent_movies.length) {
            activityLine += '<div class="admin-row-meta">Nézett filmek: ' + escapeHtml(ipRow.recent_movies.join(", ")) + '</div>';
          }
          if (ipRow.recent_searches && ipRow.recent_searches.length) {
            activityLine += '<div class="admin-row-meta">Keresések: ' + escapeHtml(ipRow.recent_searches.join(", ")) + '</div>';
          }
          return '<div class="admin-list-row" style="flex-direction:column;align-items:flex-start;gap:4px;">' +
            '<div style="display:flex;justify-content:space-between;width:100%;flex-wrap:wrap;gap:6px;">' +
              '<div><strong>' + prefix + escapeHtml(ipRow.ip) + '</strong> ' + flagTags + '</div>' +
              '<div class="admin-row-meta">Eszköz: <strong>' + (ipRow.unique_devices || 1) + '</strong> • Munkamenet: <strong>' + (ipRow.sessions || 0) + '</strong> • Indítás: <strong>' + (ipRow.plays || 0) + '</strong> • Keresés: <strong>' + (ipRow.searches || 0) + '</strong></div>' +
            '</div>' +
            '<div class="admin-row-meta">📍 ' + escapeHtml(geoStr) + '</div>' +
            (netBadges.length ? '<div class="admin-row-meta">🌐 ' + escapeHtml(netBadges.join(" • ")) + '</div>' : '') +
            '<div class="admin-row-meta">📱 ' + escapeHtml(devParts.join(" • ") || "-") + ' • Utoljára: ' + escapeHtml((ipRow.last_seen_iso || "").replace("T", " ").replace("Z", " UTC")) + '</div>' +
            activityLine +
          '</div>';
        };
        var topIpsHtml = (ipA.top_ips || []).length
          ? (ipA.top_ips || []).map(function (ipRow, idx) {
              return formatIpDetailRow(ipRow, idx);
            }).join("")
          : '<p class="info-text">Még nincs rögzített IP statisztika.</p>';
        var recentIpsHtml = (ipA.recent_ips || []).length
          ? (ipA.recent_ips || []).map(function (ipRow) {
              return formatIpDetailRow(ipRow, null);
            }).join("")
          : '<p class="info-text">Még nincs friss csatlakozás.</p>';

        userSectionHtml =
          '<div class="admin-kpi-grid">' +
            '<div class="admin-kpi-card"><span>Online most (5p)</span><strong>' + (usr.online_now || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Aktív (24 óra)</span><strong>' + (usr.active_24h || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Aktív (7 nap)</span><strong>' + (usr.active_7d || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Összes egyedi eszköz</span><strong>' + (usr.total_unique_clients || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Munkamenetek</span><strong>' + (usr.total_sessions || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Összes filmindítás</span><strong>' + (usr.total_plays || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Összes keresés</span><strong>' + (usr.total_searches || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Aktív TV távirányítók</span><strong>' + (usr.active_remote_rooms || 0) + '</strong></div>' +
          '</div>' +
          '<div class="admin-two-col">' +
            '<div class="panel-box"><h3 class="category-title">Platformok szerinti felhasználók</h3>' + renderAdminBarRows(platRows, "name", "count", usr.total_unique_clients) + '</div>' +
            '<div class="panel-box"><h3 class="category-title">Alkalmazás verziók (felhasználók)</h3>' + renderAdminBarRows(verRows, "name", "count", usr.total_unique_clients) + '</div>' +
          '</div>' +
          '<div class="panel-box"><h3 class="category-title">Elmúlt 14 nap aktivitása (egyedi eszközök / nap)</h3>' + dailyBarsHtml + '</div>' +
          '<div class="admin-two-col">' +
            '<div class="panel-box"><h3 class="category-title">Legnézettebb filmek (globális)</h3><div class="admin-list">' + topMovHtml + '</div></div>' +
            '<div class="panel-box"><h3 class="category-title">Népszerű keresések</h3><div class="admin-chips-wrap">' + topSrchHtml + '</div></div>' +
          '</div>' +
          '<h2 class="category-title">IP elemzés, Földrajzi hely &amp; Hálózati adatok</h2>' +
          '<div class="admin-kpi-grid">' +
            '<div class="admin-kpi-card"><span>Összes egyedi IP</span><strong>' + (ipA.unique_ips || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Aktív IP (24 óra)</span><strong>' + (ipA.active_ips_24h || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Online IP (5 perc)</span><strong>' + (ipA.active_ips_5m || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>IPv4 / IPv6</span><strong>' + (ipA.ipv4_count || 0) + ' / ' + (ipA.ipv6_count || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Egyedi alhálózatok</span><strong>' + (ipA.unique_subnets || 0) + '</strong></div>' +
            '<div class="admin-kpi-card"><span>Mobilhálózat / VPN-Proxy</span><strong>' + (ipA.mobile_ips || 0) + ' / ' + (ipA.proxy_ips || 0) + '</strong></div>' +
          '</div>' +
          '<div class="admin-two-col">' +
            '<div class="panel-box"><h3 class="category-title">Országok szerinti megoszlás</h3>' + (countryRows.length ? renderAdminBarRows(countryRows, "name", "count", ipA.unique_ips || 1) : '<p class="info-text">Még nincs rögzített geo adat.</p>') + '</div>' +
            '<div class="panel-box"><h3 class="category-title">Városok / Régiók</h3>' + (cityRows.length ? renderAdminBarRows(cityRows, "name", "count", ipA.unique_ips || 1) : '<p class="info-text">Még nincs rögzített város adat.</p>') + '</div>' +
          '</div>' +
          '<div class="admin-two-col">' +
            '<div class="panel-box"><h3 class="category-title">Internetszolgáltatók (ISP)</h3>' + (ispRows.length ? renderAdminBarRows(ispRows, "name", "count", ipA.unique_ips || 1) : '<p class="info-text">Még nincs rögzített ISP adat.</p>') + '</div>' +
            '<div class="panel-box"><h3 class="category-title">Operációs rendszerek &amp; Böngészők</h3>' + renderAdminBarRows(osRows, "name", "count", ipA.unique_ips || 1) + renderAdminBarRows(browserRows, "name", "count", ipA.unique_ips || 1) + '</div>' +
          '</div>' +
          '<div class="admin-two-col">' +
            '<div class="panel-box"><h3 class="category-title">Legaktívabb IP címek (teljes profil)</h3><div class="admin-list">' + topIpsHtml + '</div></div>' +
            '<div class="panel-box"><h3 class="category-title">Alhálózatok (/24 / /64) megoszlása</h3>' + renderAdminBarRows(topSubnets, "name", "count", usr.total_sessions || ipA.unique_ips || 1) + '</div>' +
          '</div>' +
          '<div class="panel-box"><h3 class="category-title">Legutóbbi IP csatlakozások &amp; felhasználói adatok</h3><div class="admin-list">' + recentIpsHtml + '</div></div>';
      } else {
        userSectionHtml =
          '<div class="panel-box"><p class="info-text">A globális felhasználói statisztikai szerver jelenleg nem elérhető (' + escapeHtml(stateBag.usrErr ? stateBag.usrErr.message : "offline") + '). Az alábbi helyi eszközstatisztikák aktívak.</p></div>';
      }

      var newMoviesHtml = (rep.newly_added || []).length
        ? (rep.newly_added || []).slice(0, 20).map(function (nm) {
            return '<div class="admin-list-row"><span>' + escapeHtml(nm.title) + ' (' + escapeHtml(nm.year || "-") + ')</span><strong>' + escapeHtml((nm.added_at || "").slice(0, 10)) + '</strong></div>';
          }).join("")
        : '<p class="info-text">Az utolsó futásban nem került be új film.</p>';

      var topRatedHtml = (rep.top_rated || []).length
        ? (rep.top_rated || []).map(function (tr, i) {
            return '<div class="admin-list-row"><span>' + (i + 1) + '. ' + escapeHtml(tr.title) + ' (' + escapeHtml(tr.year || "-") + ')</span><strong>★ ' + tr.rating + '</strong></div>';
          }).join("")
        : '<p class="info-text">Nincs adat.</p>';

      var brokenHtml = (rep.broken_sources || []).length
        ? (rep.broken_sources || []).slice(0, 15).map(function (b) {
            return '<div class="admin-list-row"><span>' + escapeHtml(b.title) + ' [' + escapeHtml(b.vcode || "-") + ']</span><strong>' + escapeHtml(b.error || "hiba") + '</strong></div>';
          }).join("")
        : '<p class="info-text">Jelenleg nincs hibás videóforrás.</p>';

      viewContainer.innerHTML =
        '<div class="admin-head-row">' +
          '<h1 class="page-title">Admin Központ &amp; Statisztikák</h1>' +
          '<div class="admin-head-actions">' +
            '<button id="btnAdminRefresh" class="tv-btn tv-btn-primary focusable" data-focus-id="adm-refresh">Frissítés</button>' +
            '<button id="btnAdminReload" class="tv-btn focusable" data-focus-id="adm-reload">Adatbázis újratöltése</button>' +
            '<button id="btnAdminBack" class="tv-btn focusable" data-focus-id="adm-back">Vissza</button>' +
          '</div>' +
        '</div>' +

        '<h2 class="category-title">Katalógus &amp; Rendszer áttekintés</h2>' +
        '<div class="admin-kpi-grid">' +
          '<div class="admin-kpi-card"><span>Indexelt aktív filmek</span><strong>' + (st.total_movies || rep.total_movies || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Elérhető források</span><strong>' + (st.available_sources_count || rep.available_sources || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>TV-kompatibilis forrás</span><strong>' + (rep.tv_compatible_sources || sc.tv_compatible || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Hibás / inaktív forrás</span><strong>' + (st.broken_sources_count || rep.broken_sources_count || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>TMDB párosított film</span><strong>' + (rep.tmdb_matched_count || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Gyerekbarát tartalom</span><strong>' + (rep.kids_friendly_count || 0) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Átlagos játékidő</span><strong>' + (rep.avg_runtime_minutes || 0) + ' perc</strong></div>' +
          '<div class="admin-kpi-card"><span>Adatbázis mérete</span><strong>' + formatBytesHu(st.database_size_bytes || rep.database_size_bytes) + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Katalógus verzió</span><strong>' + escapeHtml(st.catalog_version || rep.catalog_version || "-") + '</strong></div>' +
          '<div class="admin-kpi-card"><span>Új filmek utolsó futás</span><strong>' + (st.new_movies_count || 0) + '</strong></div>' +
        '</div>' +
        '<p class="info-text" style="margin-bottom:16px;">Utolsó frissítés (UTC): <strong>' + escapeHtml(st.last_successful_update || "-") + '</strong> • App verzió: <strong>' + APP_VERSION + '</strong></p>' +

        '<h2 class="category-title">Felhasználói statisztikák (Globális &amp; Helyi)</h2>' +
        userSectionHtml +
        '<div class="panel-box">' +
          '<h3 class="category-title">Helyi eszköz profiljai (' + profiles.length + ' profil • Összesen: ' + localTotalStarted + ' indítás, ' + localTotalCompleted + ' végignézve, ' + localTotalMin + ' perc, ' + localTotalFavs + ' kedvenc)</h3>' +
          '<div class="admin-list">' + profRowsHtml + '</div>' +
        '</div>' +

        '<h2 class="category-title">Indexelt filmek statisztikái</h2>' +
        '<div class="admin-two-col">' +
          '<div class="panel-box"><h3 class="category-title">Videóforrás szolgáltatók</h3>' + renderAdminBarRows(providerRows, "name", "count", st.available_sources_count || rep.available_sources) + '</div>' +
          '<div class="panel-box"><h3 class="category-title">Minőség eloszlás</h3>' + renderAdminBarRows(rep.quality_stats || [], "name", "count", st.total_movies) + '</div>' +
        '</div>' +
        '<div class="admin-two-col">' +
          '<div class="panel-box"><h3 class="category-title">Nyelvek szerinti bontás</h3>' + renderAdminBarRows(rep.language_stats || [], "name", "count", st.total_movies) + '</div>' +
          '<div class="panel-box"><h3 class="category-title">Korhatár besorolás</h3>' + renderAdminBarRows(rep.certification_stats || [], "name", "count", st.total_movies) + '</div>' +
        '</div>' +
        '<div class="admin-two-col">' +
          '<div class="panel-box"><h3 class="category-title">Műfajok szerinti bontás</h3>' + renderAdminBarRows(rep.genre_stats || [], "name", "count", st.total_movies) + '</div>' +
          '<div class="panel-box"><h3 class="category-title">Évtizedek szerinti bontás</h3>' + renderAdminBarRows((rep.decade_stats || []).slice(0, 12), "name", "count", st.total_movies) + '</div>' +
        '</div>' +

        '<div class="panel-box">' +
          '<h3 class="category-title">CSOROFLIX Doctor állapot &amp; karbantartás</h3>' +
          '<div class="doctor-stats-grid">' +
            '<div class="doctor-stat-pill"><span>🟢 Ellenőrzött</span><strong>' + (sc.verified || 0) + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>🔵 TV-kompatibilis</span><strong>' + (sc.tv_compatible || 0) + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>🟡 Bizonytalan</span><strong>' + (sc.uncertain || 0) + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>🔴 Nem elérhető</span><strong>' + (sc.unavailable || 0) + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>⚪ Függőben</span><strong>' + (sc.pending || 0) + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>Duplikáció-gyanú</span><strong>' + (rep.duplicates || []).length + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>Bizonytalan cím</span><strong>' + (rep.uncertain_identifications || []).length + '</strong></div>' +
            '<div class="doctor-stat-pill"><span>Összevont duplikált</span><strong>' + (dc.duplicates_merged || 0) + '</strong></div>' +
          '</div>' +
        '</div>' +

        '<div class="admin-two-col">' +
          '<div class="panel-box"><h3 class="category-title">Legmagasabbra értékelt filmek</h3><div class="admin-list">' + topRatedHtml + '</div></div>' +
          '<div class="panel-box"><h3 class="category-title">Legutóbb hozzáadott filmek</h3><div class="admin-list">' + newMoviesHtml + '</div></div>' +
        '</div>' +
        '<div class="panel-box"><h3 class="category-title">Hibás videóforrások</h3><div class="admin-list">' + brokenHtml + '</div></div>';

      var rBtn = document.getElementById("btnAdminRefresh");
      var rlBtn = document.getElementById("btnAdminReload");
      var bBtn = document.getElementById("btnAdminBack");
      if (rBtn) rBtn.onclick = renderAdminView;
      if (rlBtn) rlBtn.onclick = reloadCatalog;
      if (bBtn) bBtn.onclick = goBack;
      global.CsoroflixNav.focusById("adm-refresh");
    }

    global.CsoroflixCatalog.fetchEndpoint("status.json", { forceRefresh: true, allowDemoFallback: true }, function (_e, d) {
      stateBag.st = d;
      maybeRender();
    });
    global.CsoroflixCatalog.fetchEndpoint("admin_report.json", { forceRefresh: true, allowDemoFallback: true }, function (_e, d) {
      stateBag.rep = d;
      maybeRender();
    });
    global.CsoroflixCatalog.fetchEndpoint("doctor_report.json", { forceRefresh: true, allowDemoFallback: true }, function (_e, d) {
      stateBag.doc = d;
      maybeRender();
    });
    fetchServerUserStats(function (err, data) {
      stateBag.usrErr = err;
      stateBag.usr = data;
      maybeRender();
    });
  }

  function buildDonatePanelHtml(focusPrefix) {
    var beerSvg =
      '<svg class="donate-beer-svg" viewBox="0 0 64 64" width="44" height="44" aria-hidden="true">' +
        '<path d="M18 18h24a4 4 0 0 1 4 4v26a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V22a4 4 0 0 1 2-4z" fill="#FFB800" stroke="#F8FAFC" stroke-width="2.5"/>' +
        '<path d="M46 24h5a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4h-5" fill="none" stroke="#F8FAFC" stroke-width="3" stroke-linecap="round"/>' +
        '<path d="M16 19c-2-5 2-9 7-8 2-4 9-5 13-1 4-2 10 0 10 5 3 1 3 5 0 6H16z" fill="#FFFFFF"/>' +
        '<line x1="25" y1="27" x2="25" y2="46" stroke="#92400E" stroke-width="2.5" stroke-linecap="round"/>' +
        '<line x1="32" y1="27" x2="32" y2="46" stroke="#92400E" stroke-width="2.5" stroke-linecap="round"/>' +
        '<line x1="39" y1="27" x2="39" y2="46" stroke="#92400E" stroke-width="2.5" stroke-linecap="round"/>' +
      '</svg>';
    return (
      '<div class="panel-box donate-panel">' +
        '<div class="donate-grid">' +
          '<div class="donate-copy-col">' +
            '<h2 class="category-title" style="color:#FFB800;">🍺 Ha tetszik, amit látsz, hívj meg egy sörre!</h2>' +
            '<p class="info-text donate-p">A CSOROFLIX egy lelkesedésből, szabadidőben fejlesztett projekt, amely mögött rengeteg munka, tesztelés és káromkodás áll. 😄</p>' +
            '<p class="info-text donate-p">Az alkalmazás ingyenes, nincs előfizetés és nincs kötelező havidíj. Ha azonban tetszik a projekt, hasznosnak találod az alkalmazást, és szeretnéd támogatni a további fejlesztését, meghívhatsz egy virtuális sörre! 🍻</p>' +
            '<p class="info-text donate-p">Minden támogatás hozzájárul a projekt fejlődéséhez, az új funkciók elkészítéséhez és persze a fejlesztő motivációjának fenntartásához.</p>' +
            '<p class="info-text donate-p" style="color:#FDE68A;font-weight:700;">💛 A támogatás teljesen önkéntes, és bármilyen összegnek örülök!</p>' +
            '<p class="info-text donate-p">Kattints a söröskorsóra a PayPal támogatási oldal megnyitásához, vagy olvasd be telefonoddal a QR-kódot.</p>' +
            '<p class="info-text donate-p" style="margin-bottom:16px;">Köszönöm, hogy támogatod a CSOROFLIX fejlődését!</p>' +
            '<a id="' + focusPrefix + '-beer-link" href="' + DONATE_URL + '" target="_blank" rel="noopener noreferrer" class="donate-beer-btn focusable" data-focus-id="' + focusPrefix + '-beer">' +
              beerSvg +
              '<span class="donate-beer-txt">Hívj meg egy sörre! (PayPal)</span>' +
            '</a>' +
          '</div>' +
          '<div class="donate-qr-col">' +
            '<div class="donate-qr-wrap"><img src="assets/donate-qr.png" alt="PayPal támogatás QR-kód" class="donate-qr-img"></div>' +
            '<span class="info-text" style="font-size:15px;margin-top:8px;">Telefonos QR-kód PayPal-hoz</span>' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function renderDonateView() {
    viewContainer.innerHTML =
      '<h1 class="page-title">Támogatás</h1>' +
      buildDonatePanelHtml("don");
    var a = document.getElementById("don-beer-link");
    if (a) {
      a.onclick = function (ev) {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.openExternalUrl) {
          ev.preventDefault();
          openDonateExternally();
        }
      };
      global.CsoroflixNav.focusById("don-beer");
    }
  }

  function renderAboutView() {
    var platformDesc = global.CsoroflixCatalog.isAndroidApp()
      ? (global.CSOROFLIX_IS_TV ? "Android TV / Google TV" : "Android")
      : "Smart TV és Webes";
    viewContainer.innerHTML =
      '<h1 class="page-title">Névjegy</h1>' +
      '<div class="panel-box">' +
        '<p class="detail-overview"><strong>CSOROFLIX</strong> – Magyar nyelvű, alacsony erőforrásigényű ' + platformDesc + ' filmkatalógus és videólejátszó.</p>' +
        '<p class="info-text" style="margin-bottom:14px;">Alkalmazás verzió: <strong>' + APP_VERSION + '</strong></p>' +
        '<p class="info-text" style="margin-bottom:14px;"><strong>TMDB-forrásmegjelölés:</strong> Ez a termék a TMDB API-t használja a filmadatokhoz és plakátokhoz, de a TMDB nem támogatja és nem tanúsítja.</p>' +
        '<p class="info-text" style="margin-bottom:14px;"><strong>Videóforrás:</strong> A filmek titkosított adatcsomagból, a támogatott beágyazható lejátszókon keresztül jelennek meg; az alkalmazás nem tárol videófájlokat.</p>' +
        '<p class="info-text"><strong>Adatvédelem és titkosítás:</strong> Minden hivatkozás, lejátszási előzmény, profil és helyi beállítás AES-256-CTR + HMAC-SHA256 / Android KeyStore titkosítással kerül tárolásra.</p>' +
        (global.CsoroflixCatalog.isAndroidApp()
          ? '<div style="margin-top:20px;"><button id="btnCheckAppUpdate" class="tv-btn tv-btn-primary focusable" data-focus-id="about-update">Frissítés ellenőrzése (Google Drive)</button></div>'
          : '') +
      '</div>' +
      buildDonatePanelHtml("abt");
    var abtBeer = document.getElementById("abt-beer-link");
    if (abtBeer) {
      abtBeer.onclick = function (ev) {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.openExternalUrl) {
          ev.preventDefault();
          openDonateExternally();
        }
      };
    }
    var updBtn = document.getElementById("btnCheckAppUpdate");
    if (updBtn) {
      updBtn.onclick = function () {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.checkForUpdatesNow) {
          global.CsoroflixAndroid.checkForUpdatesNow();
        }
      };
      global.CsoroflixNav.focusById("about-update");
    } else if (abtBeer) {
      global.CsoroflixNav.focusById("abt-beer");
    }
  }

  function reloadCatalog() {
    global.CsoroflixCatalog.clearMemoryCache();
    global.CsoroflixSearch.clearCache();
    navigate("home", {}, false);
  }

  function pushTvRemoteState() {
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.updateRemotePlayerState) {
      var isPlOpen = global.CsoroflixPlayer && global.CsoroflixPlayer.isPlayerOpen && global.CsoroflixPlayer.isPlayerOpen();
      var title = (global.CsoroflixPlayer && global.CsoroflixPlayer.getCurrentMovieTitle) ? global.CsoroflixPlayer.getCurrentMovieTitle() : "";
      try {
        global.CsoroflixAndroid.updateRemotePlayerState(!!isPlOpen, title || "", (currentRoute && currentRoute.name) ? currentRoute.name : "home");
      } catch (e) {}
    }
  }

  function renderCurrentRoute(restoreFocusId) {
    clearHeroRotateTimer();
    if (global.CsoroflixLive && global.CsoroflixLive.stopTicker) global.CsoroflixLive.stopTicker();
    var r = currentRoute;
    pushTvRemoteState();
    var helpers = {
      createMovieCard: createMovieCard,
      openMovieDetail: openMovieDetail,
      showModal: showModal,
      closeModal: closeModal,
      requestPin: function (title, desc, cb) {
        promptPinAction(title || "PIN-kód szükséges", desc || "Adja meg a 4 számjegyű PIN-kódot:", "MEGERŐSÍTÉS", false, cb);
      },
      reloadCatalog: reloadCatalog,
      resetDimTimer: resetDimTimer,
      openAdmin: function () { navigate("admin", {}); },
      trackEvent: trackAnalyticsEvent,
      getAllCategoryDefs: function () { return ALL_CATEGORY_DEFS; },
      getOrderedCategoryDefs: getOrderedCategoryDefs
    };

    if (r.name === "home") renderHome(restoreFocusId);
    else if (r.name === "live" && global.CsoroflixLive) global.CsoroflixLive.renderLiveView(viewContainer, helpers);
    else if (r.name === "remote" && global.CsoroflixRemote) global.CsoroflixRemote.renderRemoteView(viewContainer, helpers);
    else if (r.name === "all") renderPaginatedGrid("Összes film", "genres/all/page-" + ("00" + (r.params.page || 1)).slice(-3) + ".json", r.params.page || 1, "all", r.params);
    else if (r.name === "genre") renderPaginatedGrid(r.params.name || r.params.slug, "genres/" + r.params.slug + "/page-" + ("00" + (r.params.page || 1)).slice(-3) + ".json", r.params.page || 1, "genre", r.params);
    else if (r.name === "genres") renderGenresHub();
    else if (r.name === "latest") renderPaginatedGrid("Új filmek", "latest.json", 1, "latest", {});
    else if (r.name === "popular") renderPaginatedGrid("Népszerű filmek", "popular.json", 1, "popular", {});
    else if (r.name === "favorites") renderLocalCollection("Kedvenceim", global.CsoroflixStorage.getActiveProfile().favorites, false);
    else if (r.name === "watchlater") renderLocalCollection("Megnézendő filmek", global.CsoroflixStorage.getActiveProfile().watchLater, false);
    else if (r.name === "history") renderLocalCollection("Filmnézési előzmények", [], true);
    else if (r.name === "search") global.CsoroflixSearch.renderSearchView(viewContainer, helpers);
    else if (r.name === "random") renderRandomView();
    else if (r.name === "addmovie") renderAddMovieView(r.params);
    else if (r.name === "settings") {
      global.CsoroflixSettings.renderSettingsView(viewContainer, helpers);
      if (restoreFocusId) global.CsoroflixNav.focusById(restoreFocusId);
      else global.CsoroflixNav.focusById("set-prof-0") || global.CsoroflixNav.focusFirstIn(viewContainer);
    }
    else if (r.name === "status") renderServerStatusView();
    else if (r.name === "donate") renderDonateView();
    else if (r.name === "admin") renderAdminView();
    else if (r.name === "about") renderAboutView();
    else if (r.name === "detail") renderMovieDetail(r.params);
  }

  function openMobileDrawer() {
    var sb = document.getElementById("sidebar");
    var bd = document.getElementById("drawerBackdrop");
    if (sb) sb.classList.add("drawer-open");
    if (bd) bd.classList.remove("hidden");
  }

  function closeMobileDrawer() {
    var sb = document.getElementById("sidebar");
    var bd = document.getElementById("drawerBackdrop");
    if (sb) sb.classList.remove("drawer-open");
    if (bd) bd.classList.add("hidden");
  }

  function openSleepTimerModal() {
    var cur = global.CsoroflixStorage.getSettings().sleepTimerMinutes || 0;
    var options = [
      { m: 0, label: "Kikapcsolva" },
      { m: 15, label: "15 perc" },
      { m: 30, label: "30 perc" },
      { m: 45, label: "45 perc" },
      { m: 60, label: "60 perc" },
      { m: 90, label: "90 perc" },
      { m: 120, label: "120 perc" }
    ];
    var btns = [];
    for (var i = 0; i < options.length; i++) {
      (function (opt) {
        btns.push({
          label: opt.label + (cur === opt.m ? " ✓" : ""),
          primary: cur === opt.m || (cur === 0 && opt.m === 30),
          onClick: function () {
            global.CsoroflixStorage.updateSettings({ sleepTimerMinutes: opt.m });
            global.CsoroflixPlayer.setSleepTimer(opt.m);
            global.CsoroflixSettings.applyVisualSettings();
            closeModal();
          }
        });
      })(options[i]);
    }
    showModal(
      "Elalvásidőzítő",
      "<p>Válassza ki, hány perc múlva álljon le automatikusan a lejátszás és sötétedjen el a képernyő (jelenlegi: <strong>" + (cur > 0 ? cur + " perc" : "Kikapcsolva") + "</strong>).</p>",
      btns
    );
  }

  function toggleKidsModeFromSidebar() {
    var prof = global.CsoroflixStorage.getActiveProfile();
    if (!prof.isChild) {
      var isDef = global.CsoroflixStorage.isDefaultPin && global.CsoroflixStorage.isDefaultPin();
      var lockDesc = isDef
        ? "Adja meg a 4 számjegyű PIN-kódot a gyerekzár lezárásához (beállít új kódot, vagy használja az alapértelmezett 0000-t):"
        : "Adja meg a beállított 4 számjegyű PIN-kódot a gyerekzár lezárásához:";
      promptPinAction("Gyerekzár lezárása", lockDesc, "LEZÁRÁS", true, function () {
        global.CsoroflixStorage.switchProfile("kids");
        unlockedCategoriesSession = {};
        global.CsoroflixSettings.applyVisualSettings();
        reloadCatalog();
        showModal(
          "Gyerekzár bekapcsolva",
          "<p>A katalógus mostantól csak a gyerekbarát (korhatár- és műfajszűrt) tartalmakat jeleníti meg. A feloldáshoz az imént megadott PIN-kód szükséges.</p>",
          [{ label: "RENDBEN", primary: true, onClick: closeModal }]
        );
      });
      return;
    }

    promptPinAction(
      "Gyerekzár feloldása",
      "Adja meg a 4 számjegyű PIN-kódot a gyerekzár kikapcsolásához és a felnőtt profilhoz való visszatéréshez:",
      "FELOLDÁS",
      false,
      function () {
        global.CsoroflixStorage.switchProfile("main");
        global.CsoroflixSettings.applyVisualSettings();
        reloadCatalog();
      }
    );
  }

  function initSidebar() {
    var navItems = document.querySelectorAll("#sidebarNav .nav-item");
    for (var i = 0; i < navItems.length; i++) {
      navItems[i].onclick = (function (btn) {
        return function () {
          closeMobileDrawer();
          var target = btn.getAttribute("data-nav");
          if (target === "exit") confirmExit();
          else if (target === "discord") openExternalUrl(DISCORD_URL);
          else if (target === "sleep") openSleepTimerModal();
          else if (target === "kids") toggleKidsModeFromSidebar();
          else navigate(target, {});
        };
      })(navItems[i]);
    }

    var menuBtn = document.getElementById("btnMobileMenu");
    var searchBtn = document.getElementById("btnMobileSearch");
    var backdrop = document.getElementById("drawerBackdrop");
    if (menuBtn) menuBtn.onclick = openMobileDrawer;
    if (searchBtn) searchBtn.onclick = function () { closeMobileDrawer(); navigate("search", {}); };
    if (backdrop) backdrop.onclick = closeMobileDrawer;
  }

  function checkResumePrompt() {
    var prof = global.CsoroflixStorage.getActiveProfile();
    if (!prof.history || !prof.history.length) return;
    var last = prof.history[0];
    if (last && last.position > 30 && (!last.duration || last.position / last.duration < 0.9)) {
      var mins = Math.floor(last.position / 60);
      showModal(
        "Filmnézés folytatása",
        "<p>Legutóbb a(z) <strong>" + escapeHtml(last.title) + "</strong> című filmet nézte (" + mins + " percnél járt). Szeretné folytatni?</p>",
        [
          {
            label: "FOLYTATÁS",
            primary: true,
            onClick: function () {
              closeModal();
              openMovieDetail(last.id, { autoPlay: true });
            }
          },
          { label: "KÉSŐBB", onClick: closeModal }
        ]
      );
    }
  }

  function getQueryParam(name) {
    try {
      var qs = (window.location && window.location.search) ? window.location.search.substring(1) : "";
      if (!qs) return "";
      var pairs = qs.split("&");
      for (var i = 0; i < pairs.length; i++) {
        var kv = pairs[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) {
          return decodeURIComponent(String(kv[1] || "").replace(/\+/g, " "));
        }
      }
    } catch (e) {}
    return "";
  }

  function syncResponsiveLayoutState() {
    var genuineTv = !!global.CSOROFLIX_IS_GENUINE_TV;
    var mobileNow = !genuineTv && global.innerWidth <= 1023;
    var prevMobile = !!global.CSOROFLIX_IS_MOBILE;
    var prevTv = !!global.CSOROFLIX_IS_TV;
    global.CSOROFLIX_IS_MOBILE = mobileNow;
    global.CSOROFLIX_IS_TV = genuineTv || !mobileNow;
    if ((prevMobile !== mobileNow || prevTv !== global.CSOROFLIX_IS_TV) && global.CsoroflixSettings) {
      global.CsoroflixSettings.applyVisualSettings();
    }
  }

  function boot() {
    syncResponsiveLayoutState();
    global.CsoroflixSettings.applyVisualSettings();
    initSidebar();
    updateClock();
    setInterval(updateClock, 30000);
    trackAnalyticsEvent("session", {});
    setInterval(function () { trackAnalyticsEvent("heartbeat", {}); }, 240000);

    var resizeTimer = null;
    if (global.addEventListener) {
      global.addEventListener("resize", function () {
        if (resizeTimer) clearTimeout(resizeTimer);
        resizeTimer = setTimeout(syncResponsiveLayoutState, 120);
      });
    }

    global.CsoroflixNav.setBackHandler(goBack);
    global.CsoroflixAndroidBack = goBack;
    global.CsoroflixAndroidPlayerKey = function (kc) {
      if (global.CsoroflixPlayer && global.CsoroflixPlayer.handlePlayerKey) {
        return global.CsoroflixPlayer.handlePlayerKey(kc);
      }
      return false;
    };
    global.CsoroflixAndroidMediaKey = function (kc) {
      global.CsoroflixPlayer.handleMediaKey(kc);
    };
    global.CsoroflixOnRemoteCommand = function (cmdJson) {
      try {
        var cmd = typeof cmdJson === "string" ? JSON.parse(cmdJson) : cmdJson;
        if (!cmd || !cmd.type) return;
        resetDimTimer();
        if (cmd.type === "play_movie" && cmd.movieId) {
          closeModal();
          if (global.CsoroflixPlayer.closePlayer) global.CsoroflixPlayer.closePlayer(true);
          else if (global.CsoroflixPlayer.isOpen && global.CsoroflixPlayer.isOpen()) global.CsoroflixPlayer.close();
          openMovieDetail(cmd.movieId, { autoPlay: true });
        } else if (cmd.type === "search") {
          closeModal();
          if (global.CsoroflixPlayer.closePlayer) global.CsoroflixPlayer.closePlayer(true);
          if (global.CsoroflixSearch && global.CsoroflixSearch.setQuery) {
            global.CsoroflixSearch.setQuery(cmd.query || "");
          }
          navigate("search", {});
        } else if (cmd.type === "media") {
          var act = cmd.action;
          if (act === "play_pause") {
            if (global.CsoroflixPlayer.togglePlayPause) global.CsoroflixPlayer.togglePlayPause();
            else global.CsoroflixPlayer.handleMediaKey(415);
          }
          else if (act === "rw30" && global.CsoroflixPlayer.seekRelative) global.CsoroflixPlayer.seekRelative(-30);
          else if (act === "rw10" && global.CsoroflixPlayer.seekRelative) global.CsoroflixPlayer.seekRelative(-10);
          else if (act === "ff10" && global.CsoroflixPlayer.seekRelative) global.CsoroflixPlayer.seekRelative(10);
          else if (act === "ff30" && global.CsoroflixPlayer.seekRelative) global.CsoroflixPlayer.seekRelative(30);
          else if (act === "next_source" && global.CsoroflixPlayer.nextSource) global.CsoroflixPlayer.nextSource();
          else if (act === "stop") {
            if (global.CsoroflixPlayer.closePlayer) global.CsoroflixPlayer.closePlayer(false);
            else if (global.CsoroflixPlayer.isOpen && global.CsoroflixPlayer.isOpen()) global.CsoroflixPlayer.close();
          }
        } else if (cmd.type === "nav") {
          var navAct = cmd.action;
          if (navAct === "up" || navAct === "down" || navAct === "left" || navAct === "right") {
            global.CsoroflixNav.move(navAct);
          } else if (navAct === "ok" && global.CsoroflixNav.activateFocused) {
            global.CsoroflixNav.activateFocused();
          } else if (navAct === "back") {
            goBack();
          } else if (navAct === "home") {
            closeModal();
            if (global.CsoroflixPlayer.closePlayer) global.CsoroflixPlayer.closePlayer(true);
            navigate("home", {});
          }
        }
        setTimeout(pushTvRemoteState, 80);
      } catch (e) {}
    };
    global.CsoroflixOnDeepRemotePair = function (pairJson) {
      try {
        var pair = typeof pairJson === "string" ? JSON.parse(pairJson) : pairJson;
        if (pair && pair.host && pair.code) {
          global.CSOROFLIX_PENDING_REMOTE_PAIR = pair;
          closeModal();
          if (global.CsoroflixPlayer.closePlayer) global.CsoroflixPlayer.closePlayer(true);
          navigate("remote", {});
        }
      } catch (e) {}
    };
    global.CsoroflixNav.setActivityHandler(resetDimTimer);
    global.CsoroflixNav.setPlayerKeyInterceptor(global.CsoroflixPlayer.handleNavKey);
    global.CsoroflixNav.setMediaKeyHandler(function (kc) {
      if (global.CsoroflixPlayer.handleMediaKey(kc)) return;
      if (kc === 403) navigate("search");
      else if (kc === 404) navigate("genres");
      else if (kc === 405) navigate("random");
      else if (kc === 406) navigate("favorites");
    });

    var sleepMins = global.CsoroflixStorage.getSettings().sleepTimerMinutes || 0;
    if (sleepMins > 0) global.CsoroflixPlayer.setSleepTimer(sleepMins);

    resetDimTimer();
    setInterval(pushTvRemoteState, 2000);
    setTimeout(hideSplashScreen, 2500);
    var qMovie = getQueryParam("movie");
    var qAddUrl = getQueryParam("addurl");
    var qTitle = getQueryParam("title");
    var qSearch = getQueryParam("search");
    var qRemH = getQueryParam("remote_h");
    var qRemP = getQueryParam("remote_p");
    var qRemC = getQueryParam("remote_c");
    if (qRemH && qRemC) {
      global.CSOROFLIX_PENDING_REMOTE_PAIR = { host: qRemH, port: parseInt(qRemP, 10) || 18457, code: qRemC };
      navigate("remote", {}, false);
    } else if (qMovie) {
      navigate("home", {}, false);
      setTimeout(function () { openMovieDetail(qMovie); }, 150);
    } else if (qAddUrl) {
      navigate("addmovie", { prefillUrl: qAddUrl, prefillTitle: qTitle }, false);
    } else if (qSearch && global.CsoroflixSearch && global.CsoroflixSearch.setQuery) {
      global.CsoroflixSearch.setQuery(qSearch);
      navigate("search", {}, false);
    } else {
      navigate("home", {}, false);
      setTimeout(checkResumePrompt, 350);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})(window);
