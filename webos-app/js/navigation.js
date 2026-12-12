/* CSOROFLIX - Custom Spatial D-Pad & Magic Remote Focus Manager (ES5 compatible) */
(function (global) {
  "use strict";

  var currentFocusEl = null;
  var focusHistory = [];
  var activeScopeSelector = null;
  var onBackHandler = null;
  var onMediaKeyHandler = null;
  var onActivityHandler = null;
  var onPlayerKeyInterceptor = null;
  var sidebarEl = null;
  var lastKeyTime = 0;

  function isVisible(el) {
    if (!el || el.disabled) return false;
    if (el.offsetWidth === 0 && el.offsetHeight === 0) return false;
    var cur = el;
    while (cur && cur !== document.body) {
      if (cur.classList && cur.classList.contains("hidden")) return false;
      cur = cur.parentNode;
    }
    return true;
  }

  function getFocusables(scopeEl) {
    var root = scopeEl || document;
    var raw = root.querySelectorAll(".focusable");
    var out = [];
    for (var i = 0; i < raw.length; i++) {
      if (isVisible(raw[i])) out.push(raw[i]);
    }
    return out;
  }

  function updateSidebarExpansion(el) {
    if (!sidebarEl) sidebarEl = document.getElementById("sidebar");
    if (!sidebarEl) return;
    if (el && sidebarEl.contains(el)) {
      sidebarEl.classList.add("expanded");
    } else {
      sidebarEl.classList.remove("expanded");
    }
  }

  function scrollElementIntoView(el) {
    if (!el) return;
    try {
      // Horizontal track scroll
      var parent = el.parentNode;
      if (parent && parent.classList && parent.classList.contains("row-track")) {
        var elLeft = el.offsetLeft;
        var elRight = elLeft + el.offsetWidth;
        if (elLeft < parent.scrollLeft + 40) {
          parent.scrollLeft = Math.max(0, elLeft - 40);
        } else if (elRight > parent.scrollLeft + parent.clientWidth - 40) {
          parent.scrollLeft = elRight - parent.clientWidth + 40;
        }
      }
      // Vertical stage scroll
      var stage = document.getElementById("mainStage");
      if (stage && stage.contains(el)) {
        var rect = el.getBoundingClientRect();
        var stageRect = stage.getBoundingClientRect();
        if (rect.top < stageRect.top + 80) {
          stage.scrollTop = Math.max(0, stage.scrollTop - (stageRect.top + 110 - rect.top));
        } else if (rect.bottom > stageRect.bottom - 80) {
          stage.scrollTop += (rect.bottom - (stageRect.bottom - 110));
        }
      }
    } catch (e) {}
  }

  function setFocus(el) {
    if (!el || !isVisible(el)) return false;
    if (currentFocusEl && currentFocusEl.classList) {
      currentFocusEl.classList.remove("is-focused");
    }
    currentFocusEl = el;
    el.classList.add("is-focused");
    try {
      el.focus();
    } catch (e) {}
    updateSidebarExpansion(el);
    scrollElementIntoView(el);
    return true;
  }

  function getScopeElement() {
    if (!activeScopeSelector) return null;
    return document.querySelector(activeScopeSelector);
  }

  function ensureFocus() {
    if (currentFocusEl && isVisible(currentFocusEl)) {
      var scope = getScopeElement();
      if (!scope || scope.contains(currentFocusEl)) return currentFocusEl;
    }
    var scopeEl = getScopeElement();
    var list = [];
    if (scopeEl) {
      list = getFocusables(scopeEl);
    } else {
      var viewRoot = document.getElementById("viewContainer");
      if (viewRoot) list = getFocusables(viewRoot);
      if (!list.length) list = getFocusables(document);
    }
    if (list.length > 0) {
      setFocus(list[0]);
      return list[0];
    }
    return null;
  }

  function focusById(focusId) {
    if (!focusId) return false;
    var el = document.querySelector('[data-focus-id="' + focusId + '"]');
    if (el && isVisible(el)) {
      return setFocus(el);
    }
    return false;
  }

  function pushFocus() {
    var fid = currentFocusEl ? currentFocusEl.getAttribute("data-focus-id") : null;
    focusHistory.push({
      el: currentFocusEl,
      focusId: fid
    });
  }

  function popFocus() {
    while (focusHistory.length > 0) {
      var snap = focusHistory.pop();
      if (snap.focusId && focusById(snap.focusId)) return true;
      if (snap.el && isVisible(snap.el) && setFocus(snap.el)) return true;
    }
    return false;
  }

  function findNextSpatial(direction) {
    var cur = ensureFocus();
    if (!cur) return null;
    var scope = getScopeElement();
    var candidates = getFocusables(scope);
    if (candidates.length <= 1) return null;

    var cr = cur.getBoundingClientRect();
    var cx = cr.left + cr.width / 2;
    var cy = cr.top + cr.height / 2;

    // Special row-track fast horizontal step
    var parentTrack = cur.parentNode;
    if ((direction === "left" || direction === "right") && parentTrack && parentTrack.classList && parentTrack.classList.contains("row-track")) {
      var siblings = parentTrack.querySelectorAll(".focusable");
      for (var s = 0; s < siblings.length; s++) {
        if (siblings[s] === cur) {
          var nextIdx = direction === "right" ? s + 1 : s - 1;
          if (nextIdx >= 0 && nextIdx < siblings.length && isVisible(siblings[nextIdx])) {
            return siblings[nextIdx];
          }
          break;
        }
      }
    }

    var best = null;
    var bestScore = 1e12;

    for (var i = 0; i < candidates.length; i++) {
      var el = candidates[i];
      if (el === cur) continue;
      var r = el.getBoundingClientRect();
      var ex = r.left + r.width / 2;
      var ey = r.top + r.height / 2;
      var dx = ex - cx;
      var dy = ey - cy;

      if (direction === "left" && dx >= -8) continue;
      if (direction === "right" && dx <= 8) continue;
      if (direction === "up" && dy >= -8) continue;
      if (direction === "down" && dy <= 8) continue;

      var primary = (direction === "left" || direction === "right") ? Math.abs(dx) : Math.abs(dy);
      var secondary = (direction === "left" || direction === "right") ? Math.abs(dy) : Math.abs(dx);
      var score = primary + secondary * 2.6;

      if (score < bestScore) {
        bestScore = score;
        best = el;
      }
    }
    return best;
  }

  function handleKeyDown(e) {
    if (onActivityHandler) onActivityHandler();
    var kc = e.keyCode || e.which;
    var keyName = e.key || "";

    // Allow native typing if an <input> / <textarea> is directly focused
    var activeTag = document.activeElement ? document.activeElement.tagName : "";
    var isTextInput = (activeTag === "INPUT" || activeTag === "TEXTAREA");

    // Back keys: Android KEYCODE_BACK (4), webOS Back (461), Escape (27), Android BrowserBack/GoBack/Back, Backspace (8 when not typing)
    if (kc === 4 || kc === 461 || kc === 27 || keyName === "Escape" || keyName === "BrowserBack" || keyName === "GoBack" || keyName === "Back" || keyName === "XF86Back" || (kc === 8 && !isTextInput)) {
      e.preventDefault();
      if (onBackHandler) onBackHandler();
      return;
    }

    if (onPlayerKeyInterceptor && onPlayerKeyInterceptor(kc)) {
      e.preventDefault();
      return;
    }

    // Media / Remote Transport Keys (LG webOS & Android TV)
    // Play=415, Pause=19, Stop=413, Rewind=412, FastForward=417
    if (kc === 415 || kc === 19 || kc === 413 || kc === 412 || kc === 417) {
      e.preventDefault();
      if (onMediaKeyHandler) onMediaKeyHandler(kc);
      return;
    }

    // Color keys Red=403, Green=404, Yellow=405, Blue=406
    if (kc >= 403 && kc <= 406) {
      e.preventDefault();
      if (onMediaKeyHandler) onMediaKeyHandler(kc);
      return;
    }

    var dir = null;
    if (kc === 37 || keyName === "ArrowLeft") dir = "left";
    else if (kc === 38 || keyName === "ArrowUp") dir = "up";
    else if (kc === 39 || keyName === "ArrowRight") dir = "right";
    else if (kc === 40 || keyName === "ArrowDown") dir = "down";

    if (dir) {
      if (isTextInput && (dir === "left" || dir === "right")) return;
      e.preventDefault();
      var now = Date.now();
      // Rapid hold navigation (throttle only ultra-fast < 35ms jitter)
      if (now - lastKeyTime < 35) return;
      lastKeyTime = now;
      var target = findNextSpatial(dir);
      if (target) {
        setFocus(target);
      } else if (dir === "left" && !activeScopeSelector) {
        // Left edge jumps into sidebar active item
        var activeNav = document.querySelector("#sidebar .nav-item.active") || document.querySelector("#sidebar .nav-item");
        if (activeNav) setFocus(activeNav);
      }
      return;
    }

    // Enter / OK (13, 23 Android DPAD_CENTER, 160 NUMPAD_ENTER) or Space (32 when not typing)
    if (kc === 13 || kc === 23 || kc === 160 || keyName === "Enter" || keyName === "Select" || (kc === 32 && !isTextInput)) {
      if (isTextInput) {
        if (document.activeElement && document.activeElement.classList && document.activeElement.classList.contains("focusable")) {
          currentFocusEl = document.activeElement;
        }
        return;
      }
      var focused = ensureFocus();
      if (focused && focused.tagName !== "INPUT" && focused.tagName !== "SELECT" && focused.tagName !== "TEXTAREA") {
        e.preventDefault();
        focused.click();
      }
    }
  }

  function bindFocusSync() {
    document.addEventListener("focusin", function (ev) {
      var t = ev && ev.target;
      if (t && t.classList && t.classList.contains("focusable") && isVisible(t)) {
        if (currentFocusEl && currentFocusEl !== t && currentFocusEl.classList) {
          currentFocusEl.classList.remove("is-focused");
        }
        currentFocusEl = t;
        t.classList.add("is-focused");
      }
    });
  }

  function bindMagicRemoteSync() {
    document.addEventListener("mousemove", function () {
      if (onActivityHandler) onActivityHandler();
    });
    document.addEventListener("mouseover", function (e) {
      var t = e.target;
      while (t && t !== document.body) {
        if (t.classList && t.classList.contains("focusable") && isVisible(t)) {
          var scope = getScopeElement();
          if (!scope || scope.contains(t)) {
            setFocus(t);
          }
          break;
        }
        t = t.parentNode;
      }
    });
  }

  document.addEventListener("keydown", handleKeyDown);
  bindMagicRemoteSync();
  bindFocusSync();

  function move(dir) {
    var target = findNextSpatial(dir);
    if (target) {
      setFocus(target);
      return true;
    }
    if (dir === "left" && !activeScopeSelector) {
      var activeNav = document.querySelector("#sidebar .nav-item.active") || document.querySelector("#sidebar .nav-item");
      if (activeNav) {
        setFocus(activeNav);
        return true;
      }
    }
    return false;
  }

  function activateFocused() {
    var focused = ensureFocus();
    if (focused && typeof focused.click === "function") {
      focused.click();
      return true;
    }
    return false;
  }

  global.CsoroflixNav = {
    setFocus: setFocus,
    focusById: focusById,
    ensureFocus: ensureFocus,
    move: move,
    activateFocused: activateFocused,
    pushFocus: pushFocus,
    popFocus: popFocus,
    setScope: function (selector) { activeScopeSelector = selector || null; },
    setBackHandler: function (fn) { onBackHandler = fn; },
    setMediaKeyHandler: function (fn) { onMediaKeyHandler = fn; },
    setActivityHandler: function (fn) { onActivityHandler = fn; },
    setPlayerKeyInterceptor: function (fn) { onPlayerKeyInterceptor = fn; },
    getCurrentFocus: function () { return currentFocusEl; }
  };
})(window);
