"""Paginated, lightweight JSON catalog and similarity recommendation generator."""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from typing import Any, Dict, List

from classifier import CATEGORY_DEFINITIONS
from crypto_vault import seal_movie_card, seal_movie_detail


def _write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))


def _write_pretty_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def compact_movie_card(movie: Dict[str, Any]) -> Dict[str, Any]:
    """Produce a tiny card payload for paginated category lists (no large synopses)."""
    active_sources = [s for s in movie.get("sources", []) if s.get("status", "available") != "unavailable"]
    direct_playable = any(s.get("stream_type") == "video" for s in active_sources)
    return {
        "id": movie["id"],
        "tmdb_id": movie.get("tmdb_id"),
        "title": movie.get("hungarian_title") or movie.get("original_title") or "",
        "original_title": movie.get("original_title") or "",
        "year": movie.get("year"),
        "genres": movie.get("genres", [])[:3],
        "categories": movie.get("categories", []),
        "runtime": movie.get("runtime", 0),
        "rating": movie.get("rating", 0.0),
        "certification": movie.get("certification", "KN"),
        "poster_url": movie.get("poster_url", ""),
        "backdrop_url": movie.get("backdrop_url", ""),
        "languages": movie.get("available_languages", ["ismeretlen"]),
        "subtitles": movie.get("subtitles", ["ismeretlen"]),
        "quality": movie.get("best_quality", "ismeretlen"),
        "source_count": len(active_sources),
        "direct_playable": direct_playable,
        "added_at": movie.get("added_at", ""),
        "availability": movie.get("availability_status", "available"),
        "doctor_status": movie.get("doctor_status", "verified" if active_sources else "unavailable"),
        "demo": bool(movie.get("demo", False)),
    }


def compute_similar_movies(target: Dict[str, Any], pool: List[Dict[str, Any]], limit: int = 10) -> List[Dict[str, Any]]:
    """Precompute related movies using genres, director, cast, era, keywords, and TMDB recs."""
    t_id = target["id"]
    t_genres = set(g.lower() for g in target.get("genres", []))
    t_cats = set(target.get("categories", []))
    t_cast = set(c.lower() for c in target.get("cast", []))
    t_kw = set(k.lower() for k in target.get("keywords", []))
    t_dir = (target.get("director") or "").lower()
    t_year = target.get("year")
    tmdb_recs = set(target.get("tmdb_recommendations", []))

    scored = []
    for cand in pool:
        if cand["id"] == t_id or cand.get("availability_status") == "unavailable":
            continue
        score = 0.0
        if cand.get("tmdb_id") and cand["tmdb_id"] in tmdb_recs:
            score += 6.0
        c_genres = set(g.lower() for g in cand.get("genres", []))
        c_cats = set(cand.get("categories", []))
        c_cast = set(c.lower() for c in cand.get("cast", []))
        c_kw = set(k.lower() for k in cand.get("keywords", []))

        score += len(t_genres & c_genres) * 2.5
        score += len(t_cats & c_cats) * 1.2
        score += len(t_cast & c_cast) * 2.0
        score += len(t_kw & c_kw) * 1.5
        if t_dir and t_dir != "ismeretlen" and t_dir == (cand.get("director") or "").lower():
            score += 3.0
        if t_year and cand.get("year"):
            diff = abs(int(t_year) - int(cand["year"]))
            if diff <= 5:
                score += 1.0
            elif diff <= 12:
                score += 0.4
        if score > 0:
            scored.append((score, cand.get("rating", 0.0), cand))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [compact_movie_card(item[2]) for item in scored[:limit]]


def generate_catalog(
    movies: List[Dict[str, Any]],
    output_dir: str,
    near_duplicates: List[Dict[str, Any]],
    new_movie_ids: List[str],
    excluded_ids: List[str],
    validation_stats: Dict[str, Any],
    page_size: int = 24,
    demo_mode: bool = False,
) -> Dict[str, Any]:
    """Generate the entire paginated JSON database atomically in staging before swap."""
    if not (1 <= page_size <= 30):
        page_size = 24

    active_movies = [m for m in movies if m.get("availability_status", "available") != "unavailable"]
    broken_movies = [m for m in movies if m.get("availability_status") == "unavailable"]

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    catalog_version = now_dt.strftime("%Y.%m.%d.%H%M")

    staging = f"{output_dir}.staging"
    if os.path.exists(staging):
        shutil.rmtree(staging)
    os.makedirs(staging, exist_ok=True)
    os.makedirs(os.path.join(staging, "genres"), exist_ok=True)
    os.makedirs(os.path.join(staging, "movies"), exist_ok=True)

    # 1. Featured, Latest, Popular
    sorted_by_rating = sorted(
        active_movies,
        key=lambda m: (float(m.get("rating", 0.0)), float(m.get("popularity", 0.0))),
        reverse=True,
    )
    sorted_by_latest = sorted(
        active_movies,
        key=lambda m: (m.get("added_at", ""), int(m.get("year") or 0)),
        reverse=True,
    )
    sorted_by_popular = sorted(
        active_movies,
        key=lambda m: (float(m.get("popularity", 0.0)), float(m.get("rating", 0.0))),
        reverse=True,
    )

    featured_pool = [m for m in sorted_by_rating if m.get("backdrop_url")] or sorted_by_rating
    featured_cards = [compact_movie_card(m) for m in featured_pool[:10]]
    # Include short overview snippet only for featured hero cards, then seal URLs
    featured_by_id = {m["id"]: m for m in featured_pool[:10]}
    sealed_featured = []
    for card in featured_cards:
        ov = featured_by_id[card["id"]].get("overview", "")
        card["overview"] = (ov[:240] + "...") if len(ov) > 240 else ov
        sealed_featured.append(seal_movie_card(card))

    _write_json(os.path.join(staging, "featured.json"), {"version": catalog_version, "items": sealed_featured})
    _write_json(
        os.path.join(staging, "latest.json"),
        {"version": catalog_version, "items": [seal_movie_card(compact_movie_card(m)) for m in sorted_by_latest[:page_size]]},
    )
    _write_json(
        os.path.join(staging, "popular.json"),
        {"version": catalog_version, "items": [seal_movie_card(compact_movie_card(m)) for m in sorted_by_popular[:page_size]]},
    )

    # 2. Paginated genres + "all"
    genres_meta: List[Dict[str, Any]] = []

    def write_paginated(slug: str, name: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        total = len(items)
        total_pages = max(1, (total + page_size - 1) // page_size)
        slug_dir = os.path.join(staging, "genres", slug)
        os.makedirs(slug_dir, exist_ok=True)
        for p in range(total_pages):
            chunk = items[p * page_size : (p + 1) * page_size]
            page_payload = {
                "slug": slug,
                "name": name,
                "page": p + 1,
                "page_size": page_size,
                "total_items": total,
                "total_pages": total_pages,
                "items": [seal_movie_card(compact_movie_card(m)) for m in chunk],
            }
            _write_json(os.path.join(slug_dir, f"page-{p + 1:03d}.json"), page_payload)
        return {
            "slug": slug,
            "name": name,
            "count": total,
            "total_pages": total_pages,
            "first_page": f"genres/{slug}/page-001.json",
        }

    write_paginated("all", "Összes film", sorted_by_latest)
    for cat in CATEGORY_DEFINITIONS:
        slug = cat["slug"]
        cat_movies = [m for m in sorted_by_rating if slug in m.get("categories", [])]
        meta = write_paginated(slug, cat["name"], cat_movies)
        genres_meta.append(meta)

    _write_json(
        os.path.join(staging, "genres.json"),
        {"version": catalog_version, "page_size": page_size, "categories": genres_meta},
    )

    # 3. Individual movie detail JSONs with precomputed similar_movies (category-indexed for speed)
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for m in active_movies:
        for cat_slug in m.get("categories", []):
            by_cat.setdefault(cat_slug, []).append(m)

    for movie in active_movies:
        detail = dict(movie)
        active_src_list = [s for s in movie.get("sources", []) if s.get("status", "available") != "unavailable"]
        if active_src_list:
            detail["sources"] = active_src_list
        pool_map: Dict[str, Dict[str, Any]] = {}
        for cat_slug in movie.get("categories", []):
            for cand in by_cat.get(cat_slug, [])[:80]:
                pool_map[cand["id"]] = cand
        cand_pool = list(pool_map.values()) if pool_map else active_movies[:80]
        detail["similar_movies"] = compute_similar_movies(movie, cand_pool, limit=10)
        _write_json(os.path.join(staging, "movies", f"{movie['id']}.json"), seal_movie_detail(detail))

    # 4. Compute broken sources, uncertain matches, and rich statistics for admin_report.json
    available_sources = 0
    tv_compatible_sources = 0
    broken_sources = []
    uncertain_movies = []
    provider_stats_map: Dict[str, Dict[str, int]] = {}
    language_stats_map: Dict[str, int] = {}
    quality_stats_map: Dict[str, int] = {}
    decade_stats_map: Dict[str, int] = {}
    cert_stats_map: Dict[str, int] = {}
    tmdb_matched_count = 0
    kids_friendly_count = 0
    runtimes: List[int] = []

    for m in active_movies:
        if m.get("tmdb_id"):
            tmdb_matched_count += 1
        cert = str(m.get("certification") or "KN")
        cert_stats_map[cert] = cert_stats_map.get(cert, 0) + 1
        if cert in ("KN", "0", "6", "12") and not any(g in (m.get("categories") or []) for g in ("horror", "thriller")):
            kids_friendly_count += 1
        rt = int(m.get("runtime") or 0)
        if rt > 0:
            runtimes.append(rt)
        yr = m.get("year")
        if isinstance(yr, int) and yr > 1900:
            dec = f"{(yr // 10) * 10}-es"
            decade_stats_map[dec] = decade_stats_map.get(dec, 0) + 1
        for lang in (m.get("available_languages") or ["ismeretlen"]):
            lkey = str(lang or "ismeretlen")
            language_stats_map[lkey] = language_stats_map.get(lkey, 0) + 1
        qkey = str(m.get("best_quality") or "ismeretlen")
        quality_stats_map[qkey] = quality_stats_map.get(qkey, 0) + 1
        seen_provs = set()
        for src in m.get("sources", []):
            if src.get("status", "available") != "unavailable":
                prov = str(src.get("provider") or "videa").lower()
                st_entry = provider_stats_map.setdefault(prov, {"provider": prov, "movies": 0, "sources": 0, "tv_compatible": 0})
                st_entry["sources"] += 1
                if prov not in seen_provs:
                    st_entry["movies"] += 1
                    seen_provs.add(prov)
                if src.get("tv_compatible") or src.get("stream_type") == "video":
                    tv_compatible_sources += 1
                    st_entry["tv_compatible"] += 1

    for m in movies:
        if m.get("uncertain"):
            uncertain_movies.append(
                {
                    "id": m["id"],
                    "title": m.get("hungarian_title", ""),
                    "year": m.get("year"),
                    "confidence": m.get("match_confidence", 0.0),
                    "reason": m.get("uncertain_reason", ""),
                }
            )
        for src in m.get("sources", []):
            if src.get("status", "available") == "unavailable":
                broken_sources.append(
                    {
                        "movie_id": m["id"],
                        "title": m.get("hungarian_title", ""),
                        "vcode": src.get("vcode", ""),
                        "error": src.get("last_error", ""),
                        "last_checked": src.get("last_checked", ""),
                    }
                )
            else:
                available_sources += 1

    new_movies_summary = [
        {"id": m["id"], "title": m.get("hungarian_title", ""), "year": m.get("year"), "added_at": m.get("added_at", "")}
        for m in active_movies
        if m["id"] in set(new_movie_ids)
    ]

    # Measure generated database size so far
    db_size_bytes = 0
    for root, _, files in os.walk(staging):
        for fname in files:
            db_size_bytes += os.path.getsize(os.path.join(root, fname))

    status_payload = {
        "online": True,
        "status": "ok",
        "demo_mode": demo_mode,
        "catalog_version": catalog_version,
        "last_successful_update": now_iso,
        "indexer_status": "idle",
        "total_movies": len(active_movies),
        "unavailable_movies": len(broken_movies),
        "new_movies_count": len(new_movies_summary),
        "available_sources_count": available_sources,
        "broken_sources_count": len(broken_sources),
        "database_size_bytes": db_size_bytes,
        "validation": validation_stats,
    }
    _write_pretty_json(os.path.join(staging, "status.json"), status_payload)

    catalog_manifest = {
        "name": "CSOROFLIX Online Katalógus",
        "version": catalog_version,
        "updated_at": now_iso,
        "demo_mode": demo_mode,
        "page_size": page_size,
        "total_movies": len(active_movies),
        "available_sources": available_sources,
        "endpoints": {
            "status": "status.json",
            "featured": "featured.json",
            "latest": "latest.json",
            "popular": "popular.json",
            "genres": "genres.json",
            "all_movies_page": "genres/all/page-001.json",
            "movie_detail_template": "movies/{id}.json",
            "search_index": "search/index.json",
            "live_tv": "live_tv.json",
            "doctor_report": "doctor_report.json",
            "admin_report": "admin_report.json",
        },
        "attribution": {
            "tmdb": "Ez a termék a TMDB API-t használja, de a TMDB nem támogatja és nem tanúsítja.",
            "videa": "A videók a Videa.hu hivatalos beágyazható lejátszóján keresztül jelennek meg.",
        },
    }
    _write_pretty_json(os.path.join(staging, "catalog.json"), catalog_manifest)

    avg_runtime = round(sum(runtimes) / len(runtimes)) if runtimes else 0
    top_rated = [
        {
            "id": m["id"],
            "title": m.get("hungarian_title", ""),
            "year": m.get("year"),
            "rating": m.get("rating", 0),
        }
        for m in sorted(active_movies, key=lambda x: (float(x.get("rating") or 0), float(x.get("popularity") or 0)), reverse=True)[:10]
    ]

    admin_report = {
        "generated_at": now_iso,
        "catalog_version": catalog_version,
        "demo_mode": demo_mode,
        "total_movies": len(active_movies),
        "available_sources": available_sources,
        "tv_compatible_sources": tv_compatible_sources,
        "broken_sources_count": len(broken_sources),
        "tmdb_matched_count": tmdb_matched_count,
        "tmdb_unmatched_count": max(0, len(active_movies) - tmdb_matched_count),
        "kids_friendly_count": kids_friendly_count,
        "avg_runtime_minutes": avg_runtime,
        "provider_stats": sorted(provider_stats_map.values(), key=lambda x: x["sources"], reverse=True),
        "genre_stats": [{"slug": g["slug"], "name": g["name"], "count": g["count"]} for g in genres_meta],
        "language_stats": [{"name": k, "count": v} for k, v in sorted(language_stats_map.items(), key=lambda kv: kv[1], reverse=True)],
        "quality_stats": [{"name": k, "count": v} for k, v in sorted(quality_stats_map.items(), key=lambda kv: kv[1], reverse=True)],
        "decade_stats": [{"name": k, "count": v} for k, v in sorted(decade_stats_map.items(), reverse=True)],
        "certification_stats": [{"name": k, "count": v} for k, v in sorted(cert_stats_map.items(), key=lambda kv: kv[1], reverse=True)],
        "top_rated": top_rated,
        "newly_added": new_movies_summary,
        "broken_sources": broken_sources,
        "duplicates": near_duplicates,
        "uncertain_identifications": uncertain_movies,
        "excluded_ids": excluded_ids,
        "database_size_bytes": db_size_bytes,
    }
    _write_pretty_json(os.path.join(staging, "admin_report.json"), admin_report)

    return {
        "staging_dir": staging,
        "active_movies": active_movies,
        "catalog_version": catalog_version,
        "status_payload": status_payload,
    }
