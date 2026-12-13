/* CSOROFLIX Remote - LAN TV Discovery, QR/OTP Pairing & Phone Remote Controller (ES5 compatible) */
(function (global) {
  "use strict";

  var discoveredTvs = [];
  var pairedTv = null;
  var remoteStatusMsg = "";
  var webRelayHost = { room: "", secret: "", timerId: null };

  function getRelayEndpoint() {
    if (global.CsoroflixStorage && global.CsoroflixStorage.getSettings) {
      var u = global.CsoroflixStorage.getSettings().remoteRelayUrl;
      if (u) return u;
    }
    return "./api/remote-relay.php";
  }

  function startWebRelayReceiver(container, helpers) {
    if (webRelayHost.timerId) {
      clearInterval(webRelayHost.timerId);
      webRelayHost.timerId = null;
    }
    var relayBase = getRelayEndpoint();
    fetch(relayBase + "?action=create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tvName: "CSOROFLIX Web / Smart TV" })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok || !d.room || !d.secret) return;
      webRelayHost.room = d.room;
      webRelayHost.secret = d.secret;
      webRelayHost.timerId = setInterval(function () {
        var st = {
          isPlayerOpen: !!(global.CsoroflixPlayer && global.CsoroflixPlayer.isPlayerOpen && global.CsoroflixPlayer.isPlayerOpen()),
          title: (global.CsoroflixPlayer && global.CsoroflixPlayer.getCurrentMovieTitle) ? global.CsoroflixPlayer.getCurrentMovieTitle() : "",
          route: "web"
        };
        fetch(relayBase + "?action=poll&room=" + encodeURIComponent(webRelayHost.room), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ secret: webRelayHost.secret, state: st })
        }).then(function (pr) { return pr.json(); }).then(function (pd) {
          if (pd && Array.isArray(pd.commands)) {
            for (var i = 0; i < pd.commands.length; i++) {
              if (global.CsoroflixOnRemoteCommand) global.CsoroflixOnRemoteCommand(pd.commands[i]);
            }
          }
        }).catch(function () {});
      }, 1300);
      if (container && helpers) renderRemoteView(container, helpers);
    }).catch(function () {
      remoteStatusMsg = "Web Relay végpont nem érhető el ezen a statikus szerveren (" + relayBase + ").";
      if (container && helpers) renderRemoteView(container, helpers);
    });
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* ---- Compact ISO-18004 QR Code Generator (Byte mode, Versions 1-4, ECC Level L) ---- */
  var QR_SPECS = [
    null,
    { ver: 1, size: 21, dataBytes: 19, eccBytes: 7, align: [] },
    { ver: 2, size: 25, dataBytes: 34, eccBytes: 10, align: [18] },
    { ver: 3, size: 29, dataBytes: 55, eccBytes: 15, align: [22] },
    { ver: 4, size: 33, dataBytes: 80, eccBytes: 20, align: [26] },
    { ver: 5, size: 37, dataBytes: 108, eccBytes: 26, align: [30] }
  ];

  function gfMul(a, b) {
    var r = 0;
    for (var i = 0; i < 8; i++) {
      if ((b & 1) !== 0) r ^= a;
      var hi = a & 0x80;
      a = (a << 1) & 0xff;
      if (hi) a ^= 0x1d;
      b >>>= 1;
    }
    return r;
  }

  function rsGenerator(degree) {
    var gen = [1];
    for (var i = 0; i < degree; i++) {
      var factor = [1, 1];
      var root = 1;
      for (var k = 0; k < i; k++) root = gfMul(root, 2);
      factor[1] = root;
      var next = new Array(gen.length + 1);
      for (var n = 0; n < next.length; n++) next[n] = 0;
      for (var a = 0; a < gen.length; a++) {
        next[a] ^= gfMul(gen[a], factor[0]);
        next[a + 1] ^= gfMul(gen[a], factor[1]);
      }
      gen = next;
    }
    return gen;
  }

  function rsRemainder(data, eccLen) {
    var gen = rsGenerator(eccLen);
    var rem = new Array(eccLen);
    for (var i = 0; i < eccLen; i++) rem[i] = 0;
    for (var d = 0; d < data.length; d++) {
      var factor = data[d] ^ rem[0];
      for (var r = 0; r < eccLen - 1; r++) rem[r] = rem[r + 1];
      rem[eccLen - 1] = 0;
      for (var g = 0; g < eccLen; g++) {
        rem[g] ^= gfMul(gen[g + 1], factor);
      }
    }
    return rem;
  }

  function encodeQrMatrix(text) {
    var bytes = [];
    for (var i = 0; i < text.length; i++) bytes.push(text.charCodeAt(i) & 0xff);
    var spec = null;
    for (var v = 1; v < QR_SPECS.length; v++) {
      if (bytes.length + 2 <= QR_SPECS[v].dataBytes) {
        spec = QR_SPECS[v];
        break;
      }
    }
    if (!spec) return null;

    var bits = [];
    function pushBits(val, count) {
      for (var b = count - 1; b >= 0; b--) bits.push((val >>> b) & 1);
    }
    pushBits(4, 4); // Byte mode indicator
    pushBits(bytes.length, 8);
    for (var j = 0; j < bytes.length; j++) pushBits(bytes[j], 8);
    var capBits = spec.dataBytes * 8;
    for (var t = 0; t < 4 && bits.length < capBits; t++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);
    var codewords = [];
    for (var k = 0; k < bits.length; k += 8) {
      var cw = 0;
      for (var bi = 0; bi < 8; bi++) cw = (cw << 1) | bits[k + bi];
      codewords.push(cw);
    }
    var padToggle = 0;
    while (codewords.length < spec.dataBytes) {
      codewords.push(padToggle % 2 === 0 ? 0xec : 0x11);
      padToggle++;
    }
    var ecc = rsRemainder(codewords, spec.eccBytes);
    var fullBytes = codewords.concat(ecc);

    var sz = spec.size;
    var mat = [];
    var isFunc = [];
    for (var r = 0; r < sz; r++) {
      mat[r] = [];
      isFunc[r] = [];
      for (var c = 0; c < sz; c++) {
        mat[r][c] = 0;
        isFunc[r][c] = false;
      }
    }

    function setFunc(r, c, val) {
      if (r < 0 || c < 0 || r >= sz || c >= sz) return;
      mat[r][c] = val ? 1 : 0;
      isFunc[r][c] = true;
    }

    function drawFinder(top, left) {
      for (var dy = -1; dy <= 7; dy++) {
        for (var dx = -1; dx <= 7; dx++) {
          var rr = top + dy;
          var cc = left + dx;
          if (rr < 0 || cc < 0 || rr >= sz || cc >= sz) continue;
          var on = (dy >= 0 && dy <= 6 && dx >= 0 && dx <= 6) &&
            (dy === 0 || dy === 6 || dx === 0 || dx === 6 || (dy >= 2 && dy <= 4 && dx >= 2 && dx <= 4));
          setFunc(rr, cc, on);
        }
      }
    }

    drawFinder(0, 0);
    drawFinder(0, sz - 7);
    drawFinder(sz - 7, 0);

    for (var a = 8; a < sz - 8; a++) {
      setFunc(6, a, a % 2 === 0);
      setFunc(a, 6, a % 2 === 0);
    }
    setFunc(sz - 8, 8, true);

    if (spec.align.length) {
      var al = spec.align[0];
      for (var ady = -2; ady <= 2; ady++) {
        for (var adx = -2; adx <= 2; adx++) {
          var aOn = Math.max(Math.abs(ady), Math.abs(adx)) !== 1;
          setFunc(al + ady, al + adx, aOn);
        }
      }
    }

    for (var f = 0; f < 9; f++) {
      if (f !== 6) {
        setFunc(8, f, false);
        setFunc(f, 8, false);
      }
    }
    for (var f2 = sz - 8; f2 < sz; f2++) {
      setFunc(8, f2, false);
      setFunc(f2, 8, false);
    }

    // Place data + ECC bits with mask 0 ((r + c) % 2 == 0)
    var bitIdx = 0;
    var totalBits = fullBytes.length * 8;
    var upward = true;
    for (var col = sz - 1; col >= 1; col -= 2) {
      if (col === 6) col = 5;
      for (var step = 0; step < sz; step++) {
        var row = upward ? (sz - 1 - step) : step;
        for (var off = 0; off < 2; off++) {
          var cc = col - off;
          if (!isFunc[row][cc]) {
            var bit = 0;
            if (bitIdx < totalBits) {
              bit = (fullBytes[bitIdx >>> 3] >>> (7 - (bitIdx & 7))) & 1;
              bitIdx++;
            }
            if (((row + cc) & 1) === 0) bit ^= 1;
            mat[row][cc] = bit;
          }
        }
      }
      upward = !upward;
    }

    // Format info for ECC-L (01) + Mask 0 (000) -> BCH (15,5) masked with 0x5412 = 0x77C4
    var fmt = 0x77c4;
    for (var fi = 0; fi < 15; fi++) {
      var bVal = (fmt >>> fi) & 1;
      if (fi < 6) setFunc(fi, 8, bVal);
      else if (fi < 8) setFunc(fi + 1, 8, bVal);
      else setFunc(sz - 15 + fi, 8, bVal);

      if (fi < 8) setFunc(8, sz - 1 - fi, bVal);
      else if (fi < 9) setFunc(8, 15 - fi, bVal);
      else setFunc(8, 14 - fi, bVal);
    }
    return mat;
  }

  function renderQrSvg(text, pxSize) {
    var mat = encodeQrMatrix(text);
    if (!mat) return "";
    var sz = mat.length;
    var quiet = 3;
    var full = sz + quiet * 2;
    var d = "";
    for (var r = 0; r < sz; r++) {
      for (var c = 0; c < sz; c++) {
        if (mat[r][c]) {
          d += "M" + (c + quiet) + "," + (r + quiet) + "h1v1h-1z";
        }
      }
    }
    return '<svg xmlns="http://www.w3.org/2000/svg" width="' + pxSize + '" height="' + pxSize + '" viewBox="0 0 ' + full + ' ' + full + '" shape-rendering="crispEdges">' +
      '<rect width="' + full + '" height="' + full + '" fill="#FFFFFF" rx="2"/>' +
      '<path d="' + d + '" fill="#0C111B"/>' +
      '</svg>';
  }

  function loadSavedPairedTv() {
    if (pairedTv) return pairedTv;
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.getSavedRemoteTvJson) {
      try {
        var raw = global.CsoroflixAndroid.getSavedRemoteTvJson();
        if (raw) pairedTv = JSON.parse(raw);
      } catch (e) {}
    } else if (global.CsoroflixStorage && global.CsoroflixStorage.cacheGet) {
      var webSaved = global.CsoroflixStorage.cacheGet("web_remote_paired_tv", 86400000);
      if (webSaved) pairedTv = webSaved;
    }
    return pairedTv;
  }

  function savePairedTv(tvObj) {
    pairedTv = tvObj;
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.saveRemoteTvJson) {
      try {
        global.CsoroflixAndroid.saveRemoteTvJson(tvObj ? JSON.stringify(tvObj) : "");
      } catch (e) {}
    } else if (global.CsoroflixStorage && global.CsoroflixStorage.cacheSet) {
      global.CsoroflixStorage.cacheSet("web_remote_paired_tv", tvObj || null);
    }
  }

  function sendCommandToTv(cmdObj) {
    var tv = loadSavedPairedTv();
    var st = document.getElementById("remControlStatus");
    if (!tv) {
      remoteStatusMsg = "Nincs párosított TV.";
      if (st) st.textContent = remoteStatusMsg;
      return;
    }
    if (st) st.textContent = "Parancs küldése a TV-re...";
    if (tv.mode === "relay" && tv.room) {
      var relayBase = getRelayEndpoint();
      fetch(relayBase + "?action=send&room=" + encodeURIComponent(tv.room), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command: cmdObj })
      }).then(function (r) { return r.text(); }).then(function (txt) {
        if (global.CsoroflixOnRemoteAck) global.CsoroflixOnRemoteAck(txt);
      }).catch(function (e) {
        if (st) st.textContent = "Relay hiba: " + e.message;
      });
      return;
    }
    if (!tv.host || !tv.port || !tv.token) {
      remoteStatusMsg = "Nincs párosított TV.";
      if (st) st.textContent = remoteStatusMsg;
      return;
    }
    if (global.CsoroflixAndroid && global.CsoroflixAndroid.sendRemoteCommand) {
      global.CsoroflixAndroid.sendRemoteCommand(tv.host, Number(tv.port), tv.token, JSON.stringify(cmdObj));
    } else if (typeof fetch === "function") {
      fetch("http://" + tv.host + ":" + tv.port + "/api/command", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Csoroflix-Token": tv.token
        },
        body: JSON.stringify(cmdObj)
      }).then(function (r) { return r.text(); }).then(function (txt) {
        if (global.CsoroflixOnRemoteAck) global.CsoroflixOnRemoteAck(txt);
      }).catch(function (e) {
        if (st) st.textContent = "Hiba: " + (e && e.message ? e.message : "TV nem érhető el");
      });
    }
  }

  function renderRemoteView(container, helpers) {
    var isAndroid = global.CsoroflixCatalog.isAndroidApp();
    var isTv = !!global.CSOROFLIX_IS_TV;

    // 1. TV Receiver / QR & OTP Host View
    if (isTv) {
      var hostInfo = { enabled: false, host: "", port: 0, otp: "------", pairUri: "", model: "Android TV" };
      if (isAndroid && global.CsoroflixAndroid.getRemoteHostInfoJson) {
        try { hostInfo = JSON.parse(global.CsoroflixAndroid.getRemoteHostInfoJson()); } catch (e) {}
      }
      var qrSvg = hostInfo.pairUri ? renderQrSvg(hostInfo.pairUri, 230) : "";

      container.innerHTML =
        '<h1 class="page-title">CSOROFLIX Remote – TV Párosítás</h1>' +
        '<div class="panel-box remote-tv-panel">' +
          '<div class="remote-tv-grid">' +
            '<div>' +
              '<p class="info-text" style="margin-bottom:14px;">Nyisd meg a telefonodon a <strong>CSOROFLIX → Távirányító</strong> menüt ugyanazon a Wi-Fi-hálózaton! A telefon automatikusan felismeri ezt a tévét.</p>' +
              '<div class="settings-row"><span class="info-text">Állapot</span><strong class="info-text" style="color:' + (hostInfo.enabled ? '#34D399' : '#F87171') + ';">' + (hostInfo.enabled ? 'Aktív Wi-Fi vevő (mDNS)' : 'Kikapcsolva') + '</strong></div>' +
              '<div class="settings-row"><span class="info-text">Helyi IP-cím</span><strong class="info-text">' + escapeHtml((hostInfo.host || "Nincs Wi-Fi IP") + (hostInfo.port ? (":" + hostInfo.port) : "")) + '</strong></div>' +
              '<div class="remote-otp-box">' +
                '<span class="info-text">Egyszer használatos párosító kód:</span>' +
                '<div class="remote-otp-digits">' + escapeHtml(hostInfo.otp || "------") + '</div>' +
              '</div>' +
              '<div style="display:flex;gap:12px;margin-top:16px;flex-wrap:wrap;">' +
                '<button id="btnRemoteNewOtp" class="tv-btn tv-btn-primary focusable" data-focus-id="rem-new-otp">Új egyszeri kód</button>' +
                '<button id="btnRemoteToggleHost" class="tv-btn focusable" data-focus-id="rem-toggle-host">' + (hostInfo.enabled ? "Vevő leállítása" : "Vevő indítása") + '</button>' +
              '</div>' +
            '</div>' +
            '<div class="remote-qr-col">' +
              (qrSvg ? ('<div class="remote-qr-wrap">' + qrSvg + '</div><p class="info-text" style="text-align:center;font-size:18px;margin-top:8px;">QR-kód telefonos kamerához</p>') : '<p class="info-text">Csatlakozz Wi-Fi-re a QR-kód megjelenítéséhez.</p>') +
            '</div>' +
          '</div>' +
        '</div>';

      document.getElementById("btnRemoteNewOtp").onclick = function () {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.regenerateRemoteOtp) {
          global.CsoroflixAndroid.regenerateRemoteOtp();
          renderRemoteView(container, helpers);
        }
      };
      document.getElementById("btnRemoteToggleHost").onclick = function () {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.setRemoteHostEnabled) {
          global.CsoroflixAndroid.setRemoteHostEnabled(!hostInfo.enabled);
          renderRemoteView(container, helpers);
        }
      };
      global.CsoroflixNav.focusById("rem-new-otp");
      return;
    }

    if (isTv && !isAndroid) {
      var pageBase = (global.location && global.location.origin && global.location.pathname) ? (global.location.origin + global.location.pathname) : "";
      var relayUri = webRelayHost.room ? (pageBase + "?remote_room=" + webRelayHost.room) : "";
      var relayQrSvg = relayUri ? renderQrSvg(relayUri, 230) : "";
      container.innerHTML =
        '<h1 class="page-title">CSOROFLIX Web Remote – Böngésző / Smart TV vevő</h1>' +
        '<div class="panel-box remote-tv-panel">' +
          '<div class="remote-tv-grid">' +
            '<div>' +
              '<p class="info-text" style="margin-bottom:14px;">Használd a telefonod böngészőjét (iPhone Safari, Chrome, Firefox) távirányítóként ezen a honlapon keresztül — akár HTTPS-en is!</p>' +
              '<div class="settings-row"><span class="info-text">Web Relay állapot</span><strong class="info-text" style="color:' + (webRelayHost.room ? '#34D399' : '#FFB800') + ';">' + (webRelayHost.room ? 'Aktív szoba (HTTPS)' : 'Várakozás indításra') + '</strong></div>' +
              (remoteStatusMsg ? '<p class="info-text" style="color:#F87171;">' + escapeHtml(remoteStatusMsg) + '</p>' : '') +
              '<div class="remote-otp-box">' +
                '<span class="info-text">Webes szobakód telefonhoz:</span>' +
                '<div class="remote-otp-digits">' + escapeHtml(webRelayHost.room || "------") + '</div>' +
              '</div>' +
              '<div style="display:flex;gap:12px;margin-top:16px;flex-wrap:wrap;">' +
                '<button id="btnWebRelayStart" class="tv-btn tv-btn-primary focusable" data-focus-id="rem-web-start">' + (webRelayHost.room ? 'Új szobakód' : 'Webes vevő indítása') + '</button>' +
              '</div>' +
            '</div>' +
            '<div class="remote-qr-col">' +
              (relayQrSvg ? ('<div class="remote-qr-wrap">' + relayQrSvg + '</div><p class="info-text" style="text-align:center;font-size:18px;margin-top:8px;">QR-kód telefonos böngészőhöz</p>') : '<p class="info-text">Indítsd el a webes vevőt a QR-kódhoz.</p>') +
            '</div>' +
          '</div>' +
        '</div>';
      document.getElementById("btnWebRelayStart").onclick = function () {
        remoteStatusMsg = "";
        startWebRelayReceiver(container, helpers);
      };
      global.CsoroflixNav.focusById("rem-web-start");
      return;
    }

    // 2. Phone Controller View
    loadSavedPairedTv();

    if (isAndroid && global.CsoroflixAndroid.startRemoteDiscovery) {
      global.CsoroflixOnRemoteTvList = function (listJson) {
        try {
          discoveredTvs = JSON.parse(listJson) || [];
          renderDiscoveredTvList();
        } catch (e) {}
      };
      try {
        var curFound = global.CsoroflixAndroid.startRemoteDiscovery();
        discoveredTvs = JSON.parse(curFound) || [];
      } catch (e2) {}
    }

    global.CsoroflixOnRemotePaired = function (respJson) {
      try {
        var r = JSON.parse(respJson);
        if (r && r.ok && r.token) {
          var hostInp = document.getElementById("remHostInp");
          var portInp = document.getElementById("remPortInp");
          savePairedTv({
            tvName: r.tvName || "CSOROFLIX TV",
            host: hostInp ? hostInp.value.trim() : "",
            port: portInp ? parseInt(portInp.value, 10) : 18457,
            token: r.token
          });
          remoteStatusMsg = "Sikeresen csatlakozva: " + (r.tvName || "TV");
          renderRemoteView(container, helpers);
        } else {
          var st = document.getElementById("remPairStatus");
          if (st) st.textContent = "Hiba: " + ((r && r.error) ? r.error : "Párosítás sikertelen");
        }
      } catch (e) {}
    };

    global.CsoroflixOnRemoteAck = function (ackJson) {
      try {
        var ack = JSON.parse(ackJson);
        var st = document.getElementById("remControlStatus");
        if (!ack.ok && st) {
          st.textContent = "Hiba: " + (ack.error || "TV nem válaszol");
        } else if (ack.state && st) {
          st.textContent = "TV állapot: " + (ack.state.isPlayerOpen ? ("Lejátszás – " + (ack.state.title || "")) : "Menüben (" + (ack.state.route || "home") + ")");
        }
      } catch (e) {}
    };

    var tv = pairedTv;
    var pairedHtml = "";
    if (tv && (tv.token || tv.room)) {
      pairedHtml =
        '<div class="panel-box">' +
          '<div class="settings-row">' +
            '<span class="info-text">Csatlakozva: <strong style="color:#34D399;">' + escapeHtml(tv.tvName || "TV") + ' (' + (tv.mode === "relay" ? ('Web Szoba: ' + escapeHtml(tv.room)) : (escapeHtml(tv.host) + ':' + escapeHtml(tv.port))) + ')</strong></span>' +
            '<button id="btnRemUnpair" class="tv-btn tv-btn-danger focusable">Leválasztás</button>' +
          '</div>' +
          '<p id="remControlStatus" class="info-text" style="margin-bottom:12px;">' + escapeHtml(remoteStatusMsg || "Vezérlésre kész.") + '</p>' +
          '<h2 class="category-title">Gyors filmkeresés telefonról (indítás a TV-n)</h2>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">' +
            '<input id="remSearchInp" type="search" class="tv-input" style="flex:1;min-width:180px;margin:0;" placeholder="Írd be a film címét (pl. Csillagok)...">' +
            '<button id="btnRemSendSearch" class="tv-btn tv-btn-primary">Küldés TV-re</button>' +
          '</div>' +
          '<div id="remSearchResults" class="rem-search-results"></div>' +
          '<h2 class="category-title" style="margin-top:16px;">Lejátszás vezérlése</h2>' +
          '<div class="rem-btn-row">' +
            '<button class="tv-btn tv-btn-primary" data-rem-media="play_pause">▶/⏸ Play/Szünet</button>' +
            '<button class="tv-btn" data-rem-media="rw30">-30 mp</button>' +
            '<button class="tv-btn" data-rem-media="rw10">-10 mp</button>' +
            '<button class="tv-btn" data-rem-media="ff10">+10 mp</button>' +
            '<button class="tv-btn" data-rem-media="ff30">+30 mp</button>' +
            '<button class="tv-btn" data-rem-media="next_source">Forrás váltás</button>' +
            '<button class="tv-btn tv-btn-danger" data-rem-media="stop">⏹ Leállítás</button>' +
          '</div>' +
          '<h2 class="category-title" style="margin-top:16px;">Menü és távirányító</h2>' +
          '<div class="rem-dpad">' +
            '<div></div><button class="tv-btn" data-rem-nav="up">▲ Fel</button><div></div>' +
            '<button class="tv-btn" data-rem-nav="left">◄ Balra</button><button class="tv-btn tv-btn-primary" data-rem-nav="ok">OK</button><button class="tv-btn" data-rem-nav="right">► Jobbra</button>' +
            '<button class="tv-btn" data-rem-nav="back">↩ Vissza</button><button class="tv-btn" data-rem-nav="down">▼ Le</button><button class="tv-btn" data-rem-nav="home">🏠 Főmenü</button>' +
          '</div>' +
        '</div>';
    }

    var prefill = global.CSOROFLIX_PENDING_REMOTE_PAIR || {};
    container.innerHTML =
      '<h1 class="page-title">CSOROFLIX Remote – Telefonos távirányító</h1>' +
      pairedHtml +
      '<div class="panel-box">' +
        '<h2 class="category-title">Webes Szobakódos Csatlakozás (HTTPS / iPhone / Böngésző)</h2>' +
        '<p class="info-text" style="margin-bottom:10px;">Ha a lejátszó eszköz is honlapon nyitotta meg a CSOROFLIX-et, add meg az ott kapott 6 jegyű szobakódot:</p>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">' +
          '<input id="remRelayRoomInp" type="password" inputmode="numeric" maxlength="6" class="tv-input" style="flex:1;min-width:140px;margin:0;" value="' + escapeHtml(prefill.room || "") + '" placeholder="6 jegyű webes szobakód">' +
          '<button id="btnRemRelayPair" class="tv-btn tv-btn-primary">CSATLAKOZÁS WEB SZOBA</button>' +
        '</div>' +
        '<p id="remRelayStatus" class="info-text" style="margin-top:8px;"></p>' +
      '</div>' +
      '<div class="panel-box">' +
        '<h2 class="category-title">TV keresése azonos Wi-Fi-n &amp; Párosítás (Android TV)</h2>' +
        (isAndroid ? '<p class="info-text" style="margin-bottom:10px;">Automatikusan felismert TV-k (mDNS / Zeroconf):</p>' : '<p class="info-text" style="margin-bottom:10px;">Az automatikus Wi-Fi mDNS TV-keresés a telefonos Android appban érhető el. Add meg kézzel a TV képernyőjén látható IP-címet és kódot:</p>') +
        '<div id="remDiscoveredBox" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;"></div>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">' +
          '<input id="remHostInp" type="text" class="tv-input" style="flex:2;min-width:140px;margin:0;" value="' + escapeHtml(prefill.host || (tv ? tv.host : "")) + '" placeholder="TV IP-címe (pl. 192.168.0.220)">' +
          '<input id="remPortInp" type="number" class="tv-input" style="flex:1;min-width:90px;margin:0;" value="' + escapeHtml(prefill.port || (tv ? tv.port : 18457)) + '" placeholder="Port">' +
        '</div>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">' +
          '<input id="remCodeInp" type="password" inputmode="numeric" maxlength="6" class="tv-input" style="flex:1;min-width:140px;margin:0;" value="' + escapeHtml(prefill.code || "") + '" placeholder="6 jegyű kód a TV-ről">' +
          '<button id="btnRemPair" class="tv-btn tv-btn-primary">PÁROSÍTÁS</button>' +
          (isAndroid ? '<button id="btnRemRescan" class="tv-btn">Újra keresés</button>' : '') +
        '</div>' +
        '<p id="remPairStatus" class="info-text" style="margin-top:8px;"></p>' +
      '</div>';

    function renderDiscoveredTvList() {
      var box = document.getElementById("remDiscoveredBox");
      if (!box) return;
      if (!discoveredTvs.length) {
        box.innerHTML = '<span class="info-text" style="color:#94A3B8;">Keresés a helyi Wi-Fi hálózaton... (győződj meg róla, hogy a TV-n nyitva van a CSOROFLIX)</span>';
        return;
      }
      var h = "";
      for (var i = 0; i < discoveredTvs.length; i++) {
        h += '<button class="tv-btn tv-btn-primary" data-pick-tv="' + i + '">📺 ' + escapeHtml(discoveredTvs[i].name) + ' (' + escapeHtml(discoveredTvs[i].host) + ')</button>';
      }
      box.innerHTML = h;
      var btns = box.querySelectorAll("[data-pick-tv]");
      for (var b = 0; b < btns.length; b++) {
        btns[b].onclick = (function (idx) {
          return function () {
            var picked = discoveredTvs[idx];
            if (!picked) return;
            document.getElementById("remHostInp").value = picked.host;
            document.getElementById("remPortInp").value = picked.port;
            document.getElementById("remCodeInp").focus();
          };
        })(parseInt(btns[b].getAttribute("data-pick-tv"), 10));
      }
    }
    renderDiscoveredTvList();

    document.getElementById("btnRemPair").onclick = function () {
      var h = (document.getElementById("remHostInp").value || "").replace(/^\s+|\s+$/g, "");
      var p = parseInt(document.getElementById("remPortInp").value, 10) || 18457;
      var c = (document.getElementById("remCodeInp").value || "").replace(/^\s+|\s+$/g, "");
      var st = document.getElementById("remPairStatus");
      if (!h || !/^\d{6}$/.test(c)) {
        if (st) st.textContent = "Add meg a TV IP-címét és a 6 számjegyű kódot!";
        return;
      }
      if (st) st.textContent = "Párosítás folyamatban...";
      if (global.CsoroflixAndroid && global.CsoroflixAndroid.pairWithRemoteTv) {
        global.CsoroflixAndroid.pairWithRemoteTv(h, p, c);
      } else if (typeof fetch === "function") {
        fetch("http://" + h + ":" + p + "/api/pair", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: c, device: "Web Remote" })
        }).then(function (r) { return r.text(); }).then(global.CsoroflixOnRemotePaired).catch(function (e) {
          if (st) st.textContent = "Nem érhető el a TV: " + e.message;
        });
      }
    };

    var rescanBtn = document.getElementById("btnRemRescan");
    if (rescanBtn) {
      rescanBtn.onclick = function () {
        if (global.CsoroflixAndroid && global.CsoroflixAndroid.startRemoteDiscovery) {
          global.CsoroflixAndroid.startRemoteDiscovery();
        }
      };
    }

    var relayPairBtn = document.getElementById("btnRemRelayPair");
    if (relayPairBtn) {
      relayPairBtn.onclick = function () {
        var room = (document.getElementById("remRelayRoomInp").value || "").replace(/^\s+|\s+$/g, "");
        var rSt = document.getElementById("remRelayStatus");
        if (!/^\d{6}$/.test(room)) {
          if (rSt) rSt.textContent = "Add meg a 6 számjegyű webes szobakódot!";
          return;
        }
        if (rSt) rSt.textContent = "Csatlakozás Web Relay szobához...";
        fetch(getRelayEndpoint() + "?action=pair&room=" + encodeURIComponent(room))
          .then(function (r) { return r.json(); })
          .then(function (resp) {
            if (resp && resp.ok) {
              savePairedTv({ mode: "relay", room: room, tvName: resp.tvName || "CSOROFLIX Web TV" });
              remoteStatusMsg = "Csatlakozva webes szobához (" + room + ")";
              renderRemoteView(container, helpers);
            } else if (rSt) {
              rSt.textContent = "Hiba: " + ((resp && resp.error) ? resp.error : "Szoba nem található");
            }
          }).catch(function (e) {
            if (rSt) rSt.textContent = "Web Relay hiba: " + e.message;
          });
      };
    }

    if (tv && (tv.token || tv.room)) {
      document.getElementById("btnRemUnpair").onclick = function () {
        savePairedTv(null);
        remoteStatusMsg = "";
        renderRemoteView(container, helpers);
      };

      var mediaBtns = container.querySelectorAll("[data-rem-media]");
      for (var m = 0; m < mediaBtns.length; m++) {
        mediaBtns[m].onclick = (function (act) {
          return function () { sendCommandToTv({ type: "media", action: act }); };
        })(mediaBtns[m].getAttribute("data-rem-media"));
      }
      var navBtns = container.querySelectorAll("[data-rem-nav]");
      for (var n = 0; n < navBtns.length; n++) {
        navBtns[n].onclick = (function (act) {
          return function () { sendCommandToTv({ type: "nav", action: act }); };
        })(navBtns[n].getAttribute("data-rem-nav"));
      }

      document.getElementById("btnRemSendSearch").onclick = function () {
        var q = document.getElementById("remSearchInp").value || "";
        sendCommandToTv({ type: "search", query: q });
      };

      var remSearchEl = document.getElementById("remSearchInp");
      var remResultsBox = document.getElementById("remSearchResults");
      var quickEntries = null;
      var debounce = null;
      remSearchEl.oninput = function () {
        var q = global.CsoroflixSearch.foldAccents((remSearchEl.value || "").trim());
        clearTimeout(debounce);
        if (!q || q.length < 2) {
          remResultsBox.innerHTML = "";
          return;
        }
        debounce = setTimeout(function () {
          function filterEntries(list) {
            var hits = [];
            for (var i = 0; i < list.length && hits.length < 8; i++) {
              var it = list[i];
              var hay = it.sb || global.CsoroflixSearch.foldAccents(it.t || it.title || "");
              if (hay.indexOf(q) !== -1) hits.push(it);
            }
            if (!hits.length) {
              remResultsBox.innerHTML = '<span class="info-text" style="color:#94A3B8;">Nincs találat.</span>';
              return;
            }
            var h = "";
            for (var k = 0; k < hits.length; k++) {
              var mTitle = hits[k].t || hits[k].title || "";
              h += '<div class="settings-row">' +
                '<span class="info-text">' + escapeHtml(mTitle) + ' (' + escapeHtml(hits[k].y || hits[k].year || "-") + ')</span>' +
                '<button class="tv-btn tv-btn-primary" data-rem-play-id="' + escapeHtml(hits[k].id) + '">▶ TV-n indítás</button>' +
                '</div>';
            }
            remResultsBox.innerHTML = h;
            var playButtons = remResultsBox.querySelectorAll("[data-rem-play-id]");
            for (var pb = 0; pb < playButtons.length; pb++) {
              playButtons[pb].onclick = (function (mid) {
                return function () { sendCommandToTv({ type: "play_movie", movieId: mid }); };
              })(playButtons[pb].getAttribute("data-rem-play-id"));
            }
          }
          if (quickEntries) {
            filterEntries(quickEntries);
            return;
          }
          remResultsBox.innerHTML = '<span class="info-text" style="color:#94A3B8;">Keresés a katalógusban...</span>';
          global.CsoroflixCatalog.fetchEndpoint("search/index.json", {}, function (err, manifest) {
            if (err || !manifest || !manifest.chunks) {
              remResultsBox.innerHTML = '<span class="info-text" style="color:#F87171;">Keresési lista nem tölthető be.</span>';
              return;
            }
            var chunks = manifest.chunks;
            var combined = [];
            var rem = chunks.length;
            chunks.forEach(function (c) {
              global.CsoroflixCatalog.fetchEndpoint(c.path, {}, function (ce, cd) {
                rem--;
                if (!ce && cd && cd.items) combined = combined.concat(cd.items);
                if (rem === 0) {
                  quickEntries = combined;
                  filterEntries(quickEntries);
                }
              });
            });
          });
        }, 200);
      };
    }

    if (prefill.room && /^\d{6}$/.test(prefill.room || "")) {
      global.CSOROFLIX_PENDING_REMOTE_PAIR = null;
      var rb = document.getElementById("btnRemRelayPair");
      if (rb) rb.click();
    } else if (prefill.host && prefill.port && /^\d{6}$/.test(prefill.code || "")) {
      global.CSOROFLIX_PENDING_REMOTE_PAIR = null;
      document.getElementById("btnRemPair").click();
    }
  }

  global.CsoroflixRemote = {
    renderRemoteView: renderRemoteView,
    renderQrSvg: renderQrSvg
  };
})(window);
