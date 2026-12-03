"""Pure-Python OK.ru Hungarian (>50 min) movie filtering & TMDB link resolution helpers."""

from __future__ import annotations

import json
import os
import re
import urllib.parse
from typing import Any, Dict, Optional, Tuple

import requests

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
HUNGARIAN_HINTS_RE = re.compile(
    r"(?:teljes\s*film|magyar(?:ul|\s*szinkron|\s*felirat)?|szinkron(?:os|iz[aá]lt)|"
    r"hundub|hunsub|rajzfilm|v[ií]gj[aá]t[eé]k|akci[oó]|dr[aá]ma|kaland|r[eé]sz|"
    r"[áéíóöőúüűÁÉÍÓÖŐÚÜŰ])",
    re.I,
)
TRAILER_BAD_RE = re.compile(
    r"\b(?:el[oő]zetes|trailer|teaser|werk|making\s*of|klip|bakiparádé|prom[oó]|interj[uú])\b",
    re.I,
)


def load_json_safe(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def is_hungarian_movie_text(title: str, desc: str = "") -> Tuple[bool, str]:
    """Ensure the upload looks Hungarian and is not Cyrillic/trailer noise."""
    blob = f"{title} {desc}".strip()
    if len(CYRILLIC_RE.findall(blob)) > 3:
        return False, "cyrillic_title_or_desc"
    if TRAILER_BAD_RE.search(title or ""):
        return False, "trailer_or_clip"
    if not HUNGARIAN_HINTS_RE.search(blob):
        return False, "no_hungarian_marker"
    return True, ""


def resolve_tmdb_link(
    session: requests.Session,
    hu_title: str,
    orig_title: str,
    year: Optional[int],
    tmdb_cache: Dict[str, Any],
    api_key: str = "",
) -> Dict[str, str]:
    """Find best TMDB movie page URL (local cache, official API, or public TMDB search)."""
    clean_hu = (hu_title or "").strip()
    clean_en = (orig_title or "").strip()

    best_match = None
    low_hu = clean_hu.lower()
    low_en = clean_en.lower()
    for _, cached in tmdb_cache.items():
        if not isinstance(cached, dict) or not cached.get("tmdb_id"):
            continue
        c_hu = (cached.get("hungarian_title") or "").strip().lower()
        c_en = (cached.get("original_title") or "").strip().lower()
        c_yr = cached.get("year")
        title_hit = (c_hu and c_hu == low_hu) or (low_en and c_en and c_en == low_en)
        if title_hit and (not year or not c_yr or abs(int(year) - int(c_yr)) <= 1):
            best_match = cached
            break

    if best_match and best_match.get("tmdb_id"):
        tid = best_match["tmdb_id"]
        return {
            "tmdb_url": f"https://www.themoviedb.org/movie/{tid}",
            "tmdb_id": str(tid),
            "tmdb_title": best_match.get("hungarian_title") or clean_hu,
            "tmdb_rating": str(best_match.get("rating") or "-"),
            "genres": ", ".join(best_match.get("genres") or []),
            "source": "Helyi cache",
        }

    if api_key and clean_hu:
        try:
            params: Dict[str, Any] = {"api_key": api_key, "query": clean_hu, "language": "hu-HU"}
            if year:
                params["year"] = year
            r = session.get("https://api.themoviedb.org/3/search/movie", params=params, timeout=8)
            if r.status_code == 200:
                results = r.json().get("results") or []
                if results and results[0].get("id"):
                    top = results[0]
                    return {
                        "tmdb_url": f"https://www.themoviedb.org/movie/{top['id']}",
                        "tmdb_id": str(top["id"]),
                        "tmdb_title": top.get("title") or clean_hu,
                        "tmdb_rating": f"{float(top.get('vote_average') or 0):.1f}",
                        "genres": "-",
                        "source": "TMDB API",
                    }
        except Exception:
            pass

    query_term = clean_en or clean_hu
    if query_term:
        try:
            q_url = "https://www.themoviedb.org/search/movie?query=" + urllib.parse.quote(query_term)
            r = session.get(q_url, timeout=8)
            if r.status_code == 200:
                m = re.search(r'href="/movie/(\d+[^"\'<>?# ]*)', r.text)
                if m:
                    slug_id = m.group(1)
                    num_id = slug_id.split("-")[0]
                    return {
                        "tmdb_url": f"https://www.themoviedb.org/movie/{slug_id}",
                        "tmdb_id": num_id,
                        "tmdb_title": clean_hu,
                        "tmdb_rating": "-",
                        "genres": "-",
                        "source": "TMDB Kereső",
                    }
        except Exception:
            pass

    return {
        "tmdb_url": "https://www.themoviedb.org/search?query=" + urllib.parse.quote(clean_hu or "film"),
        "tmdb_id": "-",
        "tmdb_title": clean_hu,
        "tmdb_rating": "-",
        "genres": "-",
        "source": "Keresőlink",
    }
