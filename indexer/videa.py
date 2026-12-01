"""Videa.hu lawful discovery, oEmbed/OpenAPI client, title cleaner, and trailer filter."""

from __future__ import annotations

import gzip
import json
import logging
import re
import time
import unicodedata
import urllib.parse
import urllib.robotparser
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

LOGGER = logging.getLogger("giraffe.videa")

VIDEA_BASE = "https://videa.hu"
VIDEA_OEMBED_URL = "https://videa.hu/oembed/"
VIDEA_OAPI_BASE = "https://videa.hu/oapi/json/"
VIDEA_SITEMAP_INDEX = "https://videa.hu/sitemap/sitemap.xml"

TRAILER_KEYWORDS = (
    "elozetes",
    "előzetes",
    "trailer",
    "teaser",
    "tv spot",
    "tv-spot",
    "klip",
    "reszlet",
    "részlet",
    "werk",
    "making of",
    "bakiparade",
    "bakiparádé",
    "interju",
    "interjú",
    "ajanlo",
    "ajánló",
    "promo",
    "promó",
    "reklam",
    "reklám",
    "intro",
    "outro",
    "opening",
    "ending",
    "soundtrack",
    "zenei video",
    "eloadas",
    "előadás",
)

FULL_MOVIE_HINTS = (
    "teljes film",
    "teljesfilm",
    "full movie",
    "egesz film",
    "egész film",
)

QUALITY_PATTERNS = [
    (re.compile(r"\b(?:2160p|4k|uhd)\b", re.I), "4K"),
    (re.compile(r"\b(?:1080p|full\s*hd|fhd)\b", re.I), "1080p"),
    (re.compile(r"\b(?:720p|hd)\b", re.I), "720p"),
    (re.compile(r"\b(?:480p|dvdrip|dvd)\b", re.I), "480p"),
    (re.compile(r"\b(?:360p|sd|cam|ts)\b", re.I), "SD"),
]

NOISE_PATTERNS = [
    re.compile(r"[\[\(]?\s*(?:teljes\s*film(?:\s+magyarul)?|full\s*movie)\s*[\]\)]?", re.I),
    re.compile(r"[\[\(]?\s*(?:magyarul|magyar\s*szinkron(?:nal)?|szinkronos|szinkronizalt|szinkronizált|hun\s*dub|hundub|hun|hu)\s*[\]\)]?", re.I),
    re.compile(r"[\[\(]?\s*(?:magyar\s*felirat(?:tal|os)?|feliratos|hun\s*sub|hunsub)\s*[\]\)]?", re.I),
    re.compile(r"[\[\(]?\s*(?:2160p|4k|uhd|1080p|720p|480p|360p|full\s*hd|fhd|hd|dvdrip|bdrip|brrip|webrip|web-dl|hdtv|xvid|x264|x265)\s*[\]\)]?", re.I),
    re.compile(r"[\[\(]?\s*(?:videa|indavideo|online|ingyen|filmek|mozi)\s*[\]\)]?", re.I),
]

VCODE_FROM_URL_RE = re.compile(r"(?:[?&]v=|/player/v/|-)([A-Za-z0-9]{16})(?:[/?#&]|$)")
RAW_VCODE_RE = re.compile(r"^[A-Za-z0-9]{16}$")
YEAR_RE = re.compile(r"(?:^|[\s\(\[\.\-_])((?:19[1-9]\d)|(?:20[0-2]\d)|(?:2030))(?:$|[\s\)\]\.\-_])")


@dataclass
class VideaCandidate:
    vcode: str
    watch_url: str
    raw_title: str
    cleaned_title: str
    hungarian_title_guess: str
    original_title_guess: str
    year_guess: Optional[int]
    duration_seconds: Optional[int]
    language: str = "ismeretlen"
    subtitles: str = "ismeretlen"
    quality: str = "ismeretlen"
    thumbnail_url: str = ""
    embed_url: str = ""
    channel_name: str = ""
    tags: List[str] = field(default_factory=list)
    is_full_movie: bool = True
    filter_reason: str = ""
    source_origin: str = "curated"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vcode": self.vcode,
            "watch_url": self.watch_url,
            "raw_title": self.raw_title,
            "cleaned_title": self.cleaned_title,
            "hungarian_title_guess": self.hungarian_title_guess,
            "original_title_guess": self.original_title_guess,
            "year_guess": self.year_guess,
            "duration_seconds": self.duration_seconds,
            "language": self.language,
            "subtitles": self.subtitles,
            "quality": self.quality,
            "thumbnail_url": self.thumbnail_url,
            "embed_url": self.embed_url or f"https://videa.hu/player?v={self.vcode}",
            "channel_name": self.channel_name,
            "tags": self.tags,
            "is_full_movie": self.is_full_movie,
            "filter_reason": self.filter_reason,
            "source_origin": self.source_origin,
        }


def extract_vcode(url_or_id: str) -> Optional[str]:
    """Extract a 16-character Videa vcode from a URL or raw ID."""
    value = (url_or_id or "").strip()
    if not value:
        return None
    if RAW_VCODE_RE.match(value):
        return value
    m = VCODE_FROM_URL_RE.search(value)
    if m:
        return m.group(1)
    return None


def parse_duration_to_seconds(raw: Any) -> Optional[int]:
    """Convert 'HH:MM:SS', 'MM:SS', ISO-8601 'PT1H32M10S', or integer seconds."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = int(raw)
        return val if val > 0 else None
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    iso = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", text, re.I)
    if iso:
        h = int(iso.group(1) or 0)
        m = int(iso.group(2) or 0)
        s = int(iso.group(3) or 0)
        total = h * 3600 + m * 60 + s
        return total if total > 0 else None
    parts = text.split(":")
    if all(p.isdigit() for p in parts):
        nums = [int(p) for p in parts]
        if len(nums) == 2:
            return nums[0] * 60 + nums[1]
        if len(nums) == 3:
            return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return None


def detect_language_and_subtitles(title: str, tags: Optional[List[str]] = None) -> Tuple[str, str]:
    """Infer Hungarian audio or subtitles from explicit upload markers."""
    blob = " ".join([title or ""] + (tags or [])).lower()
    has_dub = bool(re.search(r"\b(magyarul|szinkron\w*|hundub|hun\s*dub|magyar\s*hang)\b", blob))
    has_sub = bool(re.search(r"\b(felirat\w*|magyar\s*felirat\w*|hunsub|hun\s*sub)\b", blob))
    has_eng = bool(re.search(r"\b(angol|english|eredeti\s*nyelv)\b", blob))

    if has_dub and has_sub:
        return "magyar", "magyar"
    if has_dub:
        return "magyar", "nincs"
    if has_sub:
        return "eredeti" if has_eng else "feliratos", "magyar"
    return "ismeretlen", "ismeretlen"


def detect_quality(title: str, width: Optional[int] = None, height: Optional[int] = None) -> str:
    """Detect video quality from explicit resolution metadata or reliable title tags."""
    if height and isinstance(height, int) and height > 0:
        if height >= 2160:
            return "4K"
        if height >= 1000:
            return "1080p"
        if height >= 700:
            return "720p"
        if height >= 460:
            return "480p"
        return "SD"
    for pattern, label in QUALITY_PATTERNS:
        if pattern.search(title or ""):
            return label
    return "ismeretlen"


def clean_upload_title(raw_title: str) -> Dict[str, Any]:
    """Clean upload noise, extract year, and split Hungarian/original titles."""
    text = unicodedata.normalize("NFKC", (raw_title or "").strip())
    year_guess = None
    years = YEAR_RE.findall(text)
    if years:
        # Prefer the last plausible release year in the upload title
        year_guess = int(years[-1])

    cleaned = text
    for pat in NOISE_PATTERNS:
        cleaned = pat.sub(" ", cleaned)

    if year_guess:
        cleaned = re.sub(rf"[\(\[]?\s*{year_guess}\s*[\)\]]?", " ", cleaned)

    # Remove dangling empty brackets and extra separators
    cleaned = re.sub(r"[\(\[\{]\s*[\)\]\}]", " ", cleaned)
    cleaned = re.sub(r"[/_]+", " / " if " / " in cleaned else " ", cleaned)
    cleaned = re.sub(r"\s*[-–—/|]\s*$", "", cleaned)
    cleaned = re.sub(r"^\s*[-–—/|]\s*", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .,-–—/|")

    hu_guess = cleaned
    orig_guess = ""
    if " | " in cleaned:
        parts = [p.strip() for p in cleaned.split(" | ") if p.strip()]
        if len(parts) >= 2:
            hu_guess, orig_guess = parts[0], parts[1]
    elif " / " in cleaned:
        parts = [p.strip() for p in cleaned.split(" / ") if p.strip()]
        if len(parts) >= 2:
            hu_guess, orig_guess = parts[0], parts[1]
    elif " - " in cleaned:
        parts = [p.strip() for p in cleaned.split(" - ") if p.strip()]
        # Split only when both sides look like distinct titles (not subtitle fragments)
        if len(parts) == 2 and len(parts[0]) >= 3 and len(parts[1]) >= 3:
            hu_guess, orig_guess = parts[0], parts[1]

    return {
        "cleaned_title": cleaned or raw_title.strip(),
        "hungarian_title_guess": hu_guess or cleaned or raw_title.strip(),
        "original_title_guess": orig_guess,
        "year_guess": year_guess,
    }


def is_full_movie_candidate(
    raw_title: str,
    duration_seconds: Optional[int],
    min_duration_seconds: int = 2700,
) -> Tuple[bool, str]:
    """Distinguish full-length movies from trailers, clips, and short videos."""
    lower = (raw_title or "").lower()
    has_full_hint = any(hint in lower for hint in FULL_MOVIE_HINTS)

    for kw in TRAILER_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", lower):
            return False, f"trailer_or_clip_keyword:{kw}"

    if duration_seconds is not None:
        if duration_seconds < 600:
            return False, f"too_short:{duration_seconds}s"
        if duration_seconds < min_duration_seconds and not has_full_hint:
            return False, f"under_min_duration:{duration_seconds}s"

    return True, ""


class VideaClient:
    """Rate-limited, robots.txt-compliant Videa discovery and metadata client."""

    def __init__(
        self,
        openapi_key: str = "",
        allowed_origin: str = "",
        request_delay: float = 1.2,
        timeout: int = 15,
        user_agent: str = "GiraffeCinemaIndexer/1.0 (+https://github.com)",
    ) -> None:
        self.openapi_key = (openapi_key or "").strip()
        self.allowed_origin = (allowed_origin or "").strip()
        self.request_delay = max(0.5, float(request_delay))
        self.timeout = timeout
        self._last_req_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8"})
        self._robot_parser: Optional[urllib.robotparser.RobotFileParser] = None

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_req_ts
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self._last_req_ts = time.time()

    def _load_robots(self) -> urllib.robotparser.RobotFileParser:
        if self._robot_parser is not None:
            return self._robot_parser
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(f"{VIDEA_BASE}/robots.txt")
        try:
            self._throttle()
            resp = self.session.get(f"{VIDEA_BASE}/robots.txt", timeout=self.timeout)
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
        except Exception as exc:
            LOGGER.warning("Could not fetch Videa robots.txt (%s); using conservative defaults.", exc)
            rp.parse(["User-agent: *", "Disallow: /profil", "Disallow: /videoim", "Disallow: /kereses/", "Disallow: /video_kereses/"])
        self._robot_parser = rp
        return rp

    def can_fetch(self, url: str) -> bool:
        rp = self._load_robots()
        return rp.can_fetch("*", url)

    def _get(self, url: str, headers: Optional[Dict[str, str]] = None, retries: int = 3) -> requests.Response:
        if not self.can_fetch(url):
            raise PermissionError(f"Blocked by Videa robots.txt: {url}")
        backoff = 1.5
        last_exc: Optional[Exception] = None
        for attempt in range(retries):
            self._throttle()
            try:
                resp = self.session.get(url, headers=headers, timeout=self.timeout)
                if resp.status_code in (429, 500, 502, 503, 504):
                    LOGGER.warning("Videa HTTP %s on %s (attempt %s)", resp.status_code, url, attempt + 1)
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                LOGGER.warning("Videa request error on %s: %s", url, exc)
                time.sleep(backoff)
                backoff *= 2
        raise RuntimeError(f"Videa request failed after {retries} retries: {url} ({last_exc})")

    def fetch_oembed(self, watch_url: str) -> Optional[Dict[str, Any]]:
        """Query Videa's official public oEmbed endpoint."""
        qs = urllib.parse.urlencode({"url": watch_url, "format": "json"})
        resp = self._get(f"{VIDEA_OEMBED_URL}?{qs}")
        if resp.status_code != 200:
            return None
        try:
            return resp.json()
        except ValueError:
            return None

    def fetch_openapi_video_data(self, vcode: str) -> Optional[Dict[str, Any]]:
        """Query official Videa OpenAPI video_data when VIDEA_OPENAPI_KEY is configured."""
        if not self.openapi_key:
            return None
        params = json.dumps({"appId": self.openapi_key, "vcode": vcode}, ensure_ascii=True)
        url = f"{VIDEA_OAPI_BASE}video_data?params={urllib.parse.quote(params)}"
        headers = {}
        if self.allowed_origin:
            headers["Origin"] = self.allowed_origin
            headers["Referer"] = self.allowed_origin.rstrip("/") + "/"
        resp = self._get(url, headers=headers)
        if resp.status_code != 200:
            return None
        data = resp.json()
        if "error" in data:
            LOGGER.warning("Videa OpenAPI error for %s: %s", vcode, data.get("error"))
            return None
        return data

    def search_openapi_tag(self, tag: str, page: int = 1) -> List[Dict[str, Any]]:
        """Query official Videa OpenAPI tag_videos endpoint."""
        if not self.openapi_key:
            return []
        params = json.dumps(
            {"appId": self.openapi_key, "name": tag, "sort": "upload_date", "hits": 10, "offset": max(0, page - 1)},
            ensure_ascii=True,
        )
        url = f"{VIDEA_OAPI_BASE}tag_videos?params={urllib.parse.quote(params)}"
        headers = {}
        if self.allowed_origin:
            headers["Origin"] = self.allowed_origin
            headers["Referer"] = self.allowed_origin.rstrip("/") + "/"
        resp = self._get(url, headers=headers)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if "error" in data:
            LOGGER.warning("Videa OpenAPI tag_videos error (%s): %s", tag, data.get("error"))
            return []
        return data.get("videos", [])

    def inspect_public_page(self, watch_url: str) -> Optional[Dict[str, Any]]:
        """Extract public OpenGraph / JSON-LD metadata from a Videa video page."""
        resp = self._get(watch_url)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "lxml")

        def meta_prop(name: str) -> str:
            tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
            return (tag.get("content") or "").strip() if tag else ""

        title = meta_prop("og:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
        image = meta_prop("og:image")
        width_raw = meta_prop("og:video:width")
        height_raw = meta_prop("og:video:height")
        width = int(width_raw) if width_raw.isdigit() else None
        height = int(height_raw) if height_raw.isdigit() else None

        duration_seconds = None
        upload_date = ""
        author = ""
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                payload = json.loads(script.string or "{}")
                if isinstance(payload, list):
                    payload = payload[0] if payload else {}
                if isinstance(payload, dict) and payload.get("@type") == "VideoObject":
                    duration_seconds = parse_duration_to_seconds(payload.get("duration")) or duration_seconds
                    upload_date = payload.get("uploadDate", upload_date)
                    if isinstance(payload.get("author"), dict):
                        author = payload["author"].get("name", author)
            except Exception:
                continue

        return {
            "title": title,
            "thumbnail_url": image,
            "width": width,
            "height": height,
            "duration_seconds": duration_seconds,
            "upload_date": upload_date,
            "channel_name": author,
        }

    def discover_from_category_pages(self, category_urls: Optional[List[str]] = None, limit: int = 40) -> List[str]:
        """Discover public video URLs from allowed Videa category pages."""
        urls = category_urls or [f"{VIDEA_BASE}/videok/film-animacio"]
        found: List[str] = []
        seen = set()
        for cat_url in urls:
            if not self.can_fetch(cat_url):
                continue
            try:
                resp = self._get(cat_url)
                if resp.status_code != 200:
                    continue
                soup = BeautifulSoup(resp.text, "lxml")
                for a in soup.find_all("a", href=True):
                    href = urllib.parse.urljoin(VIDEA_BASE, a["href"])
                    if "/videok/" in href and extract_vcode(href) and href not in seen:
                        seen.add(href)
                        found.append(href)
                        if len(found) >= limit:
                            return found
            except Exception as exc:
                LOGGER.warning("Category discovery error on %s: %s", cat_url, exc)
        return found

    def discover_from_sitemap(self, max_sitemaps: int = 1, max_urls: int = 50) -> List[str]:
        """Discover public video URLs from Videa's official sitemap index."""
        found: List[str] = []
        try:
            resp = self._get(VIDEA_SITEMAP_INDEX)
            if resp.status_code != 200:
                return found
            root = ET.fromstring(resp.text)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locs = [el.text.strip() for el in root.findall(".//sm:loc", ns) if el.text]
            for sm_url in locs[:max_sitemaps]:
                sm_resp = self._get(sm_url)
                if sm_resp.status_code != 200:
                    continue
                raw_xml = gzip.decompress(sm_resp.content).decode("utf-8", errors="ignore") if sm_url.endswith(".gz") else sm_resp.text
                sm_root = ET.fromstring(raw_xml)
                for loc in sm_root.findall(".//sm:loc", ns):
                    if loc.text and "/videok/" in loc.text and extract_vcode(loc.text):
                        found.append(loc.text.strip())
                        if len(found) >= max_urls:
                            return found
        except Exception as exc:
            LOGGER.warning("Sitemap discovery error: %s", exc)
        return found

    def build_candidate(self, watch_url: str, source_origin: str = "curated", overrides: Optional[Dict[str, Any]] = None) -> Optional[VideaCandidate]:
        """Fetch lawful metadata for a Videa URL and normalize into a VideaCandidate."""
        vcode = extract_vcode(watch_url)
        if not vcode:
            return None
        overrides = overrides or {}
        canonical_watch = watch_url if watch_url.startswith("http") else f"{VIDEA_BASE}/player?v={vcode}"

        raw_title = overrides.get("title", "")
        duration_seconds = parse_duration_to_seconds(overrides.get("duration"))
        thumbnail_url = overrides.get("thumbnail_url", "")
        channel_name = overrides.get("channel_name", "")
        tags = list(overrides.get("tags", []))
        width = overrides.get("width")
        height = overrides.get("height")

        # 1. Try OpenAPI if configured
        oapi = self.fetch_openapi_video_data(vcode)
        if oapi:
            raw_title = raw_title or oapi.get("title", "")
            duration_seconds = duration_seconds or parse_duration_to_seconds(oapi.get("duration"))
            thumbnail_url = thumbnail_url or oapi.get("still") or oapi.get("thumbnail", "")
            if isinstance(oapi.get("channel"), dict):
                channel_name = channel_name or oapi["channel"].get("name", "")
            if not tags and isinstance(oapi.get("tags"), list):
                tags = [t.get("tag", "") for t in oapi["tags"] if isinstance(t, dict) and t.get("tag")]

        # 2. Try public oEmbed only when title or duration is still missing
        has_preloaded_meta = bool(raw_title and duration_seconds is not None)
        if not has_preloaded_meta and (not raw_title or not thumbnail_url) and "/videok/" in canonical_watch:
            oe = self.fetch_oembed(canonical_watch)
            if oe:
                raw_title = raw_title or oe.get("title", "")
                thumbnail_url = thumbnail_url or oe.get("thumbnail_url", "")
                channel_name = channel_name or oe.get("author_name", "")

        # 3. Inspect public video page OG/JSON-LD if still missing duration/title
        if not has_preloaded_meta and (not raw_title or duration_seconds is None) and "/videok/" in canonical_watch:
            meta = self.inspect_public_page(canonical_watch)
            if meta:
                raw_title = raw_title or meta.get("title", "")
                thumbnail_url = thumbnail_url or meta.get("thumbnail_url", "")
                channel_name = channel_name or meta.get("channel_name", "")
                duration_seconds = duration_seconds or meta.get("duration_seconds")
                width = width or meta.get("width")
                height = height or meta.get("height")

        if not raw_title:
            raw_title = f"Ismeretlen videó ({vcode})"

        cleaned = clean_upload_title(raw_title)
        lang, sub = detect_language_and_subtitles(raw_title, tags)
        if overrides.get("language"):
            lang = overrides["language"]
        if overrides.get("subtitles"):
            sub = overrides["subtitles"]

        quality = overrides.get("quality") or detect_quality(raw_title, width, height)
        is_movie, reason = is_full_movie_candidate(raw_title, duration_seconds)
        if overrides.get("force_full_movie"):
            is_movie, reason = True, ""

        return VideaCandidate(
            vcode=vcode,
            watch_url=canonical_watch,
            raw_title=raw_title,
            cleaned_title=cleaned["cleaned_title"],
            hungarian_title_guess=cleaned["hungarian_title_guess"],
            original_title_guess=cleaned["original_title_guess"],
            year_guess=overrides.get("year") or cleaned["year_guess"],
            duration_seconds=duration_seconds,
            language=lang,
            subtitles=sub,
            quality=quality,
            thumbnail_url=thumbnail_url,
            embed_url=f"https://videa.hu/player?v={vcode}",
            channel_name=channel_name,
            tags=tags,
            is_full_movie=is_movie,
            filter_reason=reason,
            source_origin=source_origin,
        )
