"""Main orchestrator for CSOROFLIX incremental film indexing & catalog generation."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import socket
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from archive import ArchiveClient, extract_archive_identifier
from catalog_generator import generate_catalog
from classifier import classify_movie
from deduplicator import deduplicate_movies, make_movie_id
from demo_data import build_demo_movies
from doctor import CatalogDoctor, verify_staging_database
from indavideo import IndavideoClient, extract_indavideo_id, is_indavideo_url
from live_channels import write_live_tv_file
from okru import OkRuClient, extract_okru_id, is_okru_url
from search_generator import generate_search_index
from tmdb import TMDBClient
from validator import SourceValidator, utc_now_iso
from videa import VIDEAKID_BASE, VIDEAKID_CATEGORY_URLS, VideaClient, extract_vcode, is_videakid_url
from youtube_source import YouTubeDiscoveryClient, extract_youtube_id, is_youtube_url

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEXER_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_DIR = os.path.join(BASE_DIR, "database")
DEFAULT_STATE_FILE = os.path.join(INDEXER_DIR, "state", "movies_state.json")
CURATED_FILE = os.path.join(INDEXER_DIR, "curated_links.json")
EXCLUDED_FILE = os.path.join(INDEXER_DIR, "excluded_ids.json")
OVERRIDES_FILE = os.path.join(INDEXER_DIR, "tmdb_overrides.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
LOGGER = logging.getLogger("csoroflix.main")


def _configure_ci_ipv4_preference() -> None:
    """GitHub Actions Ubuntu runners lack outbound IPv6 routing; prefer IPv4 to avoid dead IPv6 hops."""
    if os.environ.get("GITHUB_ACTIONS", "").lower() != "true":
        return
    try:
        import urllib3.util.connection as urllib3_conn
        urllib3_conn.allowed_gai_family = lambda: socket.AF_INET
    except Exception:
        pass


_configure_ci_ipv4_preference()


def load_json_file(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json_file(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def atomic_swap_database(staging_dir: str, db_dir: str, demo_posters_src: Optional[str] = None) -> None:
    """Replace live database files atomically while preserving run logs."""
    logs_backup = None
    logs_dir = os.path.join(db_dir, "logs")
    if os.path.exists(logs_dir):
        logs_backup = os.path.join(BASE_DIR, ".tmp_logs_backup")
        if os.path.exists(logs_backup):
            shutil.rmtree(logs_backup)
        shutil.copytree(logs_dir, logs_backup)

    if demo_posters_src and os.path.exists(demo_posters_src):
        shutil.copytree(demo_posters_src, os.path.join(staging_dir, "demo-posters"), dirs_exist_ok=True)

    backup_dir = f"{db_dir}.backup"
    if os.path.exists(backup_dir):
        shutil.rmtree(backup_dir)
    if os.path.exists(db_dir):
        shutil.move(db_dir, backup_dir)
    try:
        shutil.move(staging_dir, db_dir)
        if logs_backup and os.path.exists(logs_backup):
            shutil.copytree(logs_backup, os.path.join(db_dir, "logs"), dirs_exist_ok=True)
            shutil.rmtree(logs_backup)
        if os.path.exists(backup_dir):
            shutil.rmtree(backup_dir)
    except Exception:
        if os.path.exists(backup_dir) and not os.path.exists(db_dir):
            shutil.move(backup_dir, db_dir)
        raise


def write_run_log(db_dir: str, summary: Dict[str, Any]) -> str:
    logs_dir = os.path.join(db_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = os.path.join(logs_dir, f"run-{ts}.json")
    save_json_file(log_path, summary)
    save_json_file(os.path.join(logs_dir, "latest_run.json"), summary)
    return log_path


def _emit_catalog_bundle(
    movies: List[Dict[str, Any]],
    db_dir: str,
    near_dups: List[Dict[str, Any]],
    new_movie_ids: List[str],
    excluded_ids: List[str],
    val_stats: Dict[str, Any],
    page_size: int = 24,
    demo_mode: bool = False,
    demo_posters_src: Optional[str] = None,
    tmdb_client: Any = None,
) -> Dict[str, Any]:
    """Run CSOROFLIX Doctor, generate paginated JSON + LIVE EPG, verify integrity, and swap atomically."""
    prev_total = 0
    if not demo_mode and os.path.exists(os.path.join(db_dir, "status.json")):
        prev_status = load_json_file(os.path.join(db_dir, "status.json"), {})
        prev_total = int(prev_status.get("total_movies", 0))

    doctor = CatalogDoctor(tmdb_client=tmdb_client)
    healed_movies, doc_stats = doctor.diagnose_and_heal(movies)

    res = generate_catalog(
        movies=healed_movies,
        output_dir=db_dir,
        near_duplicates=near_dups,
        new_movie_ids=new_movie_ids,
        excluded_ids=excluded_ids,
        validation_stats=val_stats,
        page_size=page_size,
        demo_mode=demo_mode,
    )
    chunk_sz = 25 if demo_mode else 50
    generate_search_index(res["active_movies"], res["staging_dir"], res["catalog_version"], chunk_size=chunk_sz)
    write_live_tv_file(res["staging_dir"], res["active_movies"], res["catalog_version"])
    save_json_file(os.path.join(res["staging_dir"], "doctor_report.json"), doc_stats)

    ok_stage, stage_reason = verify_staging_database(res["staging_dir"], prev_total_movies=0 if demo_mode else prev_total)
    if not ok_stage:
        if os.path.exists(res["staging_dir"]):
            shutil.rmtree(res["staging_dir"])
        raise RuntimeError(f"Hibás adatbázis-frissítés észlelve, visszaállva az előző működő verzióra: {stage_reason}")

    atomic_swap_database(res["staging_dir"], db_dir, demo_posters_src=demo_posters_src)
    res["doctor_report"] = doc_stats
    res["healed_movies"] = healed_movies
    return res


def run_demo_pipeline(db_dir: str) -> Dict[str, Any]:
    LOGGER.info("Building clearly marked [MINTA] demo catalog...")
    tmp_posters = os.path.join(INDEXER_DIR, "state", "demo-posters")
    webos_posters = os.path.join(BASE_DIR, "webos-app", "assets", "demo-posters")
    demo_movies = build_demo_movies([tmp_posters, webos_posters])
    deduped, near_dups = deduplicate_movies(demo_movies)
    res = _emit_catalog_bundle(
        movies=deduped,
        db_dir=db_dir,
        near_dups=near_dups,
        new_movie_ids=[m["id"] for m in deduped[:4]],
        excluded_ids=[],
        val_stats={"checked": len(deduped), "ok": len(deduped), "degraded": 0, "unavailable": 0, "skipped_fresh": 0},
        page_size=24,
        demo_mode=True,
        demo_posters_src=tmp_posters,
    )
    summary = {
        "mode": "demo",
        "timestamp": utc_now_iso(),
        "catalog_version": res["catalog_version"],
        "total_movies": len(res["active_movies"]),
        "demo_mode": True,
        "doctor": res["doctor_report"],
    }
    write_run_log(db_dir, summary)
    LOGGER.info("Demo catalog built: %s movies -> %s", len(res["active_movies"]), db_dir)
    return summary


def is_direct_stream_url(url: str) -> bool:
    return bool(re.search(r"\.(mp4|webm|m3u8)(\?|#|$)", (url or "").strip(), re.I))


def run_indexer_pipeline(
    db_dir: str,
    incremental: bool = True,
    max_discover: int = 30,
    max_validate: int = 60,
    archive_limit: int = 20,
    indavideo_limit: int = 10,
    youtube_limit: int = 10,
    videakid_limit: int = 80,
    videakid_pages: int = 25,
    okru_limit: int = 10,
    fallback_demo_if_empty: bool = False,
) -> Dict[str, Any]:
    tmdb_key = os.environ.get("TMDB_API_KEY", "").strip()
    videa_oapi_key = os.environ.get("VIDEA_OPENAPI_KEY", "").strip()
    videa_origin = os.environ.get("VIDEA_ALLOWED_ORIGIN", "").strip()
    youtube_key = os.environ.get("YOUTUBE_API_KEY", "").strip()

    curated = load_json_file(CURATED_FILE, {"items": []})
    excluded = load_json_file(EXCLUDED_FILE, {"excluded_vcodes": [], "excluded_movie_ids": []})
    overrides = load_json_file(OVERRIDES_FILE, {"overrides": {}}).get("overrides", {})
    excluded_vcodes = set(excluded.get("excluded_vcodes", []))
    excluded_movie_ids = set(excluded.get("excluded_movie_ids", []))

    existing_movies: List[Dict[str, Any]] = []
    if incremental and os.path.exists(DEFAULT_STATE_FILE):
        loaded_state = load_json_file(DEFAULT_STATE_FILE, {"movies": []})
        existing_movies = [m for m in loaded_state.get("movies", []) if not m.get("demo")]

    known_vcodes = {
        src.get("vcode")
        for m in existing_movies
        for src in m.get("sources", [])
        if src.get("vcode")
    }
    known_stream_urls = {
        src.get("embed_url")
        for m in existing_movies
        for src in m.get("sources", [])
        if src.get("embed_url")
    }
    known_indavideo_urls = {
        u
        for m in existing_movies
        for src in m.get("sources", [])
        if src.get("provider") == "indavideo" or is_indavideo_url(src.get("watch_url", "")) or is_indavideo_url(src.get("embed_url", ""))
        for u in (src.get("watch_url"), src.get("embed_url"), src.get("provider_id"))
        if u
    }
    known_youtube_ids = {
        yt_id
        for m in existing_movies
        for src in m.get("sources", [])
        if src.get("provider") == "youtube" or is_youtube_url(src.get("embed_url", ""))
        for yt_id in (src.get("provider_id"), extract_youtube_id(src.get("embed_url", "")), extract_youtube_id(src.get("watch_url", "")))
        if yt_id
    }
    known_okru_ids = {
        ok_id
        for m in existing_movies
        for src in m.get("sources", [])
        if src.get("provider") == "okru" or is_okru_url(src.get("embed_url", "")) or is_okru_url(src.get("watch_url", ""))
        for ok_id in (src.get("provider_id"), extract_okru_id(src.get("embed_url", "")), extract_okru_id(src.get("watch_url", "")))
        if ok_id
    }

    videa = VideaClient(openapi_key=videa_oapi_key, allowed_origin=videa_origin)
    videakid = VideaClient(base_url=VIDEAKID_BASE, request_delay=0.35)
    indavideo = IndavideoClient()
    youtube = YouTubeDiscoveryClient(api_key=youtube_key)
    okru = OkRuClient()
    tmdb = TMDBClient(api_key=tmdb_key, cache_path=os.path.join(INDEXER_DIR, "cache", "tmdb_cache.json"))
    archive = ArchiveClient()

    # 1. Gather new URLs from curated list + optional lawful discovery
    discovered_entries: List[Dict[str, Any]] = []
    direct_curated_entries: List[Dict[str, Any]] = []
    indavideo_curated_entries: List[Dict[str, Any]] = []
    youtube_curated_entries: List[Dict[str, Any]] = []
    okru_curated_entries: List[Dict[str, Any]] = []
    for item in curated.get("items", []):
        url = item.get("url") or ""
        if is_indavideo_url(url):
            ind_id = extract_indavideo_id(url)
            if url not in known_indavideo_urls and (not ind_id or ind_id not in known_indavideo_urls):
                indavideo_curated_entries.append({"url": url, "origin": "curated_indavideo", "overrides": item})
            continue
        if is_youtube_url(url):
            yt_id = extract_youtube_id(url)
            if yt_id and yt_id not in known_youtube_ids:
                youtube_curated_entries.append({"url": url, "origin": "curated_youtube", "overrides": item})
            continue
        if is_okru_url(url):
            ok_id = extract_okru_id(url)
            if ok_id and ok_id not in known_okru_ids:
                okru_curated_entries.append({"url": url, "origin": "curated_okru", "overrides": item})
            continue
        if is_direct_stream_url(url) or extract_archive_identifier(url):
            if url not in known_stream_urls and item.get("embed_url", url) not in known_stream_urls:
                direct_curated_entries.append({"url": url, "origin": "curated_direct", "overrides": item})
            continue
        vc = extract_vcode(url)
        if vc and vc not in excluded_vcodes and vc not in known_vcodes:
            discovered_entries.append({"url": url, "origin": "curated", "overrides": item})

    discovery_stats: Dict[str, Any] = {
        "openapi_candidates": 0,
        "category_candidates": 0,
        "videakid_candidates": 0,
        "indavideo_candidates": 0,
        "youtube_candidates": 0,
        "okru_candidates": 0,
        "openapi_disabled": False,
    }

    if max_discover > 0:
        if videa_oapi_key:
            for tag in ("teljes film", "magyar film", "teljesfilm"):
                if videa._openapi_broken or getattr(videa, "_network_unreachable", False):
                    break
                try:
                    oapi_videos = videa.search_openapi_tag(tag, page=1)
                except Exception as exc:
                    LOGGER.warning("Videa OpenAPI tag search skipped (%s): %s", tag, exc)
                    break
                for v in oapi_videos:
                    vc = v.get("vcode")
                    if vc and vc not in excluded_vcodes and vc not in known_vcodes:
                        discovered_entries.append(
                            {
                                "url": f"https://videa.hu/player?v={vc}",
                                "origin": "openapi_tag",
                                "overrides": {
                                    "title": v.get("title", ""),
                                    "duration": v.get("duration"),
                                    "thumbnail_url": v.get("still") or v.get("thumbnail", ""),
                                },
                            }
                        )
                        discovery_stats["openapi_candidates"] += 1
            discovery_stats["openapi_disabled"] = bool(videa._openapi_broken)

        remaining_quota = max(0, max_discover - discovery_stats["openapi_candidates"])
        if remaining_quota > 0 and not getattr(videa, "_network_unreachable", False):
            skip_set = excluded_vcodes | known_vcodes | {extract_vcode(e["url"]) for e in discovered_entries if extract_vcode(e["url"])}
            try:
                cat_cands = videa.discover_category_candidates(
                    limit=remaining_quota,
                    max_pages=max(10, min(25, max_discover)),
                    skip_vcodes=skip_set,
                )
            except Exception as exc:
                LOGGER.warning("Videa category discovery skipped: %s", exc)
                cat_cands = []
            for card in cat_cands:
                vc = card.get("vcode")
                if vc and vc not in excluded_vcodes and vc not in known_vcodes:
                    discovered_entries.append(
                        {
                            "url": card["url"],
                            "origin": "category_page",
                            "overrides": {
                                "title": card.get("title", ""),
                                "duration": card.get("duration"),
                                "thumbnail_url": card.get("thumbnail_url", ""),
                                "channel_name": card.get("channel_name", ""),
                                "quality": card.get("quality"),
                            },
                        }
                    )
                    discovery_stats["category_candidates"] += 1

    if videakid_limit > 0:
        cursor_path = os.path.join(INDEXER_DIR, "state", "videakid_cursor.json")
        kid_cursors = load_json_file(cursor_path, {})
        if not isinstance(kid_cursors, dict):
            kid_cursors = {}
        skip_kid = excluded_vcodes | known_vcodes | {extract_vcode(e["url"]) for e in discovered_entries if extract_vcode(e["url"])}
        kid_collected = 0
        ordered_kid_cats = sorted(
            VIDEAKID_CATEGORY_URLS,
            key=lambda u: 0 if ("/bab" in u or "/termeszet" in u) else (1 if "/mese" in u else (2 if u.rstrip("/") == VIDEAKID_BASE else 3)),
        )
        num_kid_cats = max(1, len(ordered_kid_cats))
        for cat_idx, kid_cat_url in enumerate(ordered_kid_cats):
            remaining_total = max(0, videakid_limit - kid_collected)
            if remaining_total <= 0:
                break
            cats_left = max(1, num_kid_cats - cat_idx)
            cat_quota = max(1, (remaining_total + cats_left - 1) // cats_left)
            cat_genres = ["Dokumentumfilm", "Családi"] if "/termeszet" in kid_cat_url else ["Animáció", "Családi"]
            saved_start = max(1, int(kid_cursors.get(kid_cat_url, 1) or 1))
            batch_cards: List[Dict[str, Any]] = []
            # Always scan newest pages 1..3 when rotating deeper so fresh uploads never wait
            if saved_start > 1:
                batch_cards.extend(
                    videakid.discover_category_candidates(
                        category_url=kid_cat_url,
                        limit=cat_quota,
                        max_pages=3,
                        start_page=1,
                        skip_vcodes=skip_kid,
                        min_duration_seconds=2100,
                    )
                )
            deep_limit = max(0, cat_quota - len(batch_cards))
            if deep_limit > 0:
                deep_cards = videakid.discover_category_candidates(
                    category_url=kid_cat_url,
                    limit=deep_limit,
                    max_pages=max(1, int(videakid_pages)),
                    start_page=saved_start,
                    skip_vcodes=skip_kid,
                    min_duration_seconds=2100,
                )
                batch_cards.extend(deep_cards)
                if getattr(videakid, "last_page_exhausted", False):
                    kid_cursors[kid_cat_url] = 1
                else:
                    kid_cursors[kid_cat_url] = int(getattr(videakid, "last_scanned_page", saved_start)) + 1
            for card in batch_cards:
                vc = card.get("vcode")
                if not vc or vc in skip_kid:
                    continue
                skip_kid.add(vc)
                discovered_entries.append(
                    {
                        "url": card["url"],
                        "origin": "videakid_category",
                        "overrides": {
                            "title": card.get("title", ""),
                            "duration": card.get("duration"),
                            "thumbnail_url": card.get("thumbnail_url", ""),
                            "channel_name": card.get("channel_name", ""),
                            "quality": card.get("quality"),
                            "genres": cat_genres,
                            "certification": "6",
                            "min_duration_seconds": 2100,
                        },
                    }
                )
                discovery_stats["videakid_candidates"] += 1
                kid_collected += 1
        save_json_file(cursor_path, kid_cursors)

    # Deduplicate pending discoveries by vcode
    pending_by_vcode: Dict[str, Dict[str, Any]] = {}
    for entry in discovered_entries:
        vc = extract_vcode(entry["url"])
        if vc and vc not in pending_by_vcode:
            pending_by_vcode[vc] = entry
        if len(pending_by_vcode) >= (max_discover + videakid_limit) and entry["origin"] not in ("curated", "videakid_category"):
            continue

    new_records: List[Dict[str, Any]] = []
    new_movie_ids: List[str] = []
    filtered_out: List[Dict[str, str]] = []
    now_iso = utc_now_iso()

    for vc, entry in pending_by_vcode.items():
        ov = entry.get("overrides") or {}
        client_for_url = videakid if is_videakid_url(entry["url"]) else videa
        try:
            cand = client_for_url.build_candidate(entry["url"], source_origin=entry["origin"], overrides=ov)
        except Exception as exc:
            LOGGER.warning("Skipping candidate %s (%s): %s", vc, entry.get("url"), exc)
            continue
        if not cand:
            continue
        if not cand.is_full_movie:
            filtered_out.append({"vcode": cand.vcode, "title": cand.raw_title, "reason": cand.filter_reason})
            continue

        override_tmdb = overrides.get(cand.vcode) or ov.get("tmdb_id")
        tmdb_details, confidence = tmdb.match_candidate(
            cand.hungarian_title_guess,
            cand.original_title_guess,
            cand.year_guess,
            override_tmdb_id=override_tmdb,
        )

        raw_genres = ov.get("genres") or []
        if isinstance(raw_genres, str):
            raw_genres = [g.strip() for g in raw_genres.split(",") if g.strip()]

        merged_meta = tmdb_details or {
            "tmdb_id": None,
            "hungarian_title": cand.hungarian_title_guess,
            "original_title": cand.original_title_guess or cand.hungarian_title_guess,
            "year": cand.year_guess,
            "genres": raw_genres,
            "overview": ov.get("overview") or (
                "Teljes mese- és családi film a VideaKid kínálatából."
                if getattr(cand, "provider", "") == "videakid"
                else "Teljes film a Videa kínálatából. Részletes TMDB-leírás hamarosan frissül."
            ),
            "runtime": int(ov.get("runtimeMinutes") or (cand.duration_seconds // 60 if cand.duration_seconds else 0)),
            "rating": float(ov.get("rating") or 0.0),
            "popularity": float(ov.get("popularity") or 10.0),
            "certification": ov.get("certification") or "KN",
            "director": ov.get("director") or "Ismeretlen",
            "cast": ov.get("cast") or [],
            "poster_url": cand.thumbnail_url,
            "poster_large_url": cand.thumbnail_url,
            "backdrop_url": cand.thumbnail_url,
            "keywords": ov.get("keywords") or [],
            "tmdb_recommendations": [],
            "origin_countries": ov.get("origin_countries") or [],
            "original_language": ov.get("original_language") or "",
        }
        cls = classify_movie(merged_meta, confidence=confidence)
        movie_id = make_movie_id(merged_meta.get("tmdb_id"), merged_meta["hungarian_title"], merged_meta.get("year"), cand.vcode)
        if movie_id in excluded_movie_ids:
            continue

        src_provider = getattr(cand, "provider", "videa") or "videa"
        src_label_prefix = "VideaKid" if src_provider == "videakid" else "Videa"
        record = {
            "id": movie_id,
            **merged_meta,
            "categories": cls["categories"],
            "sources": [
                {
                    "vcode": cand.vcode,
                    "provider": src_provider,
                    "stream_type": "iframe",
                    "label": f"{src_label_prefix} ({cand.quality}, {cand.language})",
                    "watch_url": cand.watch_url,
                    "embed_url": cand.embed_url,
                    "language": cand.language,
                    "subtitles": cand.subtitles,
                    "quality": cand.quality,
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now_iso,
                    "last_error": "",
                }
            ],
            "available_languages": [cand.language],
            "subtitles": [cand.subtitles],
            "qualities": [cand.quality],
            "best_quality": cand.quality,
            "added_at": now_iso,
            "last_checked": now_iso,
            "availability_status": "available",
            "uncertain": cls["uncertain"],
            "uncertain_reason": cls["uncertain_reason"],
            "match_confidence": cls["match_confidence"],
            "demo": False,
        }
        new_records.append(record)
        new_movie_ids.append(movie_id)

    # Process Internet Archive & direct MP4/HLS sources (natively playable on LG webOS 4.x!)
    archive_candidates: List[Dict[str, Any]] = []
    for entry in direct_curated_entries:
        ov = entry.get("overrides") or {}
        url = entry["url"]
        if is_direct_stream_url(url):
            archive_candidates.append({
                "identifier": ov.get("id") or f"direct-{abs(hash(url)) % 10000000}",
                "title": ov.get("title") or "Közvetlen videó",
                "year": ov.get("year"),
                "description": ov.get("overview") or "Közvetlen MP4/HLS filmforrás (TV-n közvetlenül lejátszható).",
                "subjects": ov.get("genres") or ["Klasszikus"],
                "mp4_url": url,
                "watch_url": url,
                "thumbnail_url": ov.get("thumbnail_url") or "",
                "quality": ov.get("quality") or "HD",
                "runtime_minutes": int(ov.get("runtimeMinutes") or 0),
                "tmdb_id": ov.get("tmdb_id"),
                "language": ov.get("language") or "eredeti",
                "subtitles": ov.get("subtitles") or "ismeretlen",
            })
        else:
            arc_id = extract_archive_identifier(url)
            if arc_id:
                cand_arc = archive.fetch_movie_candidate(arc_id)
                if cand_arc:
                    archive_candidates.append(cand_arc)

    if archive_limit > 0:
        try:
            docs = archive.search_feature_films(rows=archive_limit, page=1)
        except Exception as exc:
            LOGGER.warning("Archive.org discovery skipped: %s", exc)
            docs = []
        for doc in docs:
            arc_id = doc.get("identifier")
            if not arc_id:
                continue
            if f"https://archive.org/download/{arc_id}/" in " ".join(known_stream_urls):
                continue
            try:
                cand_arc = archive.fetch_movie_candidate(arc_id)
            except Exception as exc:
                LOGGER.warning("Archive.org candidate skipped (%s): %s", arc_id, exc)
                continue
            if cand_arc and cand_arc["mp4_url"] not in known_stream_urls:
                archive_candidates.append(cand_arc)

    for ac in archive_candidates:
        tmdb_details, confidence = tmdb.match_candidate(
            ac["title"],
            ac["title"],
            ac.get("year"),
            override_tmdb_id=ac.get("tmdb_id"),
        )
        merged_meta = tmdb_details or {
            "tmdb_id": None,
            "hungarian_title": ac["title"],
            "original_title": ac["title"],
            "year": ac.get("year"),
            "genres": ac.get("subjects") or ["Klasszikus"],
            "overview": ac.get("description") or "Közkinccsé vált / szabadon terjeszthető teljes film az Internet Archive gyűjteményéből.",
            "runtime": ac.get("runtime_minutes") or 0,
            "rating": 7.0,
            "popularity": 25.0,
            "certification": "KN",
            "director": "Ismeretlen",
            "cast": [],
            "poster_url": ac.get("thumbnail_url") or "",
            "poster_large_url": ac.get("thumbnail_url") or "",
            "backdrop_url": ac.get("thumbnail_url") or "",
            "keywords": ["public domain", "internet archive"],
            "tmdb_recommendations": [],
            "origin_countries": [],
            "original_language": "en",
        }
        cls = classify_movie(merged_meta, confidence=confidence if tmdb_details else 0.85)
        cats = list(cls["categories"])
        if "kozvetlen-lejatszas" not in cats:
            cats.insert(0, "kozvetlen-lejatszas")
        movie_id = make_movie_id(merged_meta.get("tmdb_id"), merged_meta["hungarian_title"], merged_meta.get("year"), ac["identifier"][:16])
        if movie_id in excluded_movie_ids:
            continue
        lang = ac.get("language") or "eredeti"
        sub = ac.get("subtitles") or "nincs"
        record = {
            "id": movie_id,
            **merged_meta,
            "categories": cats,
            "sources": [
                {
                    "vcode": "",
                    "provider": "archive",
                    "stream_type": "video",
                    "label": f"Közvetlen MP4 ({ac['quality']}, Internet Archive)",
                    "watch_url": ac["watch_url"],
                    "embed_url": ac["mp4_url"],
                    "language": lang,
                    "subtitles": sub,
                    "quality": ac["quality"],
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now_iso,
                    "last_error": "",
                }
            ],
            "available_languages": [lang],
            "subtitles": [sub],
            "qualities": [ac["quality"]],
            "best_quality": ac["quality"],
            "added_at": now_iso,
            "last_checked": now_iso,
            "availability_status": "available",
            "uncertain": False,
            "uncertain_reason": "",
            "match_confidence": cls["match_confidence"],
            "demo": False,
        }
        new_records.append(record)
        new_movie_ids.append(movie_id)

    # Process Indavideo.hu Hungarian-dubbed & Hungarian-subtitled feature films
    indavideo_candidates = []
    for entry in indavideo_curated_entries:
        try:
            cand_in = indavideo.build_candidate(
                entry["url"],
                source_origin=entry["origin"],
                overrides=entry.get("overrides") or {},
            )
            if cand_in:
                indavideo_candidates.append(cand_in)
        except Exception as exc:
            LOGGER.warning("Indavideo curated candidate skipped (%s): %s", entry.get("url"), exc)

    if indavideo_limit > 0:
        try:
            ind_discovered = indavideo.discover_movie_candidates(
                limit=indavideo_limit,
                pages_per_source=2,
                min_duration_seconds=3000,
                skip_urls=known_indavideo_urls | {e["url"] for e in indavideo_curated_entries},
            )
            indavideo_candidates.extend(ind_discovered)
        except Exception as exc:
            LOGGER.warning("Indavideo discovery skipped: %s", exc)

    for ic in indavideo_candidates:
        if not ic.is_full_movie or not ic.video_hash:
            filtered_out.append({"vcode": ic.provider_id, "title": ic.raw_title, "reason": ic.filter_reason or "invalid_indavideo"})
            continue
        if ic.embed_url in known_indavideo_urls or ic.watch_url in known_indavideo_urls or ic.provider_id in known_indavideo_urls:
            continue

        override_tmdb = overrides.get(ic.provider_id) or overrides.get(ic.slug)
        tmdb_details, confidence = tmdb.match_candidate(
            ic.hungarian_title_guess,
            ic.original_title_guess,
            ic.year_guess,
            override_tmdb_id=override_tmdb,
        )
        merged_meta = tmdb_details or {
            "tmdb_id": None,
            "hungarian_title": ic.hungarian_title_guess,
            "original_title": ic.original_title_guess or ic.hungarian_title_guess,
            "year": ic.year_guess,
            "genres": [],
            "overview": ic.description or "Teljes film az Indavideo kínálatából. Részletes TMDB-leírás hamarosan frissül.",
            "runtime": ic.duration_seconds // 60 if ic.duration_seconds else 0,
            "rating": 0.0,
            "popularity": 12.0,
            "certification": "KN",
            "director": "Ismeretlen",
            "cast": [],
            "poster_url": ic.thumbnail_url,
            "poster_large_url": ic.thumbnail_url,
            "backdrop_url": ic.thumbnail_url,
            "keywords": ic.tags[:12],
            "tmdb_recommendations": [],
            "origin_countries": [],
            "original_language": "hu" if ic.language == "magyar" else "",
        }
        cls = classify_movie(merged_meta, confidence=confidence)
        movie_id = make_movie_id(
            merged_meta.get("tmdb_id"),
            merged_meta["hungarian_title"],
            merged_meta.get("year"),
            ic.provider_id,
            prefix="indavideo",
        )
        if movie_id in excluded_movie_ids:
            continue

        lang_label = "magyar szinkron" if ic.language == "magyar" else f"{ic.language} / magyar felirat"
        record = {
            "id": movie_id,
            **merged_meta,
            "categories": cls["categories"],
            "sources": [
                {
                    "vcode": "",
                    "provider": "indavideo",
                    "provider_id": ic.provider_id,
                    "stream_type": "iframe",
                    "label": f"Indavideo ({ic.quality}, {lang_label})",
                    "watch_url": ic.watch_url,
                    "embed_url": ic.embed_url,
                    "language": ic.language,
                    "subtitles": ic.subtitles,
                    "quality": ic.quality,
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now_iso,
                    "last_error": "",
                }
            ],
            "available_languages": [ic.language],
            "subtitles": [ic.subtitles],
            "qualities": [ic.quality],
            "best_quality": ic.quality,
            "added_at": now_iso,
            "last_checked": now_iso,
            "availability_status": "available",
            "uncertain": cls["uncertain"],
            "uncertain_reason": cls["uncertain_reason"],
            "match_confidence": cls["match_confidence"],
            "demo": False,
        }
        new_records.append(record)
        new_movie_ids.append(movie_id)
        discovery_stats["indavideo_candidates"] += 1
        known_indavideo_urls.update({ic.embed_url, ic.watch_url, ic.provider_id})

    # Process YouTube (@TE_MOZID / API v3) & VideoCentrum full Hungarian feature films
    yt_candidates = []
    for entry in youtube_curated_entries:
        try:
            yc_in = youtube.build_candidate(
                entry["url"],
                source_origin=entry["origin"],
                overrides=entry.get("overrides") or {},
            )
            if yc_in:
                yt_candidates.append(yc_in)
        except Exception as exc:
            LOGGER.warning("YouTube curated candidate skipped (%s): %s", entry.get("url"), exc)

    if youtube_limit > 0:
        try:
            yt_discovered = youtube.discover_movie_candidates(
                limit=youtube_limit,
                min_duration_seconds=3000,
                skip_ids=known_youtube_ids | {extract_youtube_id(e["url"]) for e in youtube_curated_entries if extract_youtube_id(e["url"])},
            )
            yt_candidates.extend(yt_discovered)
        except Exception as exc:
            LOGGER.warning("YouTube discovery skipped: %s", exc)

    for yc in yt_candidates:
        if not yc.is_full_movie or yc.video_id in known_youtube_ids:
            if not yc.is_full_movie:
                filtered_out.append({"vcode": yc.video_id, "title": yc.raw_title, "reason": yc.filter_reason or "invalid_youtube"})
            continue

        override_tmdb = overrides.get(yc.video_id)
        tmdb_details, confidence = tmdb.match_candidate(
            yc.hungarian_title_guess,
            yc.original_title_guess,
            yc.year_guess,
            override_tmdb_id=override_tmdb,
        )
        merged_meta = tmdb_details or {
            "tmdb_id": None,
            "hungarian_title": yc.hungarian_title_guess,
            "original_title": yc.original_title_guess or yc.hungarian_title_guess,
            "year": yc.year_guess,
            "genres": [],
            "overview": yc.description[:400] or "Teljes magyar film a YouTube / VideoCentrum kínálatából.",
            "runtime": yc.duration_seconds // 60 if yc.duration_seconds else 0,
            "rating": 0.0,
            "popularity": 14.0,
            "certification": "KN",
            "director": yc.channel_name or "Ismeretlen",
            "cast": [],
            "poster_url": yc.thumbnail_url,
            "poster_large_url": yc.thumbnail_url,
            "backdrop_url": yc.thumbnail_url,
            "keywords": yc.tags[:12],
            "tmdb_recommendations": [],
            "origin_countries": [],
            "original_language": "hu" if yc.language == "magyar" else "",
        }
        cls = classify_movie(merged_meta, confidence=confidence)
        movie_id = make_movie_id(
            merged_meta.get("tmdb_id"),
            merged_meta["hungarian_title"],
            merged_meta.get("year"),
            yc.video_id,
            prefix="youtube",
        )
        if movie_id in excluded_movie_ids:
            continue

        lang_label = "magyar szinkron" if yc.language == "magyar" else f"{yc.language} / magyar felirat"
        src_name = yc.channel_name if "te mozid" in (yc.channel_name or "").lower() else "YouTube"
        record = {
            "id": movie_id,
            **merged_meta,
            "categories": cls["categories"],
            "sources": [
                {
                    "vcode": "",
                    "provider": "youtube",
                    "provider_id": yc.video_id,
                    "stream_type": "iframe",
                    "label": f"{src_name} ({yc.quality}, {lang_label})",
                    "watch_url": yc.watch_url,
                    "embed_url": yc.embed_url,
                    "language": yc.language,
                    "subtitles": yc.subtitles,
                    "quality": yc.quality,
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now_iso,
                    "last_error": "",
                }
            ],
            "available_languages": [yc.language],
            "subtitles": [yc.subtitles],
            "qualities": [yc.quality],
            "best_quality": yc.quality,
            "added_at": now_iso,
            "last_checked": now_iso,
            "availability_status": "available",
            "uncertain": cls["uncertain"],
            "uncertain_reason": cls["uncertain_reason"],
            "match_confidence": cls["match_confidence"],
            "demo": False,
        }
        new_records.append(record)
        new_movie_ids.append(movie_id)
        discovery_stats["youtube_candidates"] += 1
        known_youtube_ids.add(yc.video_id)

    # Process OK.ru Hungarian-language & Hungarian-subtitled feature films via BFS related crawl
    okru_candidates = []
    for entry in okru_curated_entries:
        try:
            ok_in = okru.build_candidate(
                entry["url"],
                source_origin=entry["origin"],
                overrides=entry.get("overrides") or {},
            )
            if ok_in:
                okru_candidates.append(ok_in)
        except Exception as exc:
            LOGGER.warning("OK.ru curated candidate skipped (%s): %s", entry.get("url"), exc)

    if okru_limit > 0:
        okru_cursor_path = os.path.join(INDEXER_DIR, "state", "okru_cursor.json")
        okru_cursor = load_json_file(okru_cursor_path, {})
        if not isinstance(okru_cursor, dict):
            okru_cursor = {}
        ok_skip = known_okru_ids | {extract_okru_id(e["url"]) for e in okru_curated_entries if extract_okru_id(e["url"])}
        try:
            ok_discovered, next_okru_cursor = okru.discover_movie_candidates(
                limit=okru_limit,
                max_visits=max(25, okru_limit * 4),
                min_duration_seconds=3000,
                skip_ids=ok_skip,
                cursor_state=okru_cursor,
            )
            okru_candidates.extend(ok_discovered)
            save_json_file(okru_cursor_path, next_okru_cursor)
        except Exception as exc:
            LOGGER.warning("OK.ru discovery skipped: %s", exc)

    for ok in okru_candidates:
        if not ok.is_full_movie or ok.video_id in known_okru_ids:
            if not ok.is_full_movie:
                filtered_out.append({"vcode": ok.video_id, "title": ok.raw_title, "reason": ok.filter_reason or "invalid_okru"})
            continue

        override_tmdb = overrides.get(ok.video_id)
        tmdb_details, confidence = tmdb.match_candidate(
            ok.hungarian_title_guess,
            ok.original_title_guess,
            ok.year_guess,
            override_tmdb_id=override_tmdb,
        )
        merged_meta = tmdb_details or {
            "tmdb_id": None,
            "hungarian_title": ok.hungarian_title_guess,
            "original_title": ok.original_title_guess or ok.hungarian_title_guess,
            "year": ok.year_guess,
            "genres": [],
            "overview": ok.description[:400] or "Teljes magyar film az OK.ru kínálatából.",
            "runtime": ok.duration_seconds // 60 if ok.duration_seconds else 0,
            "rating": 0.0,
            "popularity": 12.0,
            "certification": "KN",
            "director": "Ismeretlen",
            "cast": [],
            "poster_url": ok.thumbnail_url,
            "poster_large_url": ok.thumbnail_url,
            "backdrop_url": ok.thumbnail_url,
            "keywords": ok.tags[:12],
            "tmdb_recommendations": [],
            "origin_countries": [],
            "original_language": "hu" if ok.language == "magyar" else "",
        }
        cls = classify_movie(merged_meta, confidence=confidence)
        movie_id = make_movie_id(
            merged_meta.get("tmdb_id"),
            merged_meta["hungarian_title"],
            merged_meta.get("year"),
            ok.video_id,
            prefix="okru",
        )
        if movie_id in excluded_movie_ids:
            continue

        lang_label = "magyar szinkron" if ok.language == "magyar" else f"{ok.language} / magyar felirat"
        record = {
            "id": movie_id,
            **merged_meta,
            "categories": cls["categories"],
            "sources": [
                {
                    "vcode": "",
                    "provider": "okru",
                    "provider_id": ok.video_id,
                    "stream_type": "iframe",
                    "label": f"OK.ru ({ok.quality}, {lang_label})",
                    "watch_url": ok.watch_url,
                    "embed_url": ok.embed_url,
                    "language": ok.language,
                    "subtitles": ok.subtitles,
                    "quality": ok.quality,
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now_iso,
                    "last_error": "",
                }
            ],
            "available_languages": [ok.language],
            "subtitles": [ok.subtitles],
            "qualities": [ok.quality],
            "best_quality": ok.quality,
            "added_at": now_iso,
            "last_checked": now_iso,
            "availability_status": "available",
            "uncertain": cls["uncertain"],
            "uncertain_reason": cls["uncertain_reason"],
            "match_confidence": cls["match_confidence"],
            "demo": False,
        }
        new_records.append(record)
        new_movie_ids.append(movie_id)
        discovery_stats["okru_candidates"] += 1
        known_okru_ids.add(ok.video_id)

    tmdb.save_cache()

    combined = [
        m for m in existing_movies
        if m["id"] not in excluded_movie_ids
    ] + new_records

    # Filter out excluded vcodes from existing movies
    for m in combined:
        m["sources"] = [s for s in m.get("sources", []) if s.get("vcode") not in excluded_vcodes]
    combined = [m for m in combined if m.get("sources")]

    if not combined and fallback_demo_if_empty:
        LOGGER.warning("No live movies indexed yet; falling back to [MINTA] demo catalog.")
        return run_demo_pipeline(db_dir)

    deduped, near_dups = deduplicate_movies(combined)

    validator = SourceValidator()
    val_stats = validator.validate_incremental(deduped, max_checks=max_validate, force_all=not incremental)

    res = _emit_catalog_bundle(
        movies=deduped,
        db_dir=db_dir,
        near_dups=near_dups,
        new_movie_ids=new_movie_ids,
        excluded_ids=sorted(excluded_vcodes | excluded_movie_ids),
        val_stats=val_stats,
        page_size=24,
        demo_mode=False,
        tmdb_client=tmdb,
    )
    tmdb.save_cache()
    save_json_file(DEFAULT_STATE_FILE, {"updated_at": now_iso, "movies": res["healed_movies"]})

    summary = {
        "mode": "incremental" if incremental else "full",
        "timestamp": now_iso,
        "catalog_version": res["catalog_version"],
        "total_movies": len(res["active_movies"]),
        "new_movies_added": len(new_movie_ids),
        "filtered_out_count": len(filtered_out),
        "discovery": discovery_stats,
        "validation": val_stats,
        "doctor": res["doctor_report"],
        "demo_mode": False,
    }
    write_run_log(db_dir, summary)
    LOGGER.info("Indexing complete: %s", summary)
    return summary


def cmd_add_curated_url(url: str, tmdb_id: Optional[int] = None, title: str = "", language: str = "", quality: str = "") -> None:
    vc = extract_vcode(url)
    arc_id = extract_archive_identifier(url)
    ind_id = extract_indavideo_id(url) if is_indavideo_url(url) else None
    yt_id = extract_youtube_id(url) if is_youtube_url(url) else None
    ok_id = extract_okru_id(url) if is_okru_url(url) else None
    direct = is_direct_stream_url(url)
    if not vc and not arc_id and not ind_id and not yt_id and not ok_id and not direct:
        raise ValueError(f"Érvénytelen filmhivatkozás (Videa, Indavideo, YouTube, OK.ru, Internet Archive vagy közvetlen MP4/HLS URL szükséges): {url}")
    data = load_json_file(CURATED_FILE, {"description": "Engedélyezett filmforrások", "items": []})
    items = [
        it for it in data.get("items", [])
        if (not vc or extract_vcode(it.get("url", "")) != vc) and it.get("url") != url
    ]
    entry: Dict[str, Any] = {"url": url, "added_at": utc_now_iso()}
    if tmdb_id:
        entry["tmdb_id"] = int(tmdb_id)
    if title:
        entry["title"] = title
    if language:
        entry["language"] = language
    if quality:
        entry["quality"] = quality
    items.append(entry)
    data["items"] = items
    save_json_file(CURATED_FILE, data)
    LOGGER.info("Added curated link %s", vc or arc_id or url)


def cmd_exclude_id(target_id: str) -> None:
    data = load_json_file(EXCLUDED_FILE, {"excluded_vcodes": [], "excluded_movie_ids": []})
    vc = extract_vcode(target_id)
    if vc and len(target_id.strip()) == 16 or "videa.hu" in target_id:
        vc_list = set(data.get("excluded_vcodes", []))
        vc_list.add(vc)
        data["excluded_vcodes"] = sorted(vc_list)
    else:
        m_list = set(data.get("excluded_movie_ids", []))
        m_list.add(target_id.strip())
        data["excluded_movie_ids"] = sorted(m_list)
    save_json_file(EXCLUDED_FILE, data)
    LOGGER.info("Excluded %s", target_id)


def cmd_override_tmdb(vcode_or_url: str, tmdb_id: int) -> None:
    vc = extract_vcode(vcode_or_url)
    if not vc:
        raise ValueError(f"Érvénytelen Videa azonosító: {vcode_or_url}")
    data = load_json_file(OVERRIDES_FILE, {"overrides": {}})
    data.setdefault("overrides", {})[vc] = int(tmdb_id)
    save_json_file(OVERRIDES_FILE, data)
    LOGGER.info("Set TMDB override %s -> %s", vc, tmdb_id)


def cmd_import_json(json_path: str) -> int:
    """Import curated Videa movie JSON entries into curated_links.json."""
    incoming = load_json_file(json_path, [])
    if not isinstance(incoming, list):
        raise ValueError("Az importálandó JSON-nak listának kell lennie.")
    data = load_json_file(CURATED_FILE, {"description": "Engedélyezett Videa linkek", "items": []})
    by_vc: Dict[str, Dict[str, Any]] = {}
    for item in data.get("items", []):
        vc = extract_vcode(item.get("url", ""))
        if vc:
            by_vc[vc] = item
    added = 0
    for row in incoming:
        url = row.get("url") or (f"https://videa.hu/player?v={row.get('vcode')}" if row.get("vcode") else "")
        vc = extract_vcode(url)
        if not vc or vc in by_vc:
            continue
        by_vc[vc] = {
            "url": url,
            "title": row.get("title", ""),
            "duration": row.get("duration"),
            "runtimeMinutes": row.get("runtimeMinutes"),
            "genres": row.get("genres", ""),
            "added_at": utc_now_iso(),
        }
        added += 1
    data["items"] = list(by_vc.values())
    save_json_file(CURATED_FILE, data)
    LOGGER.info("Imported %s curated Videa entries (total curated: %s)", added, len(data["items"]))
    return added


def rebuild_encrypted_demo_bundle() -> None:
    """Regenerate webos-app/js/demo-bundle.js with encrypted links and sealed movie payloads."""
    import tempfile

    tmp_posters = os.path.join(INDEXER_DIR, "state", "demo-posters")
    webos_posters = os.path.join(BASE_DIR, "webos-app", "assets", "demo-posters")
    demo_movies = build_demo_movies([tmp_posters, webos_posters])
    deduped, near_dups = deduplicate_movies(demo_movies)
    with tempfile.TemporaryDirectory() as tmp_db:
        res = generate_catalog(
            movies=deduped,
            output_dir=tmp_db,
            near_duplicates=near_dups,
            new_movie_ids=[m["id"] for m in deduped[:4]],
            excluded_ids=[],
            validation_stats={"checked": len(deduped), "ok": len(deduped), "degraded": 0, "unavailable": 0, "skipped_fresh": 0},
            page_size=24,
            demo_mode=True,
        )
        manifest = generate_search_index(res["active_movies"], res["staging_dir"], res["catalog_version"], chunk_size=25)
        live_path = write_live_tv_file(res["staging_dir"], res["active_movies"], res["catalog_version"])
        _, doc_stats = CatalogDoctor().diagnose_and_heal(deduped)
        save_json_file(os.path.join(res["staging_dir"], "doctor_report.json"), doc_stats)
        st = res["staging_dir"]

        def rjson(rel: str) -> Any:
            with open(os.path.join(st, rel), "r", encoding="utf-8") as fh:
                return json.load(fh)

        bundle: Dict[str, Any] = {
            "catalog": rjson("catalog.json"),
            "status": rjson("status.json"),
            "featured": rjson("featured.json"),
            "latest": rjson("latest.json"),
            "popular": rjson("popular.json"),
            "genres": rjson("genres.json"),
            "live_tv": rjson("live_tv.json"),
            "doctor_report": rjson("doctor_report.json"),
            "genre_pages": {},
            "movies": {},
            "search_index": manifest,
            "search_chunks": {},
        }
        genres_dir = os.path.join(st, "genres")
        for slug in os.listdir(genres_dir):
            sdir = os.path.join(genres_dir, slug)
            if os.path.isdir(sdir):
                for fname in sorted(os.listdir(sdir)):
                    if fname.endswith(".json"):
                        bundle["genre_pages"][f"genres/{slug}/{fname}"] = rjson(os.path.join("genres", slug, fname))
        movies_dir = os.path.join(st, "movies")
        for fname in sorted(os.listdir(movies_dir)):
            if fname.endswith(".json"):
                mid = fname[:-5]
                bundle["movies"][mid] = rjson(os.path.join("movies", fname))
        chunks_dir = os.path.join(st, "search", "chunks")
        if os.path.isdir(chunks_dir):
            for fname in sorted(os.listdir(chunks_dir)):
                if fname.endswith(".json"):
                    bundle["search_chunks"][f"search/chunks/{fname}"] = rjson(os.path.join("search", "chunks", fname))

    out_path = os.path.join(BASE_DIR, "webos-app", "js", "demo-bundle.js")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("/* CSOROFLIX - Encrypted Demo Catalog Bundle (ES5) */\n")
        fh.write("window.CSOROFLIX_DEMO_BUNDLE = ")
        json.dump(bundle, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    LOGGER.info("Rebuilt encrypted demo-bundle.js (%s movies)", len(bundle["movies"]))


def reseal_live_catalog(db_dir: str) -> None:
    """Re-emit encrypted database JSON files directly from saved movies_state.json."""
    loaded_state = load_json_file(DEFAULT_STATE_FILE, {"movies": []})
    movies = [m for m in loaded_state.get("movies", []) if not m.get("demo")]
    if not movies:
        LOGGER.warning("No live movies in movies_state.json; skipping live reseal.")
        return
    deduped, near_dups = deduplicate_movies(movies)
    latest_run = load_json_file(os.path.join(db_dir, "logs", "latest_run.json"), {})
    val_stats = latest_run.get("validation") or {"checked": 0, "ok": 0, "degraded": 0, "unavailable": 0, "skipped_fresh": len(deduped)}
    res = _emit_catalog_bundle(
        movies=deduped,
        db_dir=db_dir,
        near_dups=near_dups,
        new_movie_ids=[],
        excluded_ids=[],
        val_stats=val_stats,
        page_size=24,
        demo_mode=False,
    )
    save_json_file(DEFAULT_STATE_FILE, {"updated_at": utc_now_iso(), "movies": res["healed_movies"]})
    LOGGER.info("Resealed live encrypted catalog (%s active movies)", len(res["active_movies"]))


def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="CSOROFLIX Filmindexelő")
    p.add_argument("--db-dir", default=DEFAULT_DB_DIR, help="Kimeneti adatbázis könyvtár")
    p.add_argument("--demo", action="store_true", help="Mintaadatbázis generálása")
    p.add_argument("--reseal-only", action="store_true", help="Meglévő adatbázis és demo csomag újratitkosítása")
    p.add_argument("--full", action="store_true", help="Teljes újraindexelés és ellenőrzés")
    p.add_argument("--incremental", action="store_true", help="Inkrementális frissítés (alapértelmezett)")
    p.add_argument("--max-discover", type=int, default=30, help="Újonnan felderített videók max száma")
    p.add_argument("--max-validate", type=int, default=250, help="Ellenőrzött források max száma")
    p.add_argument("--archive-limit", type=int, default=20, help="Internet Archive közvetlen MP4 filmek száma")
    p.add_argument("--indavideo-limit", type=int, default=10, help="Indavideo magyar / magyar feliratos filmek száma")
    p.add_argument("--youtube-limit", type=int, default=10, help="YouTube (@TE_MOZID / API) és VideoCentrum filmek száma")
    p.add_argument("--videakid-limit", type=int, default=80, help="VideaKid.hu mese- és családi filmek száma")
    p.add_argument("--videakid-pages", type=int, default=25, help="VideaKid.hu kategóriánkénti max oldalakszáma")
    p.add_argument("--okru-limit", type=int, default=10, help="OK.ru magyar nyelvű / feliratos filmek száma")
    p.add_argument("--fallback-demo", action="store_true", help="Mintaadatbázis használata, ha nincs még élő film")
    p.add_argument("--import-json", default="", help="Kurált filmek importálása JSON fájlból")
    p.add_argument("--add-url", default="", help="Engedélyezett Videa URL hozzáadása")
    p.add_argument("--tmdb-id", type=int, default=0, help="Opcionális TMDB-azonosító --add-url vagy --override-tmdb mellé")
    p.add_argument("--title", default="", help="Opcionális cím --add-url mellé")
    p.add_argument("--exclude-id", default="", help="Videa vcode vagy movie_id kizárása")
    p.add_argument("--override-tmdb", default="", help="Videa vcode TMDB felülbírálása (--tmdb-id szükséges)")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.import_json:
        cmd_import_json(args.import_json)
        if not (args.incremental or args.full or args.demo):
            return 0
    if args.add_url:
        cmd_add_curated_url(args.add_url, tmdb_id=args.tmdb_id or None, title=args.title)
        return 0
    if args.exclude_id:
        cmd_exclude_id(args.exclude_id)
        return 0
    if args.override_tmdb:
        if not args.tmdb_id:
            raise ValueError("--override-tmdb használatakor a --tmdb-id kötelező.")
        cmd_override_tmdb(args.override_tmdb, args.tmdb_id)
        return 0
    if args.demo:
        run_demo_pipeline(args.db_dir)
        return 0
    if args.reseal_only:
        reseal_live_catalog(args.db_dir)
        rebuild_encrypted_demo_bundle()
        return 0
    run_indexer_pipeline(
        db_dir=args.db_dir,
        incremental=not args.full,
        max_discover=args.max_discover,
        max_validate=args.max_validate,
        archive_limit=args.archive_limit,
        indavideo_limit=args.indavideo_limit,
        youtube_limit=args.youtube_limit,
        videakid_limit=args.videakid_limit,
        videakid_pages=args.videakid_pages,
        okru_limit=args.okru_limit,
        fallback_demo_if_empty=args.fallback_demo,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
