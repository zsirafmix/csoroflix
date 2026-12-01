(function () {
  var REPO_KEY = "giraffe_admin_repo";
  var els = {
    demoBanner: document.getElementById("demoBanner"),
    statMovies: document.getElementById("statMovies"),
    statSources: document.getElementById("statSources"),
    statBroken: document.getElementById("statBroken"),
    statUncertain: document.getElementById("statUncertain"),
    statDupes: document.getElementById("statDupes"),
    statVersion: document.getElementById("statVersion"),
    statSize: document.getElementById("statSize"),
    statIndexer: document.getElementById("statIndexer"),
    lastUpdateText: document.getElementById("lastUpdateText"),
    genreStats: document.getElementById("genreStats"),
    newMoviesList: document.getElementById("newMoviesList"),
    brokenSourcesList: document.getElementById("brokenSourcesList"),
    uncertainList: document.getElementById("uncertainList"),
    dupesList: document.getElementById("dupesList"),
    repoInput: document.getElementById("repoInput"),
    actionSelect: document.getElementById("actionSelect"),
    targetInput: document.getElementById("targetInput"),
    tmdbInput: document.getElementById("tmdbInput"),
    titleInput: document.getElementById("titleInput"),
    btnOpenWorkflow: document.getElementById("btnOpenWorkflow"),
    btnOpenDaily: document.getElementById("btnOpenDaily"),
    btnCopyCli: document.getElementById("btnCopyCli"),
    cliPreview: document.getElementById("cliPreview"),
    btnRefresh: document.getElementById("btnRefresh")
  };

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatBytes(bytes) {
    var b = Number(bytes || 0);
    if (b < 1024) return b + " B";
    if (b < 1024 * 1024) return (b / 1024).toFixed(1) + " KB";
    return (b / (1024 * 1024)).toFixed(2) + " MB";
  }

  function renderList(el, items, emptyText, formatter) {
    if (!items || !items.length) {
      el.innerHTML = '<p class="muted">' + escapeHtml(emptyText) + "</p>";
      return;
    }
    el.innerHTML = items.map(formatter).join("");
  }

  function fetchJson(url) {
    return fetch(url + "?_t=" + Date.now()).then(function (res) {
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    });
  }

  function loadDashboard() {
    Promise.all([
      fetchJson("../database/status.json"),
      fetchJson("../database/admin_report.json")
    ]).then(function (results) {
      var st = results[0];
      var rep = results[1];

      if (st.demo_mode) {
        els.demoBanner.classList.remove("hidden");
      } else {
        els.demoBanner.classList.add("hidden");
      }

      els.statMovies.textContent = st.total_movies;
      els.statSources.textContent = st.available_sources_count;
      els.statBroken.textContent = st.broken_sources_count;
      els.statUncertain.textContent = (rep.uncertain_identifications || []).length;
      els.statDupes.textContent = (rep.duplicates || []).length;
      els.statVersion.textContent = st.catalog_version || "-";
      els.statSize.textContent = formatBytes(st.database_size_bytes);
      els.statIndexer.textContent = st.indexer_status || "idle";

      els.lastUpdateText.textContent =
        "Utolsó sikeres frissítés (UTC): " + (st.last_successful_update || "n/a") +
        " | Új filmek: " + (st.new_movies_count || 0) +
        (st.demo_mode ? " | Mód: MINTAADATBÁZIS" : " | Mód: Éles katalógus");

      els.genreStats.innerHTML = (rep.genre_stats || []).map(function (g) {
        return '<div class="genre-pill"><span>' + escapeHtml(g.name) + '</span><strong>' + g.count + "</strong></div>";
      }).join("");

      renderList(els.newMoviesList, rep.newly_added, "Nincs újonnan hozzáadott film az utolsó futásban.", function (m) {
        return '<div class="list-item"><span>' + escapeHtml(m.title) + " (" + escapeHtml(m.year || "-") + ')</span><span class="muted">' + escapeHtml(m.id) + "</span></div>";
      });

      renderList(els.brokenSourcesList, rep.broken_sources, "Nincs hibás videóforrás.", function (b) {
        return '<div class="list-item"><span>' + escapeHtml(b.title) + " [" + escapeHtml(b.vcode) + ']</span><span class="muted">' + escapeHtml(b.error) + "</span></div>";
      });

      renderList(els.uncertainList, rep.uncertain_identifications, "Nincs bizonytalan filmazonosítás.", function (u) {
        return '<div class="list-item"><span>' + escapeHtml(u.title) + '</span><span class="muted">' + escapeHtml(u.reason) + "</span></div>";
      });

      renderList(els.dupesList, rep.duplicates, "Nem található duplikáció-gyanú.", function (d) {
        return '<div class="list-item"><span>' + escapeHtml(d.movie_a_title) + " ↔ " + escapeHtml(d.movie_b_title) + '</span><span class="muted">' + Math.round((d.similarity || 0) * 100) + "%</span></div>";
      });
    }).catch(function (err) {
      els.lastUpdateText.textContent = "Hiba az admin adatok betöltésekor: " + err.message;
    });
  }

  function updateGithubControls() {
    var repo = (els.repoInput.value || "felhasznalo/Giraffe-Cinema").trim();
    try { localStorage.setItem(REPO_KEY, repo); } catch (e) {}
    var action = els.actionSelect.value;
    var target = (els.targetInput.value || "").trim();
    var tmdb = (els.tmdbInput.value || "").trim();
    var title = (els.titleInput.value || "").trim();

    els.btnOpenWorkflow.href = "https://github.com/" + repo + "/actions/workflows/admin-curate.yml";
    els.btnOpenDaily.href = "https://github.com/" + repo + "/actions/workflows/daily-update.yml";

    var parts = [
      "gh workflow run admin-curate.yml -R " + repo,
      "-f action=" + action
    ];
    if (target) parts.push('-f videa_url_or_id="' + target + '"');
    if (tmdb) parts.push("-f tmdb_id=" + tmdb);
    if (title) parts.push('-f title="' + title + '"');
    els.cliPreview.textContent = parts.join(" \\\n  ");
  }

  try {
    var savedRepo = localStorage.getItem(REPO_KEY);
    if (savedRepo) els.repoInput.value = savedRepo;
  } catch (e) {}

  [els.repoInput, els.actionSelect, els.targetInput, els.tmdbInput, els.titleInput].forEach(function (el) {
    el.addEventListener("input", updateGithubControls);
    el.addEventListener("change", updateGithubControls);
  });

  els.btnCopyCli.addEventListener("click", function () {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(els.cliPreview.textContent).then(function () {
        els.btnCopyCli.textContent = "Másolva!";
        setTimeout(function () { els.btnCopyCli.textContent = "gh CLI parancs másolása"; }, 1800);
      });
    }
  });

  els.btnRefresh.addEventListener("click", loadDashboard);

  updateGithubControls();
  loadDashboard();
})();
