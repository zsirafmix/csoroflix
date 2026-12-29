/* CSOROFLIX - Videa Official Embed & PlayerAPI Controller (ES5) */
(function (global) {
  "use strict";

  var overlay = document.getElementById("playerOverlay");
  var frameHost = document.getElementById("playerFrameHost");
  var hudEl = document.getElementById("playerHud");
  var titleEl = document.getElementById("playerTitle");
  var metaEl = document.getElementById("playerSubtitleMeta");
  var badgesEl = document.getElementById("playerBadges");
  var timelineRow = document.getElementById("playerTimelineRow");
  var elapsedEl = document.getElementById("playerElapsed");
  var remainingEl = document.getElementById("playerRemaining");
  var timelineFill = document.getElementById("timelineFill");
  var errBox = document.getElementById("playerErrorBox");
  var errTitle = document.getElementById("playerErrorTitle");
  var errMsg = document.getElementById("playerErrorMsg");

  var btnToggle = document.getElementById("btnPlyToggle");
  var btnBack30 = document.getElementById("btnPlyBack30");
  var btnBack10 = document.getElementById("btnPlyBack10");
  var btnFwd10 = document.getElementById("btnPlyFwd10");
  var btnFwd30 = document.getElementById("btnPlyFwd30");
  var btnSource = document.getElementById("btnPlySource");
  var btnVideaSearch = document.getElementById("btnPlyVideaSearch");
  var btnZoom = document.getElementById("btnPlyZoom");
  var btnQuality = document.getElementById("btnPlyQuality");
  var btnAudio = document.getElementById("btnPlyAudio");
  var btnSleep = document.getElementById("btnPlySleep");
  var btnStop = document.getElementById("btnPlyStop");
  var btnTopZoom = document.getElementById("btnPlyTopZoom");
  var btnTopIframe = document.getElementById("btnPlyTopIframe");
  var btnTopSource = document.getElementById("btnPlyTopSource");
  var btnTopVideaSearch = document.getElementById("btnPlyTopVideaSearch");
  var btnTopBrowser = document.getElementById("btnPlyTopBrowser");
  var btnTopStop = document.getElementById("btnPlyTopStop");
  var topQuickActions = document.getElementById("playerTopQuickActions");
  var btnWakeHud = document.getElementById("playerHudWakeBtn");
  var btnNextSource = document.getElementById("btnPlyNextSource");
  var btnOpenBrowser = document.getElementById("btnPlyOpenBrowser");
  var btnErrVideaSearch = document.getElementById("btnPlyErrVideaSearch");
  var btnForceEmbed = document.getElementById("btnPlyForceEmbed");
  var btnRetry = document.getElementById("btnPlyRetry");
  var btnErrBack = document.getElementById("btnPlyErrBack");

  var SEALED_VIDEA_EMBED = "CSRX1:N7YuLw1NsnXUkrEbp5P9rw==:7cXLGa0LhbvYc/HcoAfFCMBQ/85lAhOUPOuRAUQtuus=:Hi2as520hRjAw061crBnsnxVvsqO1i1RZfo=";
  var SEALED_VIDEA_API = "CSRX1:WTCsw/ESxQ1EJICH/qKf+Q==:rmwEobAQl2ti0jfmkOF3uiieItqdqcsE0IPCNRbid8I=:C8/QXExeErOkM+LbMVoUjqvCuAgp46eFz40PDrzgNfeCX49um3dXI8gtTspqhPIm";
  var SEALED_WEB_FALLBACK = "CSRX1:9sjpUowmA1Ea0bIgF/cWNw==:8xCyqiUAdhmwb6jnLXZ1EVC8UJJ1Mtu2d0WeZ/kRMlQ=:vX+Noa97JRaTVkhjMAUDru9pIAmCx7+irQxIyRAxrJ2ruFvsvwLgwNVXWDUwb51QFP5gYYeK1QqCxQ==";

  function unsealUrl(tok) {
    if (global.CsoroflixCrypto) {
      try { return global.CsoroflixCrypto.decryptText(tok); } catch (e) {}
    }
    return "";
  }

  function isVideaSource(src) {
    if (!src) return false;
    var p = String(src.provider || "").toLowerCase();
    var u = String(src.embed_url || src.watch_url || "").toLowerCase();
    return p === "videa" || p === "videakid" || u.indexOf("videa.hu") !== -1 || u.indexOf("videakid.hu") !== -1;
  }

  function buildVideaSearchUrl(movie, src) {
    var title = movie ? (movie.hungarian_title || movie.title || movie.original_title || "") : "";
    title = String(title || "").replace(/^\s+|\s+$/g, "");
    if (!title) return "";
    var isKid = src && (String(src.provider || "").toLowerCase() === "videakid" || String(src.embed_url || src.watch_url || "").toLowerCase().indexOf("videakid.hu") !== -1);
    var host = isKid ? "https://videakid.hu/kereses/" : "https://videa.hu/kereses/";
    return host + encodeURIComponent(title);
  }

  function syncVideaSearchButtons(src) {
    var searchUrl = buildVideaSearchUrl(currentMovie, src);
    var showSearch = !!(searchUrl && (!src || isVideaSource(src)));
    var btns = [btnVideaSearch, btnTopVideaSearch, btnErrVideaSearch];
    for (var i = 0; i < btns.length; i++) {
      if (!btns[i]) continue;
      if (showSearch) btns[i].classList.remove("hidden");
      else btns[i].classList.add("hidden");
    }
  }

  function resolveWatchUrl(src) {
    if (!src) return "";
    var vcode = src.test_embed_vcode || src.vcode || "";
    var u = src.watch_url || src.embed_url || (vcode ? (unsealUrl(SEALED_VIDEA_EMBED) + encodeURIComponent(vcode)) : "");
    if (u.indexOf("//") === 0) u = "https:" + u;
    return u;
  }

  function launchExternalAndReturnToMenu(src) {
    var targetUrl = resolveWatchUrl(src);
    if (targetUrl) {
      openWatchInBrowser(targetUrl);
    }
    close();
  }

  function openWatchInBrowser(targetUrl) {
    if (!targetUrl) return;
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.openExternalUrl) {
      try {
        global.CsoroflixAndroid.openExternalUrl(targetUrl);
        return;
      } catch (e) {}
    }
    if (global.webOS && global.webOS.service && global.webOS.service.request) {
      global.webOS.service.request("luna://com.webos.applicationManager", {
        method: "launch",
        parameters: { id: "com.webos.app.browser", params: { target: targetUrl } },
        onFailure: function () {
          try { global.open(targetUrl, "_blank"); } catch (e) {}
        }
      });
    } else {
      try { global.open(targetUrl, "_blank"); } catch (e) {}
    }
  }

  var currentMovie = null;
  var sourceIdx = 0;
  var apiPlayer = null;
  var apiReady = false;
  var nativeVideoEl = null;
  var activeIframeEl = null;
  var activeIframeSource = null;
  var iframeElapsedSec = 0;
  var iframePlaying = true;
  var iframePaused = false;
  var iframeDurationSec = 0;
  var zoomMode = 0;
  var iframeInteractive = false;
  var apiScriptLoadedForKey = "";
  var hudTimer = null;
  var progressTimer = null;
  var sleepTimeoutId = null;
  var sleepEndTs = 0;
  var onCloseCallback = null;
  var activeResumeSeconds = 0;
  var forceLegacyVideaOnce = false;

  function getChromeMajorVersion() {
    var m = (navigator.userAgent || "").match(/Chrome\/(\d+)/i);
    return m ? parseInt(m[1], 10) : 0;
  }

  function isLegacyVideaBlockedEngine() {
    var ver = getChromeMajorVersion();
    return ver > 0 && ver < 68;
  }

  function isDirectVideoSource(src) {
    if (!src) return false;
    if (src.stream_type === "video") return true;
    var u = String(src.embed_url || src.watch_url || "").toLowerCase();
    return /\.(mp4|webm|m3u8)(\?|#|$)/.test(u);
  }

  function isVideaSource(src) {
    if (!src || isDirectVideoSource(src)) return false;
    if (src.provider === "indavideo" || src.provider === "youtube" || src.provider === "okru") return false;
    var u = String(src.embed_url || src.watch_url || "").toLowerCase();
    if (u.indexOf("indavideo.hu") !== -1 || u.indexOf("youtube.com") !== -1 || u.indexOf("youtu.be") !== -1 || u.indexOf("ok.ru") !== -1 || u.indexOf("odnoklassniki.ru") !== -1) return false;
    return true;
  }

  function formatTime(sec) {
    var s = Math.max(0, Math.floor(sec || 0));
    var h = Math.floor(s / 3600);
    var m = Math.floor((s % 3600) / 60);
    var r = s % 60;
    var mm = ("0" + m).slice(-2);
    var ss = ("0" + r).slice(-2);
    return h > 0 ? (h + ":" + mm + ":" + ss) : (mm + ":" + ss);
  }

  function setApiControlsVisible(supported) {
    var apiOnly = [btnQuality, btnAudio];
    for (var i = 0; i < apiOnly.length; i++) {
      if (apiOnly[i]) {
        if (supported) apiOnly[i].classList.remove("hidden");
        else apiOnly[i].classList.add("hidden");
      }
    }
    var alwaysUseful = [btnToggle, btnBack30, btnBack10, btnFwd10, btnFwd30, timelineRow];
    for (var j = 0; j < alwaysUseful.length; j++) {
      if (alwaysUseful[j]) {
        alwaysUseful[j].classList.remove("hidden");
      }
    }
    if (supported && apiPlayer && apiPlayer.getVersions && apiPlayer.getVersions().length > 1) {
      btnQuality.classList.remove("hidden");
    } else if (btnQuality) {
      btnQuality.classList.add("hidden");
    }
  }

  function applyZoomUi() {
    frameHost.classList.remove("player-zoom-1", "player-zoom-2");
    if (zoomMode === 1) frameHost.classList.add("player-zoom-1");
    else if (zoomMode === 2) frameHost.classList.add("player-zoom-2");
    var labels = ["Nagyítás: Alap", "Nagyítás: Közepes", "Nagyítás: Teljes"];
    var lbl = labels[zoomMode] || labels[0];
    if (btnZoom) btnZoom.textContent = lbl;
    if (btnTopZoom) btnTopZoom.textContent = lbl;
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.setVideoScaleMode) {
      try { global.CsoroflixAndroid.setVideoScaleMode(zoomMode); } catch (e) {}
    }
  }

  function cycleZoomMode() {
    zoomMode = (zoomMode + 1) % 3;
    applyZoomUi();
    try {
      if (!document.fullscreenElement && !document.webkitFullscreenElement) {
        if (overlay.requestFullscreen) overlay.requestFullscreen();
        else if (overlay.webkitRequestFullscreen) overlay.webkitRequestFullscreen();
      }
    } catch (e) {}
    showHud();
  }

  function hasNativeIframeCursor() {
    return !!(global.CsoroflixAndroid && global.CsoroflixAndroid.setIframeInteractiveMode);
  }

  function updateIframeToggleLabels() {
    var cursorLabel = hasNativeIframeCursor() ? "Belső kurzor" : "Belső vezérlés";
    if (btnTopIframe) {
      btnTopIframe.textContent = iframeInteractive ? "HUD vissza" : cursorLabel;
    }
    if (btnToggle && activeIframeEl && activeIframeSource && !isYouTubeEmbedUrl(activeIframeEl.src)) {
      btnToggle.textContent = iframeInteractive ? "HUD vissza" : cursorLabel;
    }
  }

  function setIframeInteractiveState(flag) {
    iframeInteractive = !!flag;
    updateIframeToggleLabels();
    if (global.CsoroflixNav && global.CsoroflixNav.setIframePassthrough) {
      global.CsoroflixNav.setIframePassthrough(iframeInteractive);
    }
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.setIframeInteractiveMode) {
      try { global.CsoroflixAndroid.setIframeInteractiveMode(iframeInteractive); } catch (e) {}
    }
    if (iframeInteractive) {
      if (hudTimer) { clearTimeout(hudTimer); hudTimer = null; }
      hudEl.classList.add("hud-hidden");
      if (btnWakeHud) btnWakeHud.classList.remove("hidden");
      try {
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      } catch (e0) {}
      if (activeIframeEl && activeIframeEl.focus) {
        try { activeIframeEl.focus(); } catch (e1) {}
      }
    }
  }

  function showHud() {
    hudEl.classList.remove("hud-hidden");
    if (btnWakeHud) btnWakeHud.classList.add("hidden");
    if (hudTimer) clearTimeout(hudTimer);
    var isIframe = overlay.classList.contains("iframe-mode");
    var hideDelay = isIframe ? 4500 : ((global.CsoroflixAndroid && !apiReady) ? 3500 : 5000);
    hudTimer = setTimeout(function () {
      if (errBox.classList.contains("hidden")) {
        hudEl.classList.add("hud-hidden");
        if (isIframe && btnWakeHud) {
          btnWakeHud.classList.remove("hidden");
        }
      }
    }, hideDelay);
  }

  function clearPlaybackTimers() {
    if (hudTimer) { clearTimeout(hudTimer); hudTimer = null; }
    if (progressTimer) { clearInterval(progressTimer); progressTimer = null; }
  }

  function replaceOrAppendQueryParam(url, key, val) {
    var re = new RegExp("([?&])" + key + "=[^&#]*", "i");
    if (re.test(url)) {
      return url.replace(re, "$1" + key + "=" + encodeURIComponent(val));
    }
    var hashIdx = url.indexOf("#");
    var base = hashIdx !== -1 ? url.slice(0, hashIdx) : url;
    var hash = hashIdx !== -1 ? url.slice(hashIdx) : "";
    return base + (base.indexOf("?") !== -1 ? "&" : "?") + key + "=" + encodeURIComponent(val) + hash;
  }

  function normalizeEmbedUrl(src, seekSeconds) {
    var vcode = src.test_embed_vcode || src.vcode || "";
    var url = src.embed_url || (unsealUrl(SEALED_VIDEA_EMBED) + encodeURIComponent(vcode));
    if (url.indexOf("//") === 0) url = "https:" + url;
    var seekVal = typeof seekSeconds === "number" ? Math.max(0, Math.floor(seekSeconds)) : (activeResumeSeconds > 10 ? Math.floor(activeResumeSeconds) : 0);
    if (url.indexOf("videa.hu") !== -1 || url.indexOf("videakid.hu") !== -1) {
      if (url.indexOf("autoplay=") === -1) url = replaceOrAppendQueryParam(url, "autoplay", "1");
      if (seekVal > 0) url = replaceOrAppendQueryParam(url, "t", String(seekVal));
    } else if (url.indexOf("indavideo.hu") !== -1) {
      if (url.indexOf("autostart=") === -1) url = replaceOrAppendQueryParam(url, "autostart", "1");
      if (seekVal > 0) url = replaceOrAppendQueryParam(url, "start", String(seekVal));
    } else if (url.indexOf("youtube.com") !== -1 || url.indexOf("youtu.be") !== -1) {
      if (url.indexOf("autoplay=") === -1) {
        url += (url.indexOf("?") !== -1 ? "&" : "?") + "autoplay=1&rel=0&playsinline=1";
      }
      if (url.indexOf("enablejsapi=") === -1) {
        url = replaceOrAppendQueryParam(url, "enablejsapi", "1");
      }
      if (seekVal > 0) {
        url = replaceOrAppendQueryParam(url, "start", String(seekVal));
      }
    } else if (url.indexOf("ok.ru") !== -1 || url.indexOf("odnoklassniki.ru") !== -1) {
      if (url.indexOf("autoplay=") === -1) url = replaceOrAppendQueryParam(url, "autoplay", "1");
    }
    return url;
  }

  function showError(title, message, opts) {
    opts = opts || {};
    errTitle.textContent = title || "Lejátszási hiba";
    errMsg.textContent = message || "A videóforrás jelenleg nem indítható el.";
    var hasNext = currentMovie && currentMovie.sources && currentMovie.sources.length > 1;
    if (hasNext && !opts.hideNext) btnNextSource.classList.remove("hidden");
    else btnNextSource.classList.add("hidden");

    if (opts.showBrowserLaunch && btnOpenBrowser) btnOpenBrowser.classList.remove("hidden");
    else if (btnOpenBrowser) btnOpenBrowser.classList.add("hidden");

    if (opts.showForceEmbed && btnForceEmbed) btnForceEmbed.classList.remove("hidden");
    else if (btnForceEmbed) btnForceEmbed.classList.add("hidden");

    if (opts.hideRetry) btnRetry.classList.add("hidden");
    else btnRetry.classList.remove("hidden");

    errBox.classList.remove("hidden");
    global.CsoroflixNav.setScope("#playerErrorBox");
    global.CsoroflixNav.ensureFocus();
  }

  function updateApiProgressUI() {
    if (!apiReady || !apiPlayer) return;
    var cur = Number(apiPlayer.getCurrentTime() || 0);
    var dur = Number(apiPlayer.getDuration() || 0);
    elapsedEl.textContent = formatTime(cur);
    remainingEl.textContent = dur > 0 ? "-" + formatTime(Math.max(0, dur - cur)) : "--:--";
    timelineFill.style.width = (dur > 0 ? Math.min(100, (cur / dur) * 100) : 0) + "%";
    btnToggle.textContent = apiPlayer.isPlaying() ? "SZÜNET" : "LEJÁTSZÁS";
    if (currentMovie) {
      global.CsoroflixStorage.savePlaybackPosition(currentMovie, cur, dur);
    }
  }

  function startSource(resumeSec) {
    clearPlaybackTimers();
    errBox.classList.add("hidden");
    apiPlayer = null;
    apiReady = false;
    nativeVideoEl = null;
    setApiControlsVisible(false);

    var sources = (currentMovie && currentMovie.sources) ? currentMovie.sources : [];
    if (!sources.length) {
      showError("Nincs elérhető forrás", "Ehhez a filmhez jelenleg nem található aktív videóforrás.");
      return;
    }
    if (sourceIdx >= sources.length) sourceIdx = 0;
    var src = sources[sourceIdx];
    activeResumeSeconds = resumeSec || 0;

    var rawLabel = String(src.label || "Videa")
      .replace(/\s*\(\s*ismeretlen\s*(?:,\s*ismeretlen\s*)?\)/ig, "")
      .replace(/\(\s*,\s*/g, "(")
      .replace(/\s+$/g, "");
    titleEl.textContent = currentMovie.hungarian_title || currentMovie.title || "Film";
    metaEl.textContent = "Forrás " + (sourceIdx + 1) + "/" + sources.length + " • " + (rawLabel || "Videa") +
      (currentMovie.demo ? " • MINTAADATBÁZIS (teszt beágyazás)" : "") +
      (!isDirectVideoSource(src) && (global.CsoroflixAndroid || global.CSOROFLIX_IS_TV)
        ? (hasNativeIframeCursor() ? " • Belső gombokhoz: Belső kurzor (vagy nyilak)" : " • Belső gombokhoz: Belső vezérlés / Böngészőben")
        : "");
    var badgeHtml = "";
    if (src.quality && String(src.quality).toLowerCase() !== "ismeretlen") {
      badgeHtml += '<span class="pill">' + src.quality + '</span>';
    }
    if (src.language && String(src.language).toLowerCase() !== "ismeretlen") {
      badgeHtml += '<span class="pill">' + src.language + '</span>';
    }
    badgesEl.innerHTML = badgeHtml;

    if (sources.length > 1) btnSource.classList.remove("hidden");
    else btnSource.classList.add("hidden");
    syncVideaSearchButtons(src);

    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      showError("Nincs internetkapcsolat", "A videó lejátszásához aktív internetkapcsolat szükséges.");
      return;
    }

    frameHost.innerHTML = "";

    if (isDirectVideoSource(src)) {
      if (global.CsoroflixAndroid && global.CsoroflixAndroid.playNativeVideo) {
        var sleepMin = global.CsoroflixStorage.getSettings().sleepTimerMinutes || 0;
        var streamUrl = src.embed_url || src.watch_url;
        global.CsoroflixOnNativeVideoResult = function (mId, posSec, durSec, isCompleted) {
          if (currentMovie && mId === currentMovie.id) {
            global.CsoroflixStorage.savePlaybackPosition(currentMovie, posSec, durSec);
            if (isCompleted) {
              global.CsoroflixStorage.markWatched(currentMovie.id, currentMovie.runtime || Math.round(durSec / 60));
            }
          }
          close();
        };
        global.CsoroflixAndroid.playNativeVideo(
          currentMovie.id,
          streamUrl,
          currentMovie.hungarian_title || currentMovie.title || "CSOROFLIX",
          Math.floor(activeResumeSeconds || 0),
          sleepMin
        );
        return;
      }
      mountNativeVideo(src);
      showHud();
      return;
    }

    if (!isVideaSource(src)) {
      mountStandardIframe(src);
      showHud();
      return;
    }

    if (isLegacyVideaBlockedEngine() && !forceLegacyVideaOnce) {
      launchExternalAndReturnToMenu(src);
      return;
    }
    forceLegacyVideaOnce = false;

    var settings = global.CsoroflixStorage.getSettings();
    var apiKey = (settings.playerApiKey || "").replace(/^\s+|\s+$/g, "");
    var vcode = src.test_embed_vcode || src.vcode;

    if (apiKey && (global.location.protocol === "http:" || global.location.protocol === "https:")) {
      frameHost.innerHTML = '<div id="csoroflixVideaApiMount" style="width:100%;height:100%;"></div>';
      var mountPlayer = function () {
        try {
          apiPlayer = new global.VIDEA.VideaPlayer({
            divToLoad: "csoroflixVideaApiMount",
            width: "100%",
            height: "100%",
            videoId: vcode,
            events: {
              onReady: function (player) {
                apiReady = true;
                overlay.classList.remove("iframe-mode");
                setApiControlsVisible(true);
                if (player.disablePlayerUI) player.disablePlayerUI();
                if (player.disableAutoplayNext) player.disableAutoplayNext();
                if (activeResumeSeconds > 10 && player.seekTo) {
                  player.seekTo(activeResumeSeconds);
                }
                player.playVideo();
                progressTimer = setInterval(updateApiProgressUI, 2000);
                global.CsoroflixNav.setScope("#playerOverlay");
                global.CsoroflixNav.focusById("ply-toggle");
              },
              onStateChange: function (ev) {
                var st = ev && (ev.data !== undefined ? ev.data : ev.state);
                if (st === 0 || st === "ended" || ev === 0) {
                  if (currentMovie) {
                    var dMin = currentMovie.runtime || Math.round(((apiPlayer && apiPlayer.getDuration) ? apiPlayer.getDuration() : 0) / 60);
                    global.CsoroflixStorage.markWatched(currentMovie.id, dMin);
                  }
                  close();
                }
              },
              onKeyError: function () {
                // Gracefully fall back to standard official embed without broken API controls
                apiReady = false;
                apiPlayer = null;
                setApiControlsVisible(false);
                mountStandardIframe(src);
              }
            }
          });
        } catch (err) {
          mountStandardIframe(src);
        }
      };

      if (global.VIDEA && global.VIDEA.VideaPlayer && apiScriptLoadedForKey === apiKey) {
        mountPlayer();
      } else {
        global.csoroflixPlayerApiReadyCallback = function () {
          apiScriptLoadedForKey = apiKey;
          mountPlayer();
        };
        var sc = document.createElement("script");
        sc.src = unsealUrl(SEALED_VIDEA_API) + "?key=" + encodeURIComponent(apiKey) + "&callback=csoroflixPlayerApiReadyCallback";
        sc.onerror = function () {
          mountStandardIframe(src);
        };
        document.head.appendChild(sc);
      }
    } else {
      mountStandardIframe(src);
    }

    showHud();
  }

  function isYouTubeEmbedUrl(u) {
    var s = String(u || "").toLowerCase();
    return s.indexOf("youtube.com") !== -1 || s.indexOf("youtu.be") !== -1;
  }

  function updateIframeTimelineUI() {
    var dur = iframeDurationSec > 0 ? iframeDurationSec : ((currentMovie && currentMovie.runtime) ? currentMovie.runtime * 60 : 0);
    if (elapsedEl) elapsedEl.textContent = formatTime(iframeElapsedSec);
    if (remainingEl) remainingEl.textContent = dur > 0 ? "-" + formatTime(Math.max(0, dur - iframeElapsedSec)) : "--:--";
    if (timelineFill) timelineFill.style.width = (dur > 0 ? Math.min(100, (iframeElapsedSec / dur) * 100) : 0) + "%";
    if (btnToggle) {
      if (activeIframeEl && activeIframeSource && !isYouTubeEmbedUrl(activeIframeEl.src)) {
        updateIframeToggleLabels();
      } else {
        btnToggle.textContent = iframePaused ? "LEJÁTSZÁS" : "SZÜNET";
      }
    }
  }

  function sendYouTubeCommand(func, args) {
    if (!activeIframeEl || !activeIframeEl.contentWindow) return false;
    try {
      activeIframeEl.contentWindow.postMessage(JSON.stringify({
        event: "command",
        func: func,
        args: args || []
      }), "*");
      return true;
    } catch (e) {
      return false;
    }
  }

  function mountStandardIframe(src) {
    setApiControlsVisible(false);
    overlay.classList.add("iframe-mode");
    if (topQuickActions) topQuickActions.classList.remove("hidden");
    if (btnTopIframe) btnTopIframe.classList.add("tv-btn-primary");
    setIframeInteractiveState(false);
    if (btnTopSource) {
      if (currentMovie && currentMovie.sources && currentMovie.sources.length > 1) btnTopSource.classList.remove("hidden");
      else btnTopSource.classList.add("hidden");
    }
    frameHost.innerHTML = "";
    var iframe = document.createElement("iframe");
    var embedUrl = normalizeEmbedUrl(src);
    iframe.src = embedUrl;
    iframe.setAttribute("allowfullscreen", "allowfullscreen");
    iframe.setAttribute("webkitallowfullscreen", "webkitallowfullscreen");
    iframe.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    iframe.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share; fullscreen");
    iframe.onerror = function () {
      launchExternalAndReturnToMenu(src);
    };
    frameHost.appendChild(iframe);
    activeIframeEl = iframe;
    activeIframeSource = src;
    iframeElapsedSec = activeResumeSeconds || 0;
    iframeDurationSec = (currentMovie && currentMovie.runtime) ? currentMovie.runtime * 60 : 0;
    iframePaused = false;
    iframePlaying = true;
    updateIframeTimelineUI();
    applyZoomUi();

    global.CsoroflixStorage.savePlaybackPosition(currentMovie, iframeElapsedSec, iframeDurationSec);
    progressTimer = setInterval(function () {
      if (!iframePaused) {
        iframeElapsedSec += 5;
        if (iframeDurationSec > 0 && iframeElapsedSec > iframeDurationSec) {
          iframeElapsedSec = iframeDurationSec;
        }
        updateIframeTimelineUI();
        if (iframeElapsedSec % 15 === 0) {
          global.CsoroflixStorage.savePlaybackPosition(currentMovie, iframeElapsedSec, iframeDurationSec);
        }
      }
    }, 5000);

    global.CsoroflixNav.setScope("#playerOverlay");
    if (!global.CSOROFLIX_IS_MOBILE) {
      if (!global.CsoroflixNav.focusById("ply-top-iframe")) {
        global.CsoroflixNav.focusById("ply-top-zoom");
      }
    }
    showHud();
  }

  function mountNativeVideo(src) {
    overlay.classList.remove("iframe-mode");
    if (topQuickActions) topQuickActions.classList.add("hidden");
    if (btnTopIframe) btnTopIframe.classList.remove("tv-btn-primary");
    frameHost.innerHTML = "";
    var vid = document.createElement("video");
    vid.style.width = "100%";
    vid.style.height = "100%";
    vid.style.background = "#000000";
    vid.style.objectFit = "contain";
    vid.src = src.embed_url || src.watch_url;
    vid.autoplay = true;
    vid.preload = "auto";
    vid.controls = false;
    vid.setAttribute("playsinline", "playsinline");
    nativeVideoEl = vid;

    // Wrap native <video> with the same controller interface used by PlayerAPI
    apiPlayer = {
      playVideo: function () {
        var p = vid.play();
        if (p && typeof p.catch === "function") p.catch(function () {});
      },
      pauseVideo: function () { vid.pause(); },
      isPlaying: function () { return !vid.paused && !vid.ended; },
      seekTo: function (s) {
        try { vid.currentTime = Math.max(0, s); } catch (e) {}
      },
      getCurrentTime: function () { return vid.currentTime || 0; },
      getDuration: function () { return isFinite(vid.duration) ? vid.duration : 0; },
      mute: function () { vid.muted = true; },
      unMute: function () { vid.muted = false; },
      getVersions: function () { return []; }
    };
    apiReady = true;
    setApiControlsVisible(true);

    vid.onloadedmetadata = function () {
      if (activeResumeSeconds > 10 && isFinite(vid.duration) && activeResumeSeconds < vid.duration) {
        vid.currentTime = activeResumeSeconds;
      }
      updateApiProgressUI();
    };
    vid.onplay = updateApiProgressUI;
    vid.onpause = updateApiProgressUI;
    vid.onended = function () {
      if (currentMovie) {
        global.CsoroflixStorage.markWatched(currentMovie.id, currentMovie.runtime || Math.round((vid.duration || 0) / 60));
      }
      close();
    };
    vid.onerror = function () {
      launchExternalAndReturnToMenu(src);
    };
    frameHost.appendChild(vid);
    try {
      var p = vid.play();
      if (p && typeof p.catch === "function") p.catch(function () {});
    } catch (e) {}
    progressTimer = setInterval(updateApiProgressUI, 2000);
    global.CsoroflixNav.setScope("#playerOverlay");
    global.CsoroflixNav.focusById("ply-toggle");
  }

  function open(movie, startSourceIndex, resumeSeconds, onClose) {
    currentMovie = movie;
    sourceIdx = startSourceIndex || 0;
    if (startSourceIndex === undefined || startSourceIndex === null) {
      var list = (movie && movie.sources) ? movie.sources : [];
      if (list[sourceIdx] && list[sourceIdx].status === "unavailable") {
        for (var si = 0; si < list.length; si++) {
          if (list[si] && list[si].status !== "unavailable") {
            sourceIdx = si;
            break;
          }
        }
      }
    }
    onCloseCallback = onClose || null;
    zoomMode = 0;
    applyZoomUi();
    setIframeInteractiveState(false);

    global.CsoroflixCatalog.pauseBackgroundTasks();
    global.CsoroflixNav.pushFocus();
    overlay.classList.remove("hidden");
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.setPlayerOverlayState) {
      try { global.CsoroflixAndroid.setPlayerOverlayState(true); } catch (e) {}
    }
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.enterPlayerFullscreen) {
      try { global.CsoroflixAndroid.enterPlayerFullscreen(); } catch (e) {}
    }
    try {
      if (overlay.requestFullscreen) overlay.requestFullscreen();
      else if (overlay.webkitRequestFullscreen) overlay.webkitRequestFullscreen();
    } catch (e) {}
    startSource(resumeSeconds || 0);
  }

  function close(skipOnClose) {
    clearPlaybackTimers();
    if (nativeVideoEl) {
      try { nativeVideoEl.pause(); nativeVideoEl.removeAttribute("src"); nativeVideoEl.load(); } catch (e) {}
      nativeVideoEl = null;
    }
    activeIframeEl = null;
    activeIframeSource = null;
    zoomMode = 0;
    applyZoomUi();
    setIframeInteractiveState(false);
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.setPlayerOverlayState) {
      try { global.CsoroflixAndroid.setPlayerOverlayState(false); } catch (e) {}
    }
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.exitPlayerFullscreen) {
      try { global.CsoroflixAndroid.exitPlayerFullscreen(); } catch (e) {}
    }
    try {
      if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen();
      else if (document.webkitFullscreenElement && document.webkitExitFullscreen) document.webkitExitFullscreen();
    } catch (e) {}
    frameHost.innerHTML = "";
    apiPlayer = null;
    apiReady = false;
    errBox.classList.add("hidden");
    overlay.classList.add("hidden");
    overlay.classList.remove("iframe-mode");
    if (topQuickActions) topQuickActions.classList.add("hidden");
    if (btnTopIframe) btnTopIframe.classList.remove("tv-btn-primary");
    if (btnWakeHud) btnWakeHud.classList.add("hidden");
    try {
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    } catch (e) {}
    global.CsoroflixCatalog.resumeBackgroundTasks();
    global.CsoroflixNav.setScope(null);
    if (!global.CsoroflixNav.popFocus()) {
      global.CsoroflixNav.ensureFocus();
    }
    if (!skipOnClose && onCloseCallback) onCloseCallback();
  }

  function setSleepTimer(minutes) {
    if (sleepTimeoutId) {
      clearTimeout(sleepTimeoutId);
      sleepTimeoutId = null;
    }
    var badge = document.getElementById("sleepTimerBadge");
    var navLbl = document.getElementById("navSleepLabel");
    var navBtn = document.getElementById("navSleepBtn");
    if (!minutes || minutes <= 0) {
      sleepEndTs = 0;
      if (badge) badge.classList.add("hidden");
      if (navLbl) navLbl.textContent = "Elalvásidőzítő";
      if (navBtn) navBtn.classList.remove("nav-sleep-on");
      return;
    }
    sleepEndTs = Date.now() + minutes * 60000;
    if (badge) {
      badge.textContent = "Alvásidőzítő: " + minutes + " perc";
      badge.classList.remove("hidden");
    }
    if (navLbl) navLbl.textContent = "Alvás: " + minutes + " perc";
    if (navBtn) navBtn.classList.add("nav-sleep-on");
    sleepTimeoutId = setTimeout(function () {
      sleepTimeoutId = null;
      sleepEndTs = 0;
      if (badge) badge.classList.add("hidden");
      if (navLbl) navLbl.textContent = "Elalvásidőzítő";
      if (navBtn) navBtn.classList.remove("nav-sleep-on");
      if (global.CsoroflixStorage) {
        global.CsoroflixStorage.updateSettings({ sleepTimerMinutes: 0 });
      }
      if (!overlay.classList.contains("hidden")) {
        close();
      }
      var dim = document.getElementById("dimmerOverlay");
      if (dim) dim.classList.remove("hidden");
    }, minutes * 60000);
  }

  // Bind HUD controls
  function togglePlayPause() {
    if (apiReady && apiPlayer) {
      showHud();
      if (apiPlayer.isPlaying()) apiPlayer.pauseVideo();
      else apiPlayer.playVideo();
      updateApiProgressUI();
      return;
    }
    if (activeIframeEl && activeIframeSource) {
      if (isYouTubeEmbedUrl(activeIframeEl.src)) {
        showHud();
        if (iframePaused) {
          sendYouTubeCommand("playVideo", []);
          iframePaused = false;
        } else {
          sendYouTubeCommand("pauseVideo", []);
          iframePaused = true;
        }
        updateIframeTimelineUI();
      } else {
        setIframeInteractiveState(!iframeInteractive);
        if (!iframeInteractive) {
          showHud();
        }
      }
    }
  }

  btnToggle.onclick = togglePlayPause;

  function seekDelta(delta) {
    showHud();
    if (apiReady && apiPlayer) {
      var cur = Number(apiPlayer.getCurrentTime() || 0);
      var dur = Number(apiPlayer.getDuration() || 0);
      var target = Math.max(0, cur + delta);
      if (dur > 0) target = Math.min(dur - 1, target);
      apiPlayer.seekTo(target);
      updateApiProgressUI();
      return;
    }
    if (activeIframeEl && activeIframeSource) {
      var durI = iframeDurationSec > 0 ? iframeDurationSec : ((currentMovie && currentMovie.runtime) ? currentMovie.runtime * 60 : 0);
      var targetI = Math.max(0, iframeElapsedSec + delta);
      if (durI > 0) targetI = Math.min(durI - 2, targetI);
      iframeElapsedSec = targetI;
      iframePaused = false;
      updateIframeTimelineUI();
      if (currentMovie) {
        global.CsoroflixStorage.savePlaybackPosition(currentMovie, iframeElapsedSec, durI);
      }
      if (isYouTubeEmbedUrl(activeIframeEl.src)) {
        sendYouTubeCommand("seekTo", [targetI, true]);
        sendYouTubeCommand("playVideo", []);
      } else {
        activeIframeEl.src = normalizeEmbedUrl(activeIframeSource, targetI);
      }
    }
  }

  btnBack30.onclick = function () { seekDelta(-30); };
  btnBack10.onclick = function () { seekDelta(-10); };
  btnFwd10.onclick = function () { seekDelta(10); };
  btnFwd30.onclick = function () { seekDelta(30); };
  if (btnZoom) btnZoom.onclick = cycleZoomMode;
  if (btnTopZoom) btnTopZoom.onclick = cycleZoomMode;
  if (btnTopIframe) {
    btnTopIframe.onclick = function () {
      setIframeInteractiveState(!iframeInteractive);
      if (!iframeInteractive) {
        showHud();
      }
    };
  }

  btnSource.onclick = function () {
    showHud();
    if (!currentMovie || !currentMovie.sources || currentMovie.sources.length <= 1) return;
    sourceIdx = (sourceIdx + 1) % currentMovie.sources.length;
    startSource(0);
  };

  btnQuality.onclick = function () {
    showHud();
    if (!apiReady || !apiPlayer || !apiPlayer.getVersions) return;
    var versions = apiPlayer.getVersions() || [];
    if (versions.length <= 1) return;
    var curName = apiPlayer.getSelectedVersion ? apiPlayer.getSelectedVersion() : "";
    var idx = 0;
    for (var i = 0; i < versions.length; i++) {
      if (versions[i].name === curName) {
        idx = (i + 1) % versions.length;
        break;
      }
    }
    apiPlayer.changeVersion(versions[idx].name);
    btnQuality.textContent = "Minőség: " + versions[idx].name;
  };

  btnAudio.onclick = function () {
    showHud();
    if (!apiReady || !apiPlayer) return;
    if (btnAudio.getAttribute("data-muted") === "1") {
      apiPlayer.unMute();
      btnAudio.setAttribute("data-muted", "0");
      btnAudio.textContent = "Némítás";
    } else {
      apiPlayer.mute();
      btnAudio.setAttribute("data-muted", "1");
      btnAudio.textContent = "Hang vissza";
    }
  };

  var sleepCycle = [0, 15, 30, 60, 90];
  var sleepIdx = 0;
  btnSleep.onclick = function () {
    showHud();
    sleepIdx = (sleepIdx + 1) % sleepCycle.length;
    var mins = sleepCycle[sleepIdx];
    setSleepTimer(mins);
    btnSleep.textContent = mins > 0 ? ("Alvásidőzítő: " + mins + "p") : "Alvásidőzítő: Ki";
  };

  btnStop.onclick = close;
  if (btnWakeHud) btnWakeHud.onclick = showHud;
  if (btnTopStop) btnTopStop.onclick = close;
  if (btnTopSource) {
    btnTopSource.onclick = function () {
      if (!currentMovie || !currentMovie.sources || currentMovie.sources.length <= 1) return;
      sourceIdx = (sourceIdx + 1) % currentMovie.sources.length;
      startSource(0);
    };
  }
  if (btnTopBrowser) {
    btnTopBrowser.onclick = function () {
      var sources = (currentMovie && currentMovie.sources) ? currentMovie.sources : [];
      var src = sources[sourceIdx] || sources[0];
      if (!src) return;
      var targetUrl = src.watch_url || src.embed_url || (unsealUrl(SEALED_VIDEA_EMBED) + encodeURIComponent(src.test_embed_vcode || src.vcode || ""));
      openWatchInBrowser(targetUrl);
    };
  }
  function handleOpenVideaSearch() {
    var sources = (currentMovie && currentMovie.sources) ? currentMovie.sources : [];
    var src = sources[sourceIdx] || sources[0] || null;
    var url = buildVideaSearchUrl(currentMovie, src);
    if (url) openWatchInBrowser(url);
  }
  if (btnVideaSearch) btnVideaSearch.onclick = handleOpenVideaSearch;
  if (btnTopVideaSearch) btnTopVideaSearch.onclick = handleOpenVideaSearch;
  if (btnErrVideaSearch) btnErrVideaSearch.onclick = handleOpenVideaSearch;
  btnErrBack.onclick = close;
  btnRetry.onclick = function () { startSource(activeResumeSeconds); };
  if (btnForceEmbed) {
    btnForceEmbed.onclick = function () {
      forceLegacyVideaOnce = true;
      startSource(activeResumeSeconds);
    };
  }
  if (btnOpenBrowser) {
    btnOpenBrowser.onclick = function () {
      var sources = (currentMovie && currentMovie.sources) ? currentMovie.sources : [];
      var src = sources[sourceIdx] || sources[0];
      if (!src) return;
      var targetUrl = src.watch_url || (unsealUrl(SEALED_VIDEA_EMBED) + encodeURIComponent(src.test_embed_vcode || src.vcode || ""));
      openWatchInBrowser(targetUrl);
    };
  }
  btnNextSource.onclick = function () {
    if (!currentMovie || !currentMovie.sources) return;
    sourceIdx = (sourceIdx + 1) % currentMovie.sources.length;
    startSource(0);
  };

  if (global.addEventListener) {
    global.addEventListener("message", function (ev) {
      if (overlay.classList.contains("hidden") || !ev || !ev.data) return;
      try {
        var msg = typeof ev.data === "string" ? JSON.parse(ev.data) : ev.data;
        if (!msg || typeof msg !== "object") return;
        var isEnded = (msg.event === "infoDelivery" && msg.info && msg.info.playerState === 0) ||
          (msg.event === "onStateChange" && (msg.info === 0 || msg.data === 0)) ||
          msg.event === "ended";
        if (isEnded) {
          if (currentMovie) {
            global.CsoroflixStorage.markWatched(currentMovie.id, currentMovie.runtime || 0);
          }
          close();
        }
      } catch (e) {}
    });
  }

  global.CsoroflixPlayer = {
    open: open,
    close: close,
    closePlayer: function (silent) {
      if (!overlay.classList.contains("hidden")) {
        close(!!silent);
      }
    },
    isOpen: function () { return !overlay.classList.contains("hidden"); },
    exitIframeInteractive: function () {
      if (overlay.classList.contains("hidden") || !iframeInteractive) return false;
      setIframeInteractiveState(false);
      showHud();
      global.CsoroflixNav.focusById("ply-top-iframe") || global.CsoroflixNav.ensureFocus();
      return true;
    },
    getCurrentMovieTitle: function () { return currentMovie ? (currentMovie.hungarian_title || currentMovie.title || "") : ""; },
    showHud: showHud,
    togglePlayPause: togglePlayPause,
    setSleepTimer: setSleepTimer,
    seekRelative: seekDelta,
    nextSource: function () {
      showHud();
      if (!currentMovie || !currentMovie.sources || currentMovie.sources.length <= 1) return false;
      sourceIdx = (sourceIdx + 1) % currentMovie.sources.length;
      startSource(0);
      return true;
    },
    handleNavKey: function (kc) {
      if (overlay.classList.contains("hidden") || !errBox.classList.contains("hidden")) return false;
      if (hudEl.classList.contains("hud-hidden")) {
        if (overlay.classList.contains("iframe-mode") && !apiReady) {
          if (hasNativeIframeCursor() && (kc === 37 || kc === 39 || kc === 40 || kc === 13)) {
            setIframeInteractiveState(true);
            return true;
          }
          showHud();
          global.CsoroflixNav.focusById("ply-top-iframe") || global.CsoroflixNav.focusById("ply-top-zoom") || global.CsoroflixNav.ensureFocus();
          return true;
        }
        showHud();
        if (kc === 37) {
          seekDelta(-10);
          global.CsoroflixNav.focusById("ply-back10");
          return true;
        }
        if (kc === 39) {
          seekDelta(10);
          global.CsoroflixNav.focusById("ply-fwd10");
          return true;
        }
        if (kc === 13) {
          if (apiReady && apiPlayer) {
            togglePlayPause();
            global.CsoroflixNav.focusById("ply-toggle");
          } else {
            global.CsoroflixNav.focusById("ply-top-iframe") || global.CsoroflixNav.focusById("ply-top-zoom") || global.CsoroflixNav.ensureFocus();
          }
          return true;
        }
        if (kc === 38) {
          global.CsoroflixNav.focusById("ply-top-zoom") || global.CsoroflixNav.ensureFocus();
          return true;
        }
        if (kc === 40) {
          global.CsoroflixNav.focusById("ply-fwd10") || global.CsoroflixNav.ensureFocus();
          return true;
        }
        global.CsoroflixNav.ensureFocus();
        return true;
      }
      return false;
    },
    handlePlayerKey: function (kc) {
      if (overlay.classList.contains("hidden")) return false;
      if (!errBox.classList.contains("hidden")) {
        showHud();
        if (kc === 37) return global.CsoroflixNav.move("left");
        if (kc === 38) return global.CsoroflixNav.move("up");
        if (kc === 39) return global.CsoroflixNav.move("right");
        if (kc === 40) return global.CsoroflixNav.move("down");
        if (kc === 13) return global.CsoroflixNav.activateFocused();
        return false;
      }
      if (hudEl.classList.contains("hud-hidden")) {
        return global.CsoroflixPlayer.handleNavKey(kc);
      }
      showHud();
      if (kc === 37) return global.CsoroflixNav.move("left");
      if (kc === 38) return global.CsoroflixNav.move("up");
      if (kc === 39) return global.CsoroflixNav.move("right");
      if (kc === 40) return global.CsoroflixNav.move("down");
      if (kc === 13) return global.CsoroflixNav.activateFocused();
      return false;
    },
    handleMediaKey: function (kc) {
      if (overlay.classList.contains("hidden")) return false;
      showHud();
      if (kc === 413) { close(); return true; }
      if (!apiReady || !apiPlayer) return true;
      if (kc === 415) apiPlayer.playVideo();
      else if (kc === 19) apiPlayer.pauseVideo();
      else if (kc === 412) seekDelta(-10);
      else if (kc === 417) seekDelta(10);
      return true;
    }
  };
})(window);
