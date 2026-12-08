/* CSOROFLIX LIVE - Virtual Thematic TV Channels & Synchronized EPG (ES5 compatible) */
(function (global) {
  "use strict";

  var liveTicker = null;

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatCountdown(totalSec) {
    var s = Math.max(0, Math.floor(totalSec || 0));
    var h = Math.floor(s / 3600);
    var m = Math.floor((s % 3600) / 60);
    var rem = s % 60;
    var pad = function (n) { return (n < 10 ? "0" : "") + n; };
    return (h > 0 ? (h + ":") : "") + pad(m) + ":" + pad(rem);
  }

  function formatClockHm(epochSec) {
    var d = new Date(epochSec * 1000);
    var h = d.getHours();
    var m = d.getMinutes();
    return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m;
  }

  function computeChannelState(ch, nowSec) {
    var progs = (ch && ch.programs) ? ch.programs : [];
    if (!progs.length) return null;
    var cycleDur = Math.max(1, ch.cycle_duration_sec || 5400);
    var anchor = ch.epoch_anchor_sec || 0;
    var offset = ((nowSec - anchor) % cycleDur + cycleDur) % cycleDur;

    var curIdx = 0;
    for (var i = 0; i < progs.length; i++) {
      if (offset >= progs[i].offset_start && offset < progs[i].offset_end) {
        curIdx = i;
        break;
      }
    }
    var cur = progs[curIdx];
    var next = progs[(curIdx + 1) % progs.length];
    var elapsedSec = Math.max(0, offset - cur.offset_start);
    var durSec = Math.max(1, cur.duration_sec || (cur.offset_end - cur.offset_start) || 5400);
    var remainingSec = Math.max(0, durSec - elapsedSec);
    var pct = Math.min(100, Math.max(0, Math.round((elapsedSec / durSec) * 100)));
    var curStartEpoch = nowSec - elapsedSec;
    var curEndEpoch = curStartEpoch + durSec;
    var nextEndEpoch = curEndEpoch + (next ? (next.duration_sec || 5400) : 5400);

    return {
      current: cur,
      next: next,
      elapsedSec: elapsedSec,
      remainingSec: remainingSec,
      durationSec: durSec,
      percent: pct,
      windowText: formatClockHm(curStartEpoch) + " – " + formatClockHm(curEndEpoch),
      nextWindowText: formatClockHm(curEndEpoch) + " – " + formatClockHm(nextEndEpoch)
    };
  }

  function stopTicker() {
    if (liveTicker) {
      clearInterval(liveTicker);
      liveTicker = null;
    }
  }

  function doctorBadgeText(docStatus) {
    if (docStatus === "tv_compatible") return "🔵 TV-kompatibilis";
    if (docStatus === "verified") return "🟢 Ellenőrzött";
    if (docStatus === "uncertain") return "🟡 Bizonytalan";
    if (docStatus === "unavailable") return "🔴 Nem elérhető";
    return "⚪ Ellenőrzés alatt";
  }

  function renderLiveView(container, helpers) {
    stopTicker();
    container.innerHTML = '<h1 class="page-title">CSOROFLIX LIVE – Virtuális TV-csatornák</h1><p class="info-text">Élő műsorrend betöltése...</p>';

    global.CsoroflixCatalog.fetchEndpoint("live_tv.json", { allowDemoFallback: true }, function (err, data) {
      if (err || !data || !Array.isArray(data.channels)) {
        container.innerHTML = '<h1 class="page-title">CSOROFLIX LIVE</h1><p class="info-text">Jelenleg nem tölthető be az élő műsorújság.</p>';
        return;
      }

      var prof = global.CsoroflixStorage.getActiveProfile();
      var channels = data.channels.filter(function (ch) {
        return !prof.isChild || !!ch.is_kids_safe;
      });

      if (!channels.length) {
        container.innerHTML = '<h1 class="page-title">CSOROFLIX LIVE</h1><p class="info-text">Az aktuális profilszűrőkkel nincs elérhető élő csatorna.</p>';
        return;
      }

      var cardsHtml = "";
      for (var i = 0; i < channels.length; i++) {
        var ch = channels[i];
        var st = computeChannelState(ch, Math.floor(Date.now() / 1000));
        if (!st) continue;
        var poster = st.current.poster_url || st.current.backdrop_url || "";
        cardsHtml +=
          '<div class="live-channel-card" data-live-ch-idx="' + i + '">' +
            '<div class="live-ch-poster-wrap">' +
              (poster ? '<img class="live-ch-poster" src="' + escapeHtml(poster) + '" alt="">' : '<div class="live-ch-poster live-ch-poster-ph">LIVE</div>') +
              '<span class="live-onair-pill">● ÉLŐ • CH ' + ch.number + '</span>' +
            '</div>' +
            '<div class="live-ch-body">' +
              '<div class="live-ch-top">' +
                '<div>' +
                  '<div class="live-ch-name">' + escapeHtml(ch.name) + '</div>' +
                  '<div class="live-ch-desc">' + escapeHtml(ch.description) + '</div>' +
                '</div>' +
                '<span class="pill live-doc-pill">' + doctorBadgeText(st.current.doctor_status) + '</span>' +
              '</div>' +
              '<div class="live-now-title" id="liveNowTitle-' + i + '">' + escapeHtml(st.current.title) +
                (st.current.year ? ' (' + escapeHtml(st.current.year) + ')' : '') + '</div>' +
              '<div class="live-epg-meta" id="liveEpgMeta-' + i + '">' +
                'Most (' + st.windowText + ') • Hátralévő: <strong>' + formatCountdown(st.remainingSec) + '</strong>' +
              '</div>' +
              '<div class="live-progress-track"><div class="live-progress-fill" id="liveProgFill-' + i + '" style="width:' + st.percent + '%;"></div></div>' +
              '<div class="live-next-line" id="liveNextLine-' + i + '">Következő (' + st.nextWindowText + '): <strong>' + escapeHtml(st.next ? st.next.title : "-") + '</strong></div>' +
              '<div class="live-ch-actions">' +
                '<button class="tv-btn tv-btn-primary focusable" data-live-play="' + i + '" data-focus-id="live-play-' + i + '">&#9654; BEKAPCSOLÁS ÉLŐBEN</button>' +
                '<button class="tv-btn focusable" data-live-epg="' + i + '" data-focus-id="live-epg-' + i + '">Műsorújság (' + ch.programs.length + ')</button>' +
              '</div>' +
            '</div>' +
          '</div>';
      }

      container.innerHTML =
        '<h1 class="page-title">CSOROFLIX LIVE – Virtuális TV-csatornák</h1>' +
        '<p class="info-text" style="margin-bottom:16px;">' + escapeHtml(data.sync_note || "Közös műsorrend alapján szinkronizált virtuális filmcsatornák a támogatott forrásokból.") + '</p>' +
        '<div class="live-channels-grid">' + cardsHtml + '</div>';

      function tuneChannel(idx) {
        var ch = channels[idx];
        var st = computeChannelState(ch, Math.floor(Date.now() / 1000));
        if (!st || !st.current) return;
        helpers.openMovieDetail(st.current.movie_id, {
          autoPlay: true,
          liveChannel: ch.name,
          liveStartSec: st.current.exact_sync_supported ? st.elapsedSec : 0
        });
      }

      function showEpgModal(idx) {
        var ch = channels[idx];
        var nowSec = Math.floor(Date.now() / 1000);
        var st = computeChannelState(ch, nowSec);
        if (!st) return;
        var listHtml = '<div style="display:flex;flex-direction:column;gap:8px;max-height:360px;overflow-y:auto;">';
        var curFoundIdx = 0;
        for (var p = 0; p < ch.programs.length; p++) {
          if (ch.programs[p].movie_id === st.current.movie_id) { curFoundIdx = p; break; }
        }
        var cursorEpoch = nowSec - st.elapsedSec;
        for (var k = 0; k < Math.min(8, ch.programs.length); k++) {
          var item = ch.programs[(curFoundIdx + k) % ch.programs.length];
          var endEpoch = cursorEpoch + (item.duration_sec || 5400);
          listHtml +=
            '<div style="padding:8px 10px;border-radius:8px;background:' + (k === 0 ? 'rgba(255,184,0,0.16)' : '#131B29') + ';border:1px solid ' + (k === 0 ? '#FFB800' : '#2C3A52') + ';">' +
              '<strong>' + (k === 0 ? '● ÉLŐ ' : '') + formatClockHm(cursorEpoch) + ' – ' + formatClockHm(endEpoch) + '</strong> • ' +
              escapeHtml(item.title) + ' <span style="color:#94A3B8;">(' + Math.round((item.duration_sec || 5400) / 60) + ' perc)</span>' +
            '</div>';
          cursorEpoch = endEpoch;
        }
        listHtml += '</div>';
        helpers.showModal(ch.name + " – Műsorújság", listHtml, [
          { label: "BEKAPCSOLÁS ÉLŐBEN", primary: true, onClick: function () { helpers.closeModal(); tuneChannel(idx); } },
          { label: "BEZÁRÁS", onClick: helpers.closeModal }
        ]);
      }

      var playBtns = container.querySelectorAll("[data-live-play]");
      for (var pb = 0; pb < playBtns.length; pb++) {
        playBtns[pb].onclick = (function (idx) {
          return function () { tuneChannel(idx); };
        })(parseInt(playBtns[pb].getAttribute("data-live-play"), 10));
      }
      var epgBtns = container.querySelectorAll("[data-live-epg]");
      for (var eb = 0; eb < epgBtns.length; eb++) {
        epgBtns[eb].onclick = (function (idx) {
          return function () { showEpgModal(idx); };
        })(parseInt(epgBtns[eb].getAttribute("data-live-epg"), 10));
      }

      liveTicker = setInterval(function () {
        if (!document.getElementById("liveProgFill-0")) {
          stopTicker();
          return;
        }
        var nowS = Math.floor(Date.now() / 1000);
        for (var i = 0; i < channels.length; i++) {
          var st = computeChannelState(channels[i], nowS);
          if (!st) continue;
          var titleEl = document.getElementById("liveNowTitle-" + i);
          var metaEl = document.getElementById("liveEpgMeta-" + i);
          var fillEl = document.getElementById("liveProgFill-" + i);
          var nextEl = document.getElementById("liveNextLine-" + i);
          if (titleEl) titleEl.textContent = st.current.title + (st.current.year ? (" (" + st.current.year + ")") : "");
          if (metaEl) metaEl.innerHTML = "Most (" + st.windowText + ") • Hátralévő: <strong>" + formatCountdown(st.remainingSec) + "</strong>";
          if (fillEl) fillEl.style.width = st.percent + "%";
          if (nextEl) nextEl.innerHTML = "Következő (" + st.nextWindowText + "): <strong>" + escapeHtml(st.next ? st.next.title : "-") + "</strong>";
        }
      }, 1000);

      global.CsoroflixNav.focusById("live-play-0");
    });
  }

  global.CsoroflixLive = {
    renderLiveView: renderLiveView,
    computeChannelState: computeChannelState,
    stopTicker: stopTicker,
    doctorBadgeText: doctorBadgeText
  };
})(window);
