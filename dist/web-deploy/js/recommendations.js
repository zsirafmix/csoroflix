/* CSOROFLIX - Lightweight Zero-AI Local Personalized Recommender (ES5) */
(function (global) {
  "use strict";

  function rankForUser(candidates, limit) {
    var prof = global.CsoroflixStorage.getActiveProfile();
    var settings = global.CsoroflixStorage.getSettings();
    var favSet = {};
    var favGenreSet = {};
    var historyGenreWeights = {};
    var i, j;

    for (i = 0; i < prof.favorites.length; i++) favSet[prof.favorites[i]] = true;
    for (i = 0; i < prof.favoriteGenres.length; i++) favGenreSet[prof.favoriteGenres[i]] = true;

    for (i = 0; i < prof.history.length; i++) {
      var cats = prof.history[i].categories || [];
      for (j = 0; j < cats.length; j++) {
        historyGenreWeights[cats[j]] = (historyGenreWeights[cats[j]] || 0) + 1;
      }
    }

    var scored = [];
    for (i = 0; i < candidates.length; i++) {
      var m = candidates[i];
      if (!global.CsoroflixStorage.passesProfileFilter(m)) continue;

      var score = Number(m.rating || 0) * 1.2;
      var mCats = m.categories || [];

      for (j = 0; j < mCats.length; j++) {
        var slug = mCats[j];
        if (favGenreSet[slug]) score += 4.5;
        if (historyGenreWeights[slug]) score += Math.min(4.0, historyGenreWeights[slug] * 1.1);
      }

      if (settings.preferHungarianMovies && mCats.indexOf("magyar-filmek") !== -1) {
        score += 3.0;
      }

      if (favSet[m.id]) score -= 1.0; // Prefer fresh discoveries in "Neked ajánljuk"
      if (global.CsoroflixStorage.isWatched(m.id)) score -= 3.5;

      scored.push({ score: score, movie: m });
    }

    scored.sort(function (a, b) { return b.score - a.score; });

    var out = [];
    var maxItems = limit || 12;
    for (i = 0; i < scored.length && i < maxItems; i++) {
      out.push(scored[i].movie);
    }
    return out;
  }

  global.CsoroflixRecommendations = {
    rankForUser: rankForUser
  };
})(window);
