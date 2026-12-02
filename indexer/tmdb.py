"""TMDB API v3 client with Hungarian localization, rate limiting, caching, and match scoring."""

from __future__ import annotations

import json
import logging
import os
import time
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

import requests

LOGGER = logging.getLogger("csoroflix.tmdb")

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMG_BASE = "https://image.tmdb.org/t/p"


def normalize_for_match(text: str) -> str:
    """Fold accents and punctuation for title similarity comparison."""
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join("".join(ch if ch.isalnum() else " " for ch in ascii_only).split())


def title_similarity(a: str, b: str) -> float:
    na = normalize_for_match(a)
    nb = normalize_for_match(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


class TMDBClient:
    """Rate-limited TMDB v3 client with local JSON cache."""

    def __init__(
        self,
        api_key: str = "",
        cache_path: str = "",
        request_delay: float = 0.28,
        timeout: int = 15,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.cache_path = cache_path
        self.request_delay = max(0.25, float(request_delay))
        self.timeout = timeout
        self._last_req = 0.0
        self.session = requests.Session()
        self.cache: Dict[str, Any] = {"movies": {}, "searches": {}}
        if self.cache_path and os.path.exists(self.cache_path):
            try:
                with open(self.cache_path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                    if isinstance(loaded, dict):
                        self.cache["movies"] = loaded.get("movies", {})
                        self.cache["searches"] = loaded.get("searches", {})
            except Exception as exc:
                LOGGER.warning("Could not read TMDB cache %s: %s", self.cache_path, exc)

    def save_cache(self) -> None:
        if not self.cache_path:
            return
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8") as fh:
            json.dump(self.cache, fh, ensure_ascii=False, indent=2)

    def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        query = dict(params or {})
        query["api_key"] = self.api_key
        backoff = 1.0
        for _ in range(3):
            elapsed = time.time() - self._last_req
            if elapsed < self.request_delay:
                time.sleep(self.request_delay - elapsed)
            self._last_req = time.time()
            try:
                resp = self.session.get(f"{TMDB_API_BASE}{path}", params=query, timeout=self.timeout)
                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", "2"))
                    time.sleep(max(backoff, retry_after))
                    backoff *= 2
                    continue
                if resp.status_code != 200:
                    return None
                return resp.json()
            except requests.RequestException as exc:
                LOGGER.warning("TMDB request error (%s): %s", path, exc)
                time.sleep(backoff)
                backoff *= 2
        return None

    def search_movie(self, query: str, year: Optional[int] = None, language: str = "hu-HU") -> List[Dict[str, Any]]:
        if not query or not self.api_key:
            return []
        cache_key = f"{language}|{year or ''}|{normalize_for_match(query)}"
        if cache_key in self.cache["searches"]:
            return self.cache["searches"][cache_key]

        params: Dict[str, Any] = {"query": query, "language": language, "include_adult": "false"}
        if year:
            params["year"] = year
        data = self._get("/search/movie", params)
        results = (data or {}).get("results", []) if isinstance(data, dict) else []
        self.cache["searches"][cache_key] = results[:10]
        return results[:10]

    def get_movie_details(self, tmdb_id: int) -> Optional[Dict[str, Any]]:
        key = str(tmdb_id)
        if key in self.cache["movies"]:
            return self.cache["movies"][key]

        hu_data = self._get(
            f"/movie/{tmdb_id}",
            {"language": "hu-HU", "append_to_response": "credits,keywords,recommendations,release_dates"},
        )
        if not hu_data:
            return None

        en_data = None
        if not hu_data.get("overview"):
            en_data = self._get(f"/movie/{tmdb_id}", {"language": "en-US"})

        parsed = self._normalize_movie_details(hu_data, en_data)
        self.cache["movies"][key] = parsed
        return parsed

    @staticmethod
    def _extract_certification(release_dates: Dict[str, Any]) -> str:
        results = (release_dates or {}).get("results", [])
        preferred = ["HU", "US", "GB", "DE"]
        by_country: Dict[str, str] = {}
        for item in results:
            iso = item.get("iso_3166_1", "")
            for rd in item.get("release_dates", []):
                cert = (rd.get("certification") or "").strip()
                if cert:
                    by_country[iso] = cert
                    break
        for country in preferred:
            if country in by_country:
                return by_country[country]
        return next(iter(by_country.values()), "KN")

    def _normalize_movie_details(self, hu: Dict[str, Any], en: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        release_date = hu.get("release_date") or ""
        year = int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else None
        genres = [g.get("name", "") for g in hu.get("genres", []) if g.get("name")]

        credits = hu.get("credits", {})
        directors = [c.get("name", "") for c in credits.get("crew", []) if c.get("job") == "Director" and c.get("name")]
        cast = [c.get("name", "") for c in credits.get("cast", [])[:8] if c.get("name")]

        kw_block = hu.get("keywords", {})
        keywords = [k.get("name", "") for k in kw_block.get("keywords", []) if k.get("name")]

        recs = [
            r.get("id")
            for r in (hu.get("recommendations", {}) or {}).get("results", [])[:12]
            if r.get("id")
        ]

        overview = (hu.get("overview") or "").strip()
        if not overview and en:
            en_ov = (en.get("overview") or "").strip()
            if en_ov:
                overview = f"(Angol nyelvű ismertető): {en_ov}"

        poster_path = hu.get("poster_path") or ""
        backdrop_path = hu.get("backdrop_path") or ""

        return {
            "tmdb_id": hu.get("id"),
            "hungarian_title": (hu.get("title") or hu.get("original_title") or "").strip(),
            "original_title": (hu.get("original_title") or hu.get("title") or "").strip(),
            "year": year,
            "genres": genres,
            "overview": overview or "Magyar nyelvű ismertető jelenleg nem érhető el ehhez a filmhez.",
            "runtime": hu.get("runtime") or 0,
            "rating": round(float(hu.get("vote_average") or 0.0), 1),
            "vote_count": int(hu.get("vote_count") or 0),
            "popularity": round(float(hu.get("popularity") or 0.0), 2),
            "certification": self._extract_certification(hu.get("release_dates", {})),
            "director": ", ".join(directors) if directors else "Ismeretlen",
            "cast": cast,
            "poster_url": f"{TMDB_IMG_BASE}/w342{poster_path}" if poster_path else "",
            "poster_large_url": f"{TMDB_IMG_BASE}/w500{poster_path}" if poster_path else "",
            "backdrop_url": f"{TMDB_IMG_BASE}/w1280{backdrop_path}" if backdrop_path else "",
            "keywords": keywords,
            "tmdb_recommendations": recs,
            "origin_countries": hu.get("origin_country") or [c.get("iso_3166_1") for c in hu.get("production_countries", []) if c.get("iso_3166_1")],
            "original_language": hu.get("original_language", ""),
        }

    def match_candidate(
        self,
        hu_guess: str,
        orig_guess: str = "",
        year_guess: Optional[int] = None,
        override_tmdb_id: Optional[int] = None,
    ) -> Tuple[Optional[Dict[str, Any]], float]:
        """Match a Videa movie candidate against TMDB and return (details, confidence)."""
        if override_tmdb_id:
            details = self.get_movie_details(int(override_tmdb_id))
            return details, 1.0 if details else 0.0

        queries = [q for q in [hu_guess, orig_guess] if q]
        best_item = None
        best_score = 0.0

        for q in queries:
            results = self.search_movie(q, year=year_guess, language="hu-HU")
            if not results and year_guess:
                results = self.search_movie(q, year=None, language="hu-HU")
            for idx, item in enumerate(results[:5]):
                cand_title = item.get("title") or ""
                cand_orig = item.get("original_title") or ""
                sim = max(title_similarity(q, cand_title), title_similarity(q, cand_orig))
                rel = (item.get("release_date") or "")[:4]
                cand_year = int(rel) if rel.isdigit() else None
                year_bonus = 0.0
                if year_guess and cand_year:
                    diff = abs(year_guess - cand_year)
                    if diff == 0:
                        year_bonus = 0.15
                    elif diff == 1:
                        year_bonus = 0.07
                    else:
                        year_bonus = -0.15
                rank_bonus = max(0.0, (5 - idx) * 0.015)
                score = min(1.0, max(0.0, sim + year_bonus + rank_bonus))
                if score > best_score:
                    best_score = score
                    best_item = item

        if not best_item or best_score < 0.45:
            return None, best_score

        details = self.get_movie_details(int(best_item["id"]))
        return details, round(best_score, 3)
