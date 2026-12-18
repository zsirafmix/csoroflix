"""CSOROFLIX Doctor: Automated catalog quality diagnostics, repair, and rollback guard."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from deduplicator import deduplicate_movies
from videa import clean_upload_title

LOGGER = logging.getLogger("csoroflix.doctor")

BAD_TITLE_RE = re.compile(
    r"(?:\.(?:mp4|mkv|avi)$|^[\W_\d]+$|teljes\s*film|magyar\s*szinkron|720p|1080p|webrip|hdrip)",
    re.I,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_tv_compatible_source(source: Dict[str, Any]) -> bool:
    """Determine if a source can reliably play on Android TV / Smart TV environments."""
    if source.get("status") == "unavailable":
        return False
    err = (source.get("last_error") or "").lower()
    if err in ("embed_blocked", "tv_incompatible", "private_video", "video_deleted_page"):
        return False
    stream_type = (source.get("stream_type") or "iframe").lower()
    if stream_type == "video":
        return True
    embed = (source.get("embed_url") or "").lower()
    provider = (source.get("provider") or "").lower()
    if provider in ("youtube", "indavideo", "videa", "videakid", "okru") or any(
        h in embed for h in ("youtube.com/embed", "embed.indavideo.hu", "videa.hu/player", "videakid.hu/player", "ok.ru/videoembed")
    ):
        return True
    return False


def compute_source_doctor_status(source: Dict[str, Any]) -> str:
    """
    Map a source into one of the 5 CSOROFLIX Doctor status indicators:
      - 'unavailable' (🔴 Nem elérhető)
      - 'uncertain'   (🟡 Bizonytalan)
      - 'pending'     (⚪ Ellenőrzés alatt)
      - 'tv_compatible' (🔵 TV-kompatibilis)
      - 'verified'    (🟢 Ellenőrzött, működő)
    """
    st = (source.get("status") or "available").lower()
    if st == "unavailable" or source.get("hidden"):
        return "unavailable"
    if st == "degraded" or int(source.get("consecutive_failures", 0)) > 0:
        return "uncertain"
    if not source.get("last_checked"):
        return "pending"
    if is_tv_compatible_source(source):
        return "tv_compatible"
    return "verified"


class CatalogDoctor:
    """Runs automated catalog maintenance checks and repairs without violating upstream rules."""

    def __init__(
        self,
        tmdb_client: Any = None,
        alt_finder: Optional[Callable[[Dict[str, Any]], Optional[Dict[str, Any]]]] = None,
    ) -> None:
        self.tmdb_client = tmdb_client
        self.alt_finder = alt_finder

    def diagnose_and_heal(self, movies: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Execute all catalog health checks, merge duplicates, repair missing fields, and tag statuses."""
        stats: Dict[str, Any] = {
            "generated_at": utc_now_iso(),
            "checks": {
                "deleted_deactivated": 0,
                "private_hidden": 0,
                "bad_title_repaired": 0,
                "duplicates_merged": 0,
                "missing_poster_repaired": 0,
                "missing_hu_overview_repaired": 0,
                "bad_runtime_flagged": 0,
                "broken_embed_alternatives": 0,
                "tv_compatibility_tagged": 0,
                "rollback_guard_active": True,
            },
            "status_counts": {
                "verified": 0,
                "tv_compatible": 0,
                "uncertain": 0,
                "pending": 0,
                "unavailable": 0,
            },
            "total_movies_before": len(movies),
            "total_movies_after": 0,
        }

        # 4. Duplikált film -> Források összevonása
        deduped, near_dups = deduplicate_movies(movies)
        stats["checks"]["duplicates_merged"] = max(0, len(movies) - len(deduped))

        for movie in deduped:
            flags: List[str] = []

            # 1 & 2. Törölt vagy privát videó kezelése forrásszinten
            for src in movie.get("sources", []):
                err = (src.get("last_error") or "").lower()
                if err in ("video_deleted_page", "http_404", "http_410", "youtube_oembed_404", "invalid_youtube_id", "invalid_okru_id"):
                    if src.get("status") != "unavailable":
                        src["status"] = "unavailable"
                        stats["checks"]["deleted_deactivated"] += 1
                elif err == "private_video":
                    src["status"] = "unavailable"
                    src["hidden"] = True
                    stats["checks"]["private_hidden"] += 1

            # 3. Hibás filmcím tisztítása / javítása
            raw_title = (movie.get("hungarian_title") or movie.get("title") or "").strip()
            if not raw_title or len(raw_title) < 2 or BAD_TITLE_RE.search(raw_title):
                cleaned = clean_upload_title(raw_title or movie.get("original_title", ""))
                new_title = (cleaned.get("hungarian_title_guess") or "").strip()
                if new_title and len(new_title) >= 2 and new_title != raw_title:
                    movie["hungarian_title"] = new_title
                    movie["title"] = new_title
                    stats["checks"]["bad_title_repaired"] += 1
                else:
                    flags.append("suspect_title")

            # 5 & 6. Hiányzó poszter / hiányzó magyar leírás pótlása TMDB-vel
            overview = (movie.get("overview") or "").strip()
            needs_poster = not (movie.get("poster_url") or "").strip()
            needs_hu_overview = (
                not overview
                or overview.startswith("(Angol nyelvű")
                or "hamarosan frissül" in overview.lower()
            )
            if self.tmdb_client and (needs_poster or needs_hu_overview or "suspect_title" in flags):
                try:
                    t_meta, conf = self.tmdb_client.match_candidate(
                        movie.get("hungarian_title") or "",
                        movie.get("original_title") or "",
                        movie.get("year"),
                        override_tmdb_id=movie.get("tmdb_id"),
                    )
                    if t_meta and conf >= 0.45:
                        if needs_poster and t_meta.get("poster_url"):
                            movie["poster_url"] = t_meta["poster_url"]
                            movie["poster_large_url"] = t_meta.get("poster_large_url", t_meta["poster_url"])
                            movie["backdrop_url"] = t_meta.get("backdrop_url", movie.get("backdrop_url", ""))
                            stats["checks"]["missing_poster_repaired"] += 1
                        new_ov = (t_meta.get("overview") or "").strip()
                        if needs_hu_overview and new_ov and not new_ov.startswith("(Angol nyelvű"):
                            movie["overview"] = new_ov
                            stats["checks"]["missing_hu_overview_repaired"] += 1
                        if "suspect_title" in flags and t_meta.get("hungarian_title"):
                            movie["hungarian_title"] = t_meta["hungarian_title"]
                            movie["title"] = t_meta["hungarian_title"]
                            flags.remove("suspect_title")
                            stats["checks"]["bad_title_repaired"] += 1
                except Exception as exc:
                    LOGGER.debug("Doctor TMDB refresh skipped for %s: %s", movie.get("id"), exc)

            # 7. Hibás játékidő megjelölése
            rt = movie.get("runtime")
            try:
                rt_val = int(rt) if rt is not None else 0
            except Exception:
                rt_val = 0
            if rt_val <= 0 or rt_val < 45 or rt_val > 360:
                flags.append("suspect_runtime")
                stats["checks"]["bad_runtime_flagged"] += 1

            # 8. Nem működő beágyazás -> alternatív működő forrás keresése vagy előresorolása
            broken_embed = any(
                (s.get("last_error") or "") in ("embed_blocked", "video_deleted_page")
                or s.get("status") == "unavailable"
                for s in movie.get("sources", [])
            )
            working_sources = [s for s in movie.get("sources", []) if s.get("status", "available") != "unavailable"]
            if broken_embed and working_sources:
                movie["sources"] = working_sources + [
                    s for s in movie.get("sources", []) if s.get("status") == "unavailable"
                ]
                stats["checks"]["broken_embed_alternatives"] += 1
            elif broken_embed and not working_sources and self.alt_finder:
                try:
                    alt_src = self.alt_finder(movie)
                    if alt_src:
                        movie.setdefault("sources", []).insert(0, alt_src)
                        stats["checks"]["broken_embed_alternatives"] += 1
                except Exception:
                    pass

            # 9 & Status assignment: TV-kompatibilitás és 5-féle Doctor állapotjelző
            for src in movie.get("sources", []):
                tv_ok = is_tv_compatible_source(src)
                src["tv_compatible"] = tv_ok
                d_stat = compute_source_doctor_status(src)
                if flags and d_stat in ("verified", "tv_compatible"):
                    # Keep metadata warnings visible without breaking playback
                    src["doctor_note"] = ",".join(flags)
                src["doctor_status"] = d_stat
                stats["checks"]["tv_compatibility_tagged"] += 1
                stats["status_counts"][d_stat] = stats["status_counts"].get(d_stat, 0) + 1

            # Aggregate movie availability & highest-priority doctor badge
            all_d = [s.get("doctor_status", "pending") for s in movie.get("sources", [])]
            if any(d == "tv_compatible" for d in all_d):
                movie["doctor_status"] = "tv_compatible"
                movie["availability_status"] = "available"
            elif any(d == "verified" for d in all_d):
                movie["doctor_status"] = "verified"
                movie["availability_status"] = "available"
            elif any(d == "uncertain" for d in all_d):
                movie["doctor_status"] = "uncertain"
                movie["availability_status"] = "degraded"
            elif any(d == "pending" for d in all_d):
                movie["doctor_status"] = "pending"
                movie["availability_status"] = "available"
            else:
                movie["doctor_status"] = "unavailable"
                movie["availability_status"] = "unavailable"

            movie["doctor_flags"] = flags

        stats["total_movies_after"] = len(deduped)
        stats["near_duplicates_detected"] = len(near_dups)
        return deduped, stats


def verify_staging_database(staging_dir: str, prev_total_movies: int = 0) -> Tuple[bool, str]:
    """
    10. Hibás adatbázis-frissítés ellenőrzése swap előtt (visszaállás biztosítása).
    Returns (ok, reason).
    """
    required_files = [
        "catalog.json",
        "status.json",
        "featured.json",
        "latest.json",
        "popular.json",
        "genres.json",
        os.path.join("search", "index.json"),
    ]
    for rel in required_files:
        fp = os.path.join(staging_dir, rel)
        if not os.path.exists(fp):
            return False, f"missing_required_file:{rel}"
        try:
            with open(fp, "r", encoding="utf-8") as fh:
                json.load(fh)
        except Exception as exc:
            return False, f"invalid_json:{rel}:{exc}"

    try:
        with open(os.path.join(staging_dir, "status.json"), "r", encoding="utf-8") as fh:
            st = json.load(fh)
        new_total = int(st.get("total_movies", 0))
        if new_total <= 0:
            return False, "empty_catalog"
        if prev_total_movies >= 20 and new_total < max(5, int(prev_total_movies * 0.25)):
            return False, f"suspicious_drop:{prev_total_movies}->{new_total}"
    except Exception as exc:
        return False, f"status_read_error:{exc}"

    return True, "ok"
