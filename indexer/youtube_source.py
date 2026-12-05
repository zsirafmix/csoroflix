"""YouTube Data API v3, official oEmbed, and VideoCentrum.hu YouTube-ID movie adapter."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import time
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from indavideo import detect_indavideo_language_and_subtitles, is_indavideo_movie_candidate
from videa import (
    clean_upload_title,
    detect_quality,
    parse_duration_to_seconds,
)

LOGGER = logging.getLogger("csoroflix.youtube")

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"
VIDEOCENTRUM_BASE = "https://videocentrum.hu"

DEFAULT_YOUTUBE_HANDLES = ("@TE_MOZID",)
DEFAULT_YOUTUBE_QUERIES = (
    "teljes film magyarul",
    "teljes film magyar szinkronnal",
    "teljes film magyar felirattal",
)
DEFAULT_VIDEOCENTRUM_URLS = (
    f"{VIDEOCENTRUM_BASE}/browse-teljes-filmek-videos-1-date.html",
    f"{VIDEOCENTRUM_BASE}/browse-film-videos-1-date.html",
    f"{VIDEOCENTRUM_BASE}/browse-csaladi-film-videos-1-date.html",
    f"{VIDEOCENTRUM_BASE}/browse-kalandfilm-videos-1-date.html",
)

YOUTUBE_ID_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/|v/|shorts/)|youtu\.be/|img\.youtube\.com/vi/)([A-Za-z0-9_-]{11})",
    re.I,
)
RAW_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
NOISE_EXTRA_YT_RE = re.compile(
    r"[\[\(]?\s*(?:youtube|te\s*mozid|teljes\s*filmek?|gyerektv\.?hu)\s*[\]\)]?",
    re.I,
)


@dataclass
class YouTubeMovieCandidate:
    video_id: str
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
    source_origin: str = "youtube"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": "youtube",
            "provider_id": self.video_id,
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
        }


def is_youtube_url(url: str) -> bool:
    val = (url or "").strip().lower()
    return "youtube.com/" in val or "youtu.be/" in val or "videocentrum.hu/" in val


def extract_youtube_id(url_or_id: str) -> Optional[str]:
    val = (url_or_id or "").strip()
    if not val:
        return None
    if RAW_YT_ID_RE.match(val):
        return val
    m = YOUTUBE_ID_RE.search(val)
    if m:
        return m.group(1)
    return None


def clean_youtube_title(raw_title: str) -> Dict[str, Any]:
    pre = NOISE_EXTRA_YT_RE.sub(" ", raw_title or "")
    pre = re.sub(r"(\d{4})([(\[])", r"\1 \2", pre)
    return clean_upload_title(pre)


class YouTubeDiscoveryClient:
    """
    Combines official YouTube Data API v3 (channels like @TE_MOZID + search when YOUTUBE_API_KEY
    is set), official YouTube oEmbed validation, and lawful VideoCentrum HTML discovery.
    Never scrapes YouTube's disallowed /results or /feeds/videos.xml paths.
    """

    def __init__(
        self,
        api_key: str = "",
        request_delay: float = 0.8,
        timeout: int = 12,
        user_agent: str = "CsoroflixYouTubeIndexer/1.0 (+https://github.com/zsirafmix/csoroflix)",
    ) -> None:
        self.api_key = (api_key or "").strip()
        self._api_broken = False
        self.request_delay = max(0.05, float(request_delay))
        self.timeout = timeout
        self._last_req_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8"})
        self._vc_rp: Optional[urllib.robotparser.RobotFileParser] = None

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_req_ts
        if elapsed < self.request_delay and self._last_req_ts > 0:
            time.sleep(self.request_delay - elapsed)
        self._last_req_ts = time.time()

    def _can_fetch_videocentrum(self, url: str) -> bool:
        if self._vc_rp is None:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"{VIDEOCENTRUM_BASE}/robots.txt")
            try:
                self._throttle()
                r = self.session.get(f"{VIDEOCENTRUM_BASE}/robots.txt", timeout=self.timeout)
                if r.status_code == 200:
                    rp.parse(r.text.splitlines())
            except Exception:
                rp.parse(["User-agent: *", "Allow: /"])
            self._vc_rp = rp
        return self._vc_rp.can_fetch("*", url)

    def fetch_oembed(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Verify live embeddable video via official YouTube oEmbed endpoint."""
        if not RAW_YT_ID_RE.match(video_id or ""):
            return None
        qs = urllib.parse.urlencode({"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"})
        self._throttle()
        try:
            resp = self.session.get(f"{YOUTUBE_OEMBED_URL}?{qs}", timeout=self.timeout)
            if resp.status_code == 200:
                return resp.json()
            return None
        except Exception:
            return None

    def _yt_api_get(self, endpoint: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.api_key or self._api_broken:
            return None
        q = dict(params)
        q["key"] = self.api_key
        self._throttle()
        try:
            resp = self.session.get(f"{YOUTUBE_API_BASE}/{endpoint}", params=q, timeout=self.timeout)
            if resp.status_code in (400, 403):
                body = resp.text.lower()
                if "keyinvalid" in body or "quota" in body or "accessnotconfigured" in body:
                    LOGGER.warning("Disabling YouTube Data API for remainder of run (HTTP %s).", resp.status_code)
                    self._api_broken = True
                return None
            if resp.status_code != 200:
                return None
            return resp.json()
        except Exception as exc:
            LOGGER.warning("YouTube API error on %s: %s", endpoint, exc)
            return None

    def fetch_channel_uploads_via_api(self, handle: str, max_results: int = 25) -> List[Dict[str, Any]]:
        """Use official YouTube Data API v3 forHandle -> uploads playlist -> video details."""
        if not self.api_key or self._api_broken:
            return []
        clean_handle = handle if handle.startswith("@") else f"@{handle}"
        ch = self._yt_api_get("channels", {"part": "contentDetails,snippet", "forHandle": clean_handle})
        if not ch or not ch.get("items"):
            return []
        item0 = ch["items"][0]
        uploads_id = ((item0.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
        ch_title = (item0.get("snippet") or {}).get("title") or clean_handle
        if not uploads_id:
            return []
        pl = self._yt_api_get("playlistItems", {"part": "contentDetails", "playlistId": uploads_id, "maxResults": min(50, max_results)})
        if not pl or not pl.get("items"):
            return []
        vid_ids = [
            it.get("contentDetails", {}).get("videoId")
            for it in pl["items"]
            if it.get("contentDetails", {}).get("videoId")
        ]
        return self.fetch_videos_batch_via_api(vid_ids, origin=f"youtube_channel:{clean_handle}", fallback_channel=ch_title)

    def search_movies_via_api(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        """Search long embeddable YouTube videos via official Data API v3."""
        if not self.api_key or self._api_broken:
            return []
        sr = self._yt_api_get(
            "search",
            {
                "part": "id",
                "q": query,
                "type": "video",
                "videoDuration": "long",
                "videoEmbeddable": "true",
                "relevanceLanguage": "hu",
                "maxResults": min(25, max_results),
            },
        )
        if not sr or not sr.get("items"):
            return []
        vid_ids = [it.get("id", {}).get("videoId") for it in sr["items"] if it.get("id", {}).get("videoId")]
        return self.fetch_videos_batch_via_api(vid_ids, origin="youtube_api_search")

    def fetch_videos_batch_via_api(
        self,
        video_ids: List[str],
        origin: str = "youtube_api",
        fallback_channel: str = "",
    ) -> List[Dict[str, Any]]:
        """Batch fetch duration, embeddable flag, and snippet metadata from YouTube Data API v3."""
        if not self.api_key or self._api_broken or not video_ids:
            return []
        out: List[Dict[str, Any]] = []
        for i in range(0, len(video_ids), 50):
            chunk = [v for v in video_ids[i : i + 50] if v]
            if not chunk:
                continue
            res = self._yt_api_get("videos", {"part": "snippet,contentDetails,status", "id": ",".join(chunk)})
            if not res or not res.get("items"):
                continue
            for it in res["items"]:
                status = it.get("status") or {}
                if status.get("privacyStatus") != "public" or not status.get("embeddable", True):
                    continue
                sn = it.get("snippet") or {}
                cd = it.get("contentDetails") or {}
                thumbs = sn.get("thumbnails") or {}
                thumb_url = (
                    (thumbs.get("high") or {}).get("url")
                    or (thumbs.get("medium") or {}).get("url")
                    or (thumbs.get("default") or {}).get("url")
                    or ""
                )
                out.append(
                    {
                        "video_id": it.get("id"),
                        "title": sn.get("title", ""),
                        "description": sn.get("description", ""),
                        "channel_name": sn.get("channelTitle") or fallback_channel,
                        "tags": sn.get("tags") or [],
                        "duration": parse_duration_to_seconds(cd.get("duration")),
                        "thumbnail_url": thumb_url,
                        "quality": "720p" if cd.get("definition") == "hd" else "SD",
                        "origin": origin,
                    }
                )
        return out

    @staticmethod
    def parse_videocentrum_cards(html_text: str) -> List[Dict[str, Any]]:
        """Extract YouTube video IDs cleanly from VideoCentrum category HTML cards."""
        soup = BeautifulSoup(html_text, "lxml")
        cards: List[Dict[str, Any]] = []
        seen = set()

        for li in soup.select("li.video, .video_i"):
            img = li.select_one("img[src]")
            if not img:
                continue
            img_src = img.get("src") or ""
            vid = extract_youtube_id(img_src)
            if not vid or vid in seen:
                continue
            seen.add(vid)
            a_link = li.select_one("a[href]")
            vc_page_url = urllib.parse.urljoin(VIDEOCENTRUM_BASE, a_link["href"]) if a_link and a_link.get("href") else ""
            raw_title = (img.get("alt") or "").strip()
            if not raw_title:
                song_el = li.select_one(".song_name")
                raw_title = song_el.get_text(" ", strip=True) if song_el else ""
            cards.append(
                {
                    "video_id": vid,
                    "title": raw_title,
                    "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                    "videocentrum_url": vc_page_url,
                    "origin": "videocentrum",
                }
            )
        return cards

    def discover_from_videocentrum(
        self,
        limit: int = 12,
        category_urls: Optional[Tuple[str, ...]] = None,
        skip_ids: Optional[set] = None,
    ) -> List[Dict[str, Any]]:
        """Collect modern YouTube IDs referenced by public VideoCentrum HTML listings."""
        urls = category_urls or DEFAULT_VIDEOCENTRUM_URLS
        seen = set(skip_ids or set())
        collected: List[Dict[str, Any]] = []
        for cat_url in urls:
            if len(collected) >= limit * 2:
                break
            if not self._can_fetch_videocentrum(cat_url):
                continue
            try:
                self._throttle()
                resp = self.session.get(cat_url, timeout=self.timeout)
                if resp.status_code != 200:
                    continue
                for card in self.parse_videocentrum_cards(resp.text):
                    vid = card["video_id"]
                    if vid in seen:
                        continue
                    seen.add(vid)
                    # Pre-filter obvious trailers or short songs before hitting YouTube oEmbed
                    ok_prelim, _ = is_indavideo_movie_candidate(
                        card.get("title", ""),
                        None,
                        min_duration_seconds=3000,
                        exclude_episodes=True,
                    )
                    if not ok_prelim:
                        continue
                    collected.append(card)
                    if len(collected) >= limit * 2:
                        break
            except Exception as exc:
                LOGGER.warning("VideoCentrum discovery error (%s): %s", cat_url, exc)
        return collected

    def build_candidate(
        self,
        url_or_id: str,
        source_origin: str = "youtube",
        overrides: Optional[Dict[str, Any]] = None,
        min_duration_seconds: int = 3000,
        require_hungarian: bool = True,
    ) -> Optional[YouTubeMovieCandidate]:
        vid = extract_youtube_id(url_or_id)
        if not vid:
            return None
        overrides = overrides or {}
        watch_url = f"https://www.youtube.com/watch?v={vid}"
        embed_url = f"https://www.youtube.com/embed/{vid}"

        raw_title = (overrides.get("title") or "").strip()
        channel_name = (overrides.get("channel_name") or "").strip()
        thumbnail_url = (overrides.get("thumbnail_url") or "").strip()
        duration_seconds = parse_duration_to_seconds(overrides.get("duration"))
        description = (overrides.get("description") or "").strip()
        tags = list(overrides.get("tags") or [])

        # Verify liveness & untruncated title/author via official YouTube oEmbed unless already API-fetched
        if not raw_title or not overrides.get("verified_embed"):
            oe = self.fetch_oembed(vid)
            if not oe:
                return None
            raw_title = oe.get("title") or raw_title
            channel_name = oe.get("author_name") or channel_name
            thumbnail_url = thumbnail_url or oe.get("thumbnail_url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

        if not raw_title:
            return None

        is_movie, reason = is_indavideo_movie_candidate(
            raw_title,
            duration_seconds,
            min_duration_seconds=min_duration_seconds,
            exclude_episodes=True,
        )
        # When VideoCentrum or oEmbed lacks duration, allow through only if title explicitly signals full film/mese
        if is_movie and duration_seconds is None and not overrides.get("force_full_movie"):
            low = raw_title.lower()
            if not any(h in low for h in ("teljes film", "teljesfilm", "teljes mese", "teljes rajzfilm", "full movie")):
                is_movie = False
                reason = "missing_duration_and_full_hint"

        lang, sub, match_kind = detect_indavideo_language_and_subtitles(
            raw_title,
            tags=tags,
            description=description,
            source_tag="teljes_film" if "videocentrum" in source_origin else "",
        )
        if overrides.get("language"):
            lang = overrides["language"]
        if overrides.get("subtitles"):
            sub = overrides["subtitles"]
        if lang == "ismeretlen" and "te mozid" in channel_name.lower():
            lang = "magyar"
            sub = "nincs"
            match_kind = "magyar_hang"

        if is_movie and require_hungarian and not overrides.get("force_full_movie") and lang != "magyar" and sub != "magyar":
            is_movie = False
            reason = "missing_hungarian_audio_or_subtitle"

        if overrides.get("force_full_movie"):
            is_movie, reason = True, ""

        cleaned = clean_youtube_title(raw_title)
        quality = overrides.get("quality") or detect_quality(raw_title)
        if quality == "ismeretlen":
            quality = "HD"

        return YouTubeMovieCandidate(
            video_id=vid,
            watch_url=watch_url,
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
            thumbnail_url=thumbnail_url or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            channel_name=channel_name,
            tags=tags,
            description=description,
            is_full_movie=is_movie,
            filter_reason=reason,
            source_origin=source_origin,
        )

    def discover_movie_candidates(
        self,
        limit: int = 12,
        min_duration_seconds: int = 3000,
        skip_ids: Optional[set] = None,
        handles: Optional[Tuple[str, ...]] = None,
        include_videocentrum: bool = True,
    ) -> List[YouTubeMovieCandidate]:
        """Discover Hungarian full movies from YouTube API (@TE_MOZID + search) and VideoCentrum."""
        seen = set(skip_ids or set())
        raw_items: List[Dict[str, Any]] = []

        # 1. Official YouTube Data API v3 when YOUTUBE_API_KEY is available
        if self.api_key:
            for h in (handles or DEFAULT_YOUTUBE_HANDLES):
                for item in self.fetch_channel_uploads_via_api(h, max_results=25):
                    if item["video_id"] not in seen:
                        seen.add(item["video_id"])
                        item["verified_embed"] = True
                        raw_items.append(item)
            for q in DEFAULT_YOUTUBE_QUERIES:
                if len(raw_items) >= limit * 2:
                    break
                for item in self.search_movies_via_api(q, max_results=12):
                    if item["video_id"] not in seen:
                        seen.add(item["video_id"])
                        item["verified_embed"] = True
                        raw_items.append(item)

        # 2. Lawful VideoCentrum HTML listings -> modern YouTube IDs verified via YouTube oEmbed
        if include_videocentrum and len(raw_items) < limit * 2:
            vc_cards = self.discover_from_videocentrum(limit=limit, skip_ids=seen)
            # If YOUTUBE_API_KEY is configured, enrich VideoCentrum IDs with exact duration via Data API v3
            if self.api_key and vc_cards:
                enriched = self.fetch_videos_batch_via_api(
                    [c["video_id"] for c in vc_cards],
                    origin="videocentrum_yt",
                )
                by_id = {e["video_id"]: e for e in enriched}
                for c in vc_cards:
                    if c["video_id"] in by_id:
                        e = by_id[c["video_id"]]
                        e["verified_embed"] = True
                        raw_items.append(e)
            else:
                raw_items.extend(vc_cards)

        results: List[YouTubeMovieCandidate] = []
        for item in raw_items:
            if len(results) >= limit:
                break
            cand = self.build_candidate(
                item["video_id"],
                source_origin=item.get("origin", "youtube"),
                overrides=item,
                min_duration_seconds=min_duration_seconds,
            )
            if cand and cand.is_full_movie:
                results.append(cand)
        return results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CSOROFLIX YouTube (@TE_MOZID) & VideoCentrum Filmindexelő")
    parser.add_argument("--limit", type=int, default=10, help="Max talált filmek száma")
    parser.add_argument("--min-minutes", type=int, default=50, help="Minimum hossz percben")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    client = YouTubeDiscoveryClient(api_key=api_key)
    found = client.discover_movie_candidates(limit=args.limit, min_duration_seconds=max(1, args.min_minutes) * 60)
    print(json.dumps([c.to_dict() for c in found], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
