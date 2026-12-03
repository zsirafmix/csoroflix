"""Movie and Videa source deduplication and multi-version grouping."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from tmdb import normalize_for_match, title_similarity


def make_movie_id(tmdb_id: Any, title: str, year: Any, fallback_vcode: str, prefix: str = "videa") -> str:
    if tmdb_id:
        return f"tmdb-{tmdb_id}"
    slug = re.sub(r"[^a-z0-9]+", "-", normalize_for_match(title)).strip("-")[:48]
    clean_prefix = re.sub(r"[^a-z0-9]+", "", (prefix or "videa").lower()) or "videa"
    if slug and year:
        return f"{clean_prefix}-{slug}-{year}"
    if slug:
        return f"{clean_prefix}-{slug}-{fallback_vcode[:6].lower()}"
    return f"{clean_prefix}-{fallback_vcode.lower()}"


def deduplicate_movies(records: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Merge duplicate uploads belonging to the same movie into one movie entry
    with multiple video sources, and flag near-duplicate titles for admin review.
    """
    by_key: Dict[str, Dict[str, Any]] = {}
    seen_source_keys = set()

    def src_uid(src: Dict[str, Any]) -> str:
        return src.get("vcode") or src.get("embed_url") or src.get("watch_url") or ""

    for rec in records:
        movie_id = rec["id"]
        if movie_id not in by_key:
            merged = dict(rec)
            merged_sources: List[Dict[str, Any]] = []
            for src in rec.get("sources", []):
                su = src_uid(src)
                if su and su not in seen_source_keys:
                    seen_source_keys.add(su)
                    merged_sources.append(dict(src))
            merged["sources"] = merged_sources
            by_key[movie_id] = merged
        else:
            existing = by_key[movie_id]
            existing_keys = {src_uid(s) for s in existing.get("sources", [])}
            for src in rec.get("sources", []):
                su = src_uid(src)
                if su and su not in existing_keys:
                    existing_keys.add(su)
                    seen_source_keys.add(su)
                    existing["sources"].append(dict(src))
            # Keep earliest added_at and latest last_checked
            if rec.get("added_at") and (not existing.get("added_at") or rec["added_at"] < existing["added_at"]):
                existing["added_at"] = rec["added_at"]
            if rec.get("last_checked") and rec["last_checked"] > existing.get("last_checked", ""):
                existing["last_checked"] = rec["last_checked"]
            # Aggregate available languages/subtitles/qualities
            for field in ("available_languages", "subtitles"):
                vals = list(existing.get(field, []))
                for v in rec.get(field, []):
                    if v and v not in vals:
                        vals.append(v)
                existing[field] = vals

    deduped = list(by_key.values())

    # Update movie-level aggregates from sources
    for m in deduped:
        langs = []
        subs = []
        quals = []
        for s in m.get("sources", []):
            if s.get("language") and s["language"] not in langs:
                langs.append(s["language"])
            if s.get("subtitles") and s["subtitles"] not in subs:
                subs.append(s["subtitles"])
            if s.get("quality") and s["quality"] not in quals:
                quals.append(s["quality"])
        m["available_languages"] = langs or ["ismeretlen"]
        m["subtitles"] = subs or ["ismeretlen"]
        m["qualities"] = quals or ["ismeretlen"]
        m["best_quality"] = _pick_best_quality(quals)
        statuses = [s.get("status", "available") for s in m.get("sources", [])]
        if any(st == "available" for st in statuses):
            m["availability_status"] = "available"
        elif any(st == "degraded" for st in statuses):
            m["availability_status"] = "degraded"
        else:
            m["availability_status"] = "unavailable"

    # Detect potential remaining near-duplicates (bucketed by first char/word for O(N) speed)
    near_duplicates: List[Dict[str, Any]] = []
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for m in deduped:
        norm = normalize_for_match(m.get("hungarian_title", ""))
        key = norm[:2] if len(norm) >= 2 else norm
        buckets.setdefault(key, []).append(m)

    for group in buckets.values():
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                sim = title_similarity(a.get("hungarian_title", ""), b.get("hungarian_title", ""))
                same_year = a.get("year") and b.get("year") and abs(int(a["year"]) - int(b["year"])) <= 1
                if sim >= 0.88 and (same_year or not a.get("tmdb_id") or not b.get("tmdb_id")):
                    near_duplicates.append(
                        {
                            "movie_a_id": a["id"],
                            "movie_a_title": a.get("hungarian_title", ""),
                            "movie_b_id": b["id"],
                            "movie_b_title": b.get("hungarian_title", ""),
                            "similarity": round(sim, 3),
                        }
                    )
                    if len(near_duplicates) >= 200:
                        return deduped, near_duplicates

    return deduped, near_duplicates


def _pick_best_quality(qualities: List[str]) -> str:
    rank = {"4K": 5, "1080p": 4, "720p": 3, "480p": 2, "SD": 1, "ismeretlen": 0}
    best = "ismeretlen"
    best_score = -1
    for q in qualities:
        sc = rank.get(q, 0)
        if sc > best_score:
            best_score = sc
            best = q
    return best
