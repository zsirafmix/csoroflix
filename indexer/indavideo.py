"""Indavideo.hu lawful discovery, HTML metadata parser, Hungarian audio/subtitle filter, and embed builder."""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
import unicodedata
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from videa import (
    clean_upload_title,
    detect_language_and_subtitles,
    detect_quality,
    is_full_movie_candidate,
    parse_duration_to_seconds,
)

LOGGER = logging.getLogger("csoroflix.indavideo")

INDAVIDEO_BASE = "https://indavideo.hu"
INDAVIDEO_EMBED_BASE = "https://embed.indavideo.hu/player/video"

# Public browse & tag endpoints interleaved between dubbed and Hungarian-subtitled tags
DEFAULT_INDAVIDEO_TAG_SOURCES: List[Tuple[str, str]] = [
    # (tag_slug, target_mode: 'dub' | 'sub')
    ("teljes_film", "dub"),
    ("magyar_feliratos", "sub"),
    ("magyar_szinkron", "dub"),
    ("magyar_felirat", "sub"),
    ("magyarul", "dub"),
    ("feliratos", "sub"),
    ("magyar_film", "dub"),
    ("hunsub", "sub"),
]

INDAVIDEO_WATCH_URL_RE = re.compile(
    r"https?://(?:[a-z0-9-]+\.)?indavideo\.hu/video/([A-Za-z0-9_.\-%]+)",
    re.I,
)
INDAVIDEO_EMBED_URL_RE = re.compile(
    r"https?://(?:embed\.)?indavideo\.hu/player/video/([0-9a-f]{8,16})",
    re.I,
)

# Indavideo uploaders frequently format multi-part episodes or anime packs like "[2/04.]", "58resz", "1-12"
INDAVIDEO_EXTRA_SERIES_RE = re.compile(
    r"(?:"
    r"\[\s*\d+\s*/\s*\d+\.?\]|"
    r"\b\d{1,3}resz\b|"
    r"\b\d{1,3}\s*-\s*\d{1,3}\s*\.?\s*(?:resz|rész|ep)\b|"
    r"_\d{1,3}_resz\b|"
    r"\bteljes\s+sorozat\b|"
    r"\bevadjai\b|"
    r"\b\d{1,2}\.?\s*evad\b"
    r")",
    re.I,
)

NOISE_EXTRA_INDAVIDEO_RE = re.compile(
    r"[\[\(]?\s*(?:indavideo|animegun|kazoku\s*subs|ffnf)\s*[\]\)]?",
    re.I,
)


@dataclass
class IndavideoCandidate:
    slug: str
    video_hash: str
    watch_url: str
    embed_url: str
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
    channel_name: str = ""
    tags: List[str] = field(default_factory=list)
    description: str = ""
    is_full_movie: bool = True
    filter_reason: str = ""
    source_origin: str = "indavideo_tag"
    match_kind: str = ""  # "magyar_hang", "magyar_felirat", or ""

    @property
    def provider_id(self) -> str:
        return self.video_hash or self.slug

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": "indavideo",
            "provider_id": self.provider_id,
            "slug": self.slug,
            "video_hash": self.video_hash,
            "watch_url": self.watch_url,
            "embed_url": self.embed_url,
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
            "channel_name": self.channel_name,
            "tags": self.tags,
            "is_full_movie": self.is_full_movie,
            "filter_reason": self.filter_reason,
            "source_origin": self.source_origin,
            "match_kind": self.match_kind,
        }


def is_indavideo_url(url: str) -> bool:
    val = (url or "").strip().lower()
    return "indavideo.hu/video/" in val or "indavideo.hu/player/video/" in val


def extract_indavideo_id(url: str) -> Optional[str]:
    """Extract either the 10-char player hash or the video URL slug."""
    val = (url or "").strip()
    if not val:
        return None
    m_emb = INDAVIDEO_EMBED_URL_RE.search(val)
    if m_emb:
        return m_emb.group(1).lower()
    m_watch = INDAVIDEO_WATCH_URL_RE.search(val)
    if m_watch:
        return m_watch.group(1)
    return None


def _fold_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def detect_indavideo_language_and_subtitles(
    raw_title: str,
    tags: Optional[List[str]] = None,
    description: str = "",
    source_tag: str = "",
) -> Tuple[str, str, str]:
    """
    Determine whether an Indavideo upload is Hungarian-language or Hungarian-subtitled.
    Returns (language, subtitles, match_kind) where match_kind is one of:
    'magyar_hang', 'magyar_felirat', or ''.
    """
    combined_tags = list(tags or [])
    if source_tag:
        combined_tags.append(source_tag.replace("_", " "))

    lang, sub = detect_language_and_subtitles(f"{raw_title} {description}", combined_tags)

    folded_title = _fold_text(raw_title or "")
    folded_blob = _fold_text(" ".join([raw_title or "", description or ""] + combined_tags))

    sub_re = re.compile(r"(?:magyar\s*felirat\w*|feliratos|felirattal|hunsub|hun[_\s-]*sub|subbed\s*hu)")
    dub_re = re.compile(r"(?:magyar\s*szinkron\w*|szinkronos|szinkronizalt|magyarul|magyar\s*hang|hundub|hun[_\s-]*dub|magyar\s*film)")

    # Explicit title cues override noisy promotional descriptions ("nézz filmeket magyarul" etc.)
    title_has_sub = bool(sub_re.search(folded_title))
    title_has_dub = bool(dub_re.search(folded_title))
    if title_has_sub and not title_has_dub:
        eff_lang = "eredeti" if re.search(r"\b(?:angol|english|japan|japanese|francia|spanyol|nemet)\b", folded_blob) else "feliratos"
        return eff_lang, "magyar", "magyar_felirat"

    # Detect explicit subtitle and dub indicators across title, tags, and description
    has_sub_marker = sub == "magyar" or bool(sub_re.search(folded_blob))
    has_dub_marker = lang == "magyar" or bool(dub_re.search(folded_blob))

    if has_dub_marker and has_sub_marker:
        return "magyar", "magyar", "magyar_hang"
    if has_dub_marker:
        return "magyar", "nincs", "magyar_hang"
    if has_sub_marker:
        eff_lang = "eredeti" if re.search(r"\b(?:angol|english|japan|japanese|francia|spanyol|nemet)\b", folded_blob) else "feliratos"
        return eff_lang, "magyar", "magyar_felirat"

    # Hungarian diacritics + explicitly tagged 'teljes film' or Hungarian film without foreign markers
    has_hu_accents = bool(re.search(r"[áéíóöőúüűÁÉÍÓÖŐÚÜŰ]", raw_title or ""))
    has_foreign_marker = bool(re.search(r"\b(english|eng\s*dub|raw|spanish|french|german|russian|turkish|hindi)\b", folded_blob))
    if has_hu_accents and "teljes film" in folded_blob and not has_foreign_marker:
        return "magyar", "nincs", "magyar_hang"

    return lang, sub, ""


def is_indavideo_movie_candidate(
    raw_title: str,
    duration_seconds: Optional[int],
    min_duration_seconds: int = 3000,
    exclude_episodes: bool = True,
) -> Tuple[bool, str]:
    """Validate that an Indavideo item is a standalone movie >= min_duration_seconds (default 50 min)."""
    ok, reason = is_full_movie_candidate(
        raw_title,
        duration_seconds,
        min_duration_seconds=min_duration_seconds,
        exclude_episodes=exclude_episodes,
    )
    if not ok:
        return False, reason

    if exclude_episodes and INDAVIDEO_EXTRA_SERIES_RE.search(_fold_text(raw_title)):
        return False, "series_episode_indavideo"

    return True, ""


def clean_indavideo_title(raw_title: str) -> Dict[str, Any]:
    pre = NOISE_EXTRA_INDAVIDEO_RE.sub(" ", raw_title or "")
    pre = re.sub(r"(\d{4})([(\[])", r"\1 \2", pre)
    return clean_upload_title(pre)


class IndavideoClient:
    """Rate-limited, robots.txt-compliant Indavideo.hu discovery and metadata client."""

    def __init__(
        self,
        request_delay: float = 10.0,
        timeout: int = 15,
        respect_robots_delay: bool = True,
        user_agent: str = "CsoroflixIndavideoIndexer/1.0 (+https://github.com/zsirafmix/csoroflix)",
    ) -> None:
        self.request_delay = max(0.05, float(request_delay))
        self.timeout = timeout
        self.respect_robots_delay = respect_robots_delay
        self._last_req_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8",
            }
        )
        self._robot_parser: Optional[urllib.robotparser.RobotFileParser] = None
        self._robots_crawl_delay: Optional[float] = None

    def _throttle(self) -> None:
        delay = self.request_delay
        if self.respect_robots_delay and self._robots_crawl_delay:
            delay = max(delay, float(self._robots_crawl_delay))
        elapsed = time.time() - self._last_req_ts
        if elapsed < delay and self._last_req_ts > 0:
            time.sleep(delay - elapsed)
        self._last_req_ts = time.time()

    def _load_robots(self) -> urllib.robotparser.RobotFileParser:
        if self._robot_parser is not None:
            return self._robot_parser
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(f"{INDAVIDEO_BASE}/robots.txt")
        try:
            self._throttle()
            resp = self.session.get(f"{INDAVIDEO_BASE}/robots.txt", timeout=self.timeout)
            if resp.status_code == 200:
                lines = resp.text.splitlines()
                rp.parse(lines)
                cd = rp.crawl_delay("*")
                if cd is not None:
                    self._robots_crawl_delay = float(cd)
                else:
                    # Also parse Crawl-Delay case-insensitively if stdlib missed formatting
                    for ln in lines:
                        m = re.match(r"^\s*crawl-delay\s*:\s*(\d+(?:\.\d+)?)", ln, re.I)
                        if m:
                            self._robots_crawl_delay = float(m.group(1))
                            break
        except Exception as exc:
            LOGGER.warning("Could not fetch Indavideo robots.txt (%s); using Crawl-Delay=10s.", exc)
            rp.parse(["User-agent: *", "Crawl-Delay: 10"])
            self._robots_crawl_delay = 10.0
        self._robot_parser = rp
        return rp

    def can_fetch(self, url: str) -> bool:
        rp = self._load_robots()
        return rp.can_fetch("*", url)

    def _get(self, url: str, retries: int = 3) -> requests.Response:
        if not self.can_fetch(url):
            raise PermissionError(f"Blocked by Indavideo robots.txt: {url}")
        backoff = 2.0
        last_exc: Optional[Exception] = None
        for attempt in range(retries):
            self._throttle()
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code in (429, 500, 502, 503, 504):
                    LOGGER.warning("Indavideo HTTP %s on %s (attempt %s)", resp.status_code, url, attempt + 1)
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                LOGGER.warning("Indavideo request error on %s: %s", url, exc)
                time.sleep(backoff)
                backoff *= 2
        raise RuntimeError(f"Indavideo request failed after {retries} retries: {url} ({last_exc})")

    @staticmethod
    def parse_listing_cards(html_text: str, source_tag: str = "") -> List[Dict[str, Any]]:
        """Parse video cards from indavideo browse or tag search pages."""
        soup = BeautifulSoup(html_text, "lxml")
        cards: List[Dict[str, Any]] = []
        seen_slugs = set()

        for item in soup.select(".item"):
            title_link = item.select_one("a.title[href*='/video/']")
            img_link = item.select_one("a.image[href*='/video/']")
            link = title_link or img_link
            if not link:
                continue
            href = urllib.parse.urljoin(INDAVIDEO_BASE, link["href"])
            # Normalize csimota/other subdomain watch URL cleanly
            slug = extract_indavideo_id(href)
            if not slug or slug in seen_slugs:
                continue
            seen_slugs.add(slug)

            raw_title = ""
            if title_link:
                raw_title = (title_link.get("title") or title_link.get_text(" ", strip=True) or "").strip()
            if not raw_title:
                hidden_slug = item.select_one("input.url_title")
                if hidden_slug and hidden_slug.get("value"):
                    raw_title = hidden_slug["value"].replace("_", " ")

            dur_el = item.select_one(".duration")
            dur_sec = parse_duration_to_seconds(dur_el.get_text(strip=True)) if dur_el else None

            thumb = ""
            if img_link and img_link.get("imageoriginal"):
                thumb = (img_link.get("imageoriginal") or "").strip()
            if not thumb and img_link:
                crop = img_link.select_one(".crop")
                style = (crop.get("style") or "") if crop else ""
                m_bg = re.search(r"url\(([^)]+)\)", style)
                if m_bg:
                    thumb = m_bg.group(1).strip("'\" ")
            if thumb.startswith("//"):
                thumb = "https:" + thumb

            cards.append(
                {
                    "slug": slug,
                    "url": href,
                    "title": raw_title,
                    "duration": dur_sec,
                    "thumbnail_url": thumb,
                    "source_tag": source_tag,
                }
            )
        return cards

    def inspect_public_page(self, watch_url: str) -> Optional[Dict[str, Any]]:
        """Extract untruncated OpenGraph metadata, tags, resolution, and embed hash from an Indavideo page."""
        resp = self._get(watch_url)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "lxml")

        def meta_val(name: str) -> str:
            tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
            return (tag.get("content") or "").strip() if tag else ""

        title = meta_val("og:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
        title = re.sub(r"^indavide[oó]\s*-\s*", "", title, flags=re.I).strip()

        image = meta_val("og:image")
        if image.startswith("//"):
            image = "https:" + image

        desc = meta_val("description")
        if desc.startswith("VIDEÓ -"):
            desc = desc[7:].strip()

        kw_raw = meta_val("keywords")
        tags = [t.strip() for t in kw_raw.split(",") if t.strip() and t.strip().lower() not in ("video", "videó", "videótár")]
        for tag_a in soup.select("a[href*='/search/tag/'], .tags a"):
            t_txt = tag_a.get_text(" ", strip=True)
            if t_txt and t_txt not in tags:
                tags.append(t_txt)

        width_raw = meta_val("video_width")
        height_raw = meta_val("video_height")
        width = int(width_raw) if width_raw.isdigit() else None
        height = int(height_raw) if height_raw.isdigit() else None

        author_raw = meta_val("author")
        channel_name = ""
        m_auth = re.search(r"/profile/([^/]+)/?", author_raw)
        if m_auth:
            channel_name = m_auth.group(1)

        # Find embed hash (`https://embed.indavideo.hu/player/video/<hash>`)
        embed_hash = ""
        for cand_str in (
            meta_val("og:video:secure_url"),
            meta_val("og:video:url"),
            meta_val("og:video"),
            resp.text,
        ):
            m_emb = INDAVIDEO_EMBED_URL_RE.search(cand_str or "")
            if m_emb:
                embed_hash = m_emb.group(1).lower()
                break
            m_vid = re.search(r"[?&]vID=([0-9a-f]{8,16})", cand_str or "", re.I)
            if m_vid:
                embed_hash = m_vid.group(1).lower()
                break

        # Duration fallback if not passed from listing card
        duration_seconds = None
        m_dur = re.search(r'"duration"\s*:\s*(\d+)', resp.text)
        if m_dur:
            duration_seconds = int(m_dur.group(1))
        if duration_seconds is None:
            dur_el = soup.select_one(".duration, .video_length, span.length")
            if dur_el:
                duration_seconds = parse_duration_to_seconds(dur_el.get_text(strip=True))

        return {
            "title": title,
            "thumbnail_url": image,
            "description": desc,
            "tags": tags,
            "width": width,
            "height": height,
            "channel_name": channel_name,
            "video_hash": embed_hash,
            "embed_url": f"{INDAVIDEO_EMBED_BASE}/{embed_hash}" if embed_hash else "",
            "duration_seconds": duration_seconds,
        }

    def build_candidate(
        self,
        watch_url: str,
        source_origin: str = "indavideo_tag",
        overrides: Optional[Dict[str, Any]] = None,
        min_duration_seconds: int = 3000,
    ) -> Optional[IndavideoCandidate]:
        """Fetch page metadata (when needed), classify language/subtitles, and normalize into IndavideoCandidate."""
        slug = extract_indavideo_id(watch_url)
        if not slug:
            return None
        overrides = overrides or {}
        canonical_watch = watch_url if watch_url.startswith("http") else f"{INDAVIDEO_BASE}/video/{slug}"

        meta = self.inspect_public_page(canonical_watch) if not overrides.get("skip_detail_fetch") else {}
        meta = meta or {}

        raw_title = (meta.get("title") or overrides.get("title") or slug.replace("_", " ")).strip()
        duration_seconds = parse_duration_to_seconds(overrides.get("duration")) or meta.get("duration_seconds")
        thumbnail_url = overrides.get("thumbnail_url") or meta.get("thumbnail_url") or ""
        if thumbnail_url.startswith("//"):
            thumbnail_url = "https:" + thumbnail_url
        tags = list(dict.fromkeys((overrides.get("tags") or []) + (meta.get("tags") or [])))
        description = meta.get("description") or overrides.get("description") or ""
        channel_name = meta.get("channel_name") or overrides.get("channel_name") or ""
        video_hash = (meta.get("video_hash") or overrides.get("video_hash") or "").lower()
        embed_url = meta.get("embed_url") or overrides.get("embed_url") or (
            f"{INDAVIDEO_EMBED_BASE}/{video_hash}" if video_hash else canonical_watch
        )
        width = meta.get("width") or overrides.get("width")
        height = meta.get("height") or overrides.get("height")

        is_movie, reason = is_indavideo_movie_candidate(
            raw_title,
            duration_seconds,
            min_duration_seconds=min_duration_seconds,
            exclude_episodes=True,
        )

        lang, sub, match_kind = detect_indavideo_language_and_subtitles(
            raw_title,
            tags=tags,
            description=description,
            source_tag=overrides.get("source_tag", ""),
        )
        if overrides.get("language"):
            lang = overrides["language"]
        if overrides.get("subtitles"):
            sub = overrides["subtitles"]
        if not match_kind and (lang == "magyar" or sub == "magyar"):
            match_kind = "magyar_hang" if lang == "magyar" else "magyar_felirat"

        # Require either Hungarian audio or Hungarian subtitles unless forced in overrides
        if is_movie and not overrides.get("force_full_movie") and lang != "magyar" and sub != "magyar":
            is_movie = False
            reason = "missing_hungarian_audio_or_subtitle"

        if is_movie and duration_seconds is None and not overrides.get("force_full_movie"):
            is_movie = False
            reason = "missing_duration"

        if overrides.get("force_full_movie"):
            is_movie, reason = True, ""

        cleaned = clean_indavideo_title(raw_title)
        quality = overrides.get("quality") or detect_quality(raw_title, width, height)

        return IndavideoCandidate(
            slug=slug,
            video_hash=video_hash,
            watch_url=canonical_watch,
            embed_url=embed_url,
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
            channel_name=channel_name,
            tags=tags,
            description=description,
            is_full_movie=is_movie,
            filter_reason=reason,
            source_origin=source_origin,
            match_kind=match_kind,
        )

    def discover_movie_candidates(
        self,
        limit: int = 15,
        pages_per_source: int = 2,
        min_duration_seconds: int = 3000,
        skip_urls: Optional[set] = None,
        tag_sources: Optional[List[Tuple[str, str]]] = None,
        include_category_browse: bool = True,
    ) -> List[IndavideoCandidate]:
        """
        Discover full-length (>=50 min) Hungarian-audio and Hungarian-subtitled movies on indavideo.hu.
        Pre-filters listing cards by duration and episode patterns before fetching detail pages
        so we strictly minimize requests under Indavideo's Crawl-Delay: 10 policy.
        """
        sources = tag_sources if tag_sources is not None else DEFAULT_INDAVIDEO_TAG_SOURCES
        seen_urls = set(skip_urls or set())
        seen_hashes = set()
        raw_queues_by_mode: Dict[str, List[Tuple[Dict[str, Any], str]]] = {"dub": [], "sub": [], "browse": []}

        # Interleave dub / sub tag sources and browse listing cleanly
        listing_urls: List[Tuple[str, str, str, str]] = []
        for page in range(1, max(1, int(pages_per_source)) + 1):
            for tag_slug, target_mode in sources:
                url = f"{INDAVIDEO_BASE}/search/tag/{urllib.parse.quote(tag_slug)}"
                if page > 1:
                    url = f"{url}?p_uni={page}"
                listing_urls.append((url, f"tag:{tag_slug}", tag_slug, target_mode))
            if include_category_browse:
                browse_url = f"{INDAVIDEO_BASE}/browse?category=film&p_date={page}"
                listing_urls.append((browse_url, "category:film", "", "browse"))

        # Collect pre-filtered listing cards across both dubbed and subtitled queues
        for url, origin, tag_slug, mode in listing_urls:
            if len(raw_queues_by_mode["dub"]) >= limit * 2 and len(raw_queues_by_mode["sub"]) >= limit * 2:
                break
            try:
                resp = self._get(url)
                if resp.status_code != 200:
                    LOGGER.warning("Indavideo listing %s returned HTTP %s", url, resp.status_code)
                    continue
                cards = self.parse_listing_cards(resp.text, source_tag=tag_slug)
                for card in cards:
                    wurl = card["url"]
                    if wurl in seen_urls:
                        continue
                    seen_urls.add(wurl)
                    dur = card.get("duration")
                    if dur is None or dur < min_duration_seconds:
                        continue
                    ok_card, _ = is_indavideo_movie_candidate(
                        card.get("title", ""),
                        dur,
                        min_duration_seconds=min_duration_seconds,
                        exclude_episodes=True,
                    )
                    if not ok_card:
                        continue
                    raw_queues_by_mode.setdefault(mode, []).append((card, origin))
            except Exception as exc:
                LOGGER.warning("Indavideo listing error (%s): %s", url, exc)
                if isinstance(exc, PermissionError):
                    break

        # Round-robin merge dub / sub / browse so Hungarian-dubbed and Hungarian-subtitled are both covered
        raw_card_queue: List[Tuple[Dict[str, Any], str]] = []
        queues = [raw_queues_by_mode["dub"], raw_queues_by_mode["sub"], raw_queues_by_mode["browse"]]
        max_len = max((len(q) for q in queues), default=0)
        for idx in range(max_len):
            for q in queues:
                if idx < len(q):
                    raw_card_queue.append(q[idx])

        results: List[IndavideoCandidate] = []
        for card, origin in raw_card_queue:
            if len(results) >= limit:
                break
            try:
                cand = self.build_candidate(
                    card["url"],
                    source_origin=origin,
                    overrides={
                        "duration": card.get("duration"),
                        "thumbnail_url": card.get("thumbnail_url", ""),
                        "source_tag": card.get("source_tag", ""),
                    },
                    min_duration_seconds=min_duration_seconds,
                )
                if not cand or not cand.is_full_movie or not cand.video_hash:
                    continue
                if cand.video_hash in seen_hashes:
                    continue
                seen_hashes.add(cand.video_hash)
                results.append(cand)
            except Exception as exc:
                LOGGER.warning("Indavideo detail inspection error (%s): %s", card.get("url"), exc)
        return results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CSOROFLIX Indavideo.hu Magyar / Feliratos Filmindexelő")
    parser.add_argument("--limit", type=int, default=10, help="Max talált filmek száma")
    parser.add_argument("--pages", type=int, default=2, help="Lapozott oldalak száma címkénként")
    parser.add_argument("--min-minutes", type=int, default=50, help="Minimum filmhossz percben")
    parser.add_argument("--delay", type=float, default=10.0, help="Kérések közötti késleltetés másodpercben")
    parser.add_argument("--out-json", default="", help="Opcionális JSON kimeneti fájl")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    client = IndavideoClient(request_delay=args.delay)
    found = client.discover_movie_candidates(
        limit=args.limit,
        pages_per_source=args.pages,
        min_duration_seconds=max(1, args.min_minutes) * 60,
    )
    payload = [c.to_dict() for c in found]
    if args.out_json:
        with open(args.out_json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
