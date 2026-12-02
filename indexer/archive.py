"""Internet Archive lawful public-domain / open-license direct MP4 movie adapter."""

from __future__ import annotations

import logging
import re
import time
import urllib.parse
from typing import Any, Dict, List, Optional

import requests

from videa import parse_duration_to_seconds

LOGGER = logging.getLogger("csoroflix.archive")

ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
ARCHIVE_META_URL = "https://archive.org/metadata"
ARCHIVE_DOWNLOAD_URL = "https://archive.org/download"
ARCHIVE_IMG_URL = "https://archive.org/services/img"

ARCHIVE_ID_RE = re.compile(r"archive\.org/(?:details|download)/([A-Za-z0-9._-]+)")
ARCHIVE_BLOCKLIST_WORDS = (
    "sex",
    "nudist",
    "naked",
    "erotic",
    "adult",
    "molester",
    "porn",
    "xxx",
    "exploitation",
    "burlesque",
    "strip",
    "marihuana",
    "reefer",
)


def extract_archive_identifier(url_or_id: str) -> Optional[str]:
    val = (url_or_id or "").strip()
    if not val:
        return None
    m = ARCHIVE_ID_RE.search(val)
    if m:
        return m.group(1)
    if "://" not in val and re.match(r"^[A-Za-z0-9._-]{3,120}$", val):
        return val
    return None


def pick_best_mp4_file(files: List[Dict[str, Any]], min_duration_seconds: int = 2400) -> Optional[Dict[str, Any]]:
    """Select the best playable H.264/MPEG4 .mp4 file for Smart TV HTML5 <video>."""
    candidates: List[Dict[str, Any]] = []
    for f in files or []:
        name = (f.get("name") or "").strip()
        if not name.lower().endswith(".mp4"):
            continue
        # Avoid tiny preview/sample clips
        if any(bad in name.lower() for bad in ("sample", "trailer", "preview", "_thumb")):
            continue
        dur = parse_duration_to_seconds(f.get("length"))
        if dur is not None and dur < min_duration_seconds:
            continue
        height_raw = str(f.get("height") or "").strip()
        height = int(height_raw) if height_raw.isdigit() else 0
        size_raw = str(f.get("size") or "").strip()
        size_bytes = int(size_raw) if size_raw.isdigit() else 0
        fmt = (f.get("format") or "").lower()

        score = 0
        if "mpeg4" in fmt or "h.264" in fmt:
            score += 100
        if 480 <= height <= 1080:
            score += 50 + (height // 10)
        elif height > 0:
            score += height // 20
        if "512kb" in name.lower():
            score -= 20
        if size_bytes > 50_000_000:
            score += 15

        candidates.append(
            {
                "name": name,
                "duration_seconds": dur,
                "height": height,
                "size": size_bytes,
                "score": score,
            }
        )
    if not candidates:
        return None
    candidates.sort(key=lambda x: (x["score"], x["size"]), reverse=True)
    return candidates[0]


def height_to_quality(height: int) -> str:
    if height >= 2160:
        return "4K"
    if height >= 1000:
        return "1080p"
    if height >= 700:
        return "720p"
    if height >= 460:
        return "480p"
    return "SD" if height > 0 else "ismeretlen"


class ArchiveClient:
    """Rate-limited client for Internet Archive public-domain feature films."""

    def __init__(self, request_delay: float = 0.6, timeout: int = 15) -> None:
        self.request_delay = max(0.3, float(request_delay))
        self.timeout = timeout
        self._last_req = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "CsoroflixArchiveIndexer/1.0 (+https://github.com)"})

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_req
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self._last_req = time.time()

    def search_feature_films(self, rows: int = 30, page: int = 1) -> List[Dict[str, Any]]:
        self._throttle()
        params = {
            "q": "collection:(feature_films OR sci_fi_horror OR comedy_films) AND mediatype:movies AND format:MPEG4",
            "fl[]": ["identifier", "title", "year", "downloads", "subject"],
            "sort[]": "downloads desc",
            "rows": rows,
            "page": page,
            "output": "json",
        }
        try:
            resp = self.session.get(ARCHIVE_SEARCH_URL, params=params, timeout=self.timeout)
            if resp.status_code != 200:
                return []
            return resp.json().get("response", {}).get("docs", [])
        except Exception as exc:
            LOGGER.warning("Internet Archive search error: %s", exc)
            return []

    def fetch_movie_candidate(self, identifier: str) -> Optional[Dict[str, Any]]:
        self._throttle()
        try:
            resp = self.session.get(f"{ARCHIVE_META_URL}/{urllib.parse.quote(identifier)}", timeout=self.timeout)
            if resp.status_code != 200:
                return None
            data = resp.json()
        except Exception as exc:
            LOGGER.warning("Internet Archive metadata error for %s: %s", identifier, exc)
            return None

        meta = data.get("metadata") or {}
        raw_title = meta.get("title") or identifier
        if isinstance(raw_title, list):
            raw_title = raw_title[0]
        subjects = meta.get("subject") or []
        if isinstance(subjects, str):
            subjects = [s.strip() for s in re.split(r"[;,]", subjects) if s.strip()]
        safety_blob = " ".join([identifier, str(raw_title)] + [str(s) for s in subjects]).lower()
        if any(re.search(rf"\b{re.escape(w)}\b", safety_blob) for w in ARCHIVE_BLOCKLIST_WORDS):
            return None

        files = data.get("files") or []
        best = pick_best_mp4_file(files)
        if not best:
            return None

        year_raw = meta.get("year") or meta.get("date") or ""
        if isinstance(year_raw, list):
            year_raw = year_raw[0]
        m_year = re.search(r"(19\d{2}|20\d{2})", str(year_raw))
        year = int(m_year.group(1)) if m_year else None

        desc = meta.get("description") or ""
        if isinstance(desc, list):
            desc = " ".join(str(x) for x in desc)
        desc = re.sub(r"<[^>]+>", " ", str(desc))
        desc = re.sub(r"\s{2,}", " ", desc).strip()[:600]

        mp4_url = f"{ARCHIVE_DOWNLOAD_URL}/{urllib.parse.quote(identifier)}/{urllib.parse.quote(best['name'])}"
        quality = height_to_quality(best.get("height", 0))
        runtime_min = int((best["duration_seconds"] or 0) // 60)

        return {
            "identifier": identifier,
            "title": str(raw_title).strip(),
            "year": year,
            "description": desc,
            "subjects": [str(s) for s in subjects[:6]],
            "mp4_url": mp4_url,
            "watch_url": f"https://archive.org/details/{urllib.parse.quote(identifier)}",
            "thumbnail_url": f"{ARCHIVE_IMG_URL}/{urllib.parse.quote(identifier)}",
            "quality": quality,
            "runtime_minutes": runtime_min,
        }
