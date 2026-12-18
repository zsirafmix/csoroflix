"""OK.ru (Odnoklassniki) public video metadata parser, Hungarian filter, and BFS related-video crawler."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import logging
import re
import time
import urllib.parse
import urllib.robotparser
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

import requests
from bs4 import BeautifulSoup

from indavideo import (
    _fold_text,
    detect_indavideo_language_and_subtitles,
    is_indavideo_movie_candidate,
)
from videa import (
    clean_upload_title,
    detect_quality,
    parse_duration_to_seconds,
)

LOGGER = logging.getLogger("csoroflix.okru")

OKRU_BASE = "https://ok.ru"
OKRU_MOBILE_BASE = "https://m.ok.ru"
OKRU_EMBED_BASE = "https://ok.ru/videoembed"

DEFAULT_OKRU_SEED_VIDEOS: Tuple[str, ...] = (
    "16117305051684",  # Magyar klasszikus játékfilm ajánlóháló
    "16117296859684",  # Budai Cukrászda (1935)
    "16117304920612",  # A Manderley-ház asszonya (magyar szinkronnal)
    "16117300529700",  # Az utolsó órák (1971)
    "10430265887270",  # A nők megkísértése HD (2010)
    "13647301577463",  # A 9-es kórterem (1955)
)

DEFAULT_OKRU_CHANNEL_SEEDS: Tuple[str, ...] = (
    f"{OKRU_MOBILE_BASE}/video/c4755284",
    f"{OKRU_BASE}/filmek.mindenmennyisgben/video",
)

OKRU_URL_RE = re.compile(
    r"https?://(?:(?:m|www)\.)?(?:ok\.ru|odnoklassniki\.ru)/(?:video|videoembed)/(\d{6,})",
    re.I,
)
OKRU_RAW_ID_RE = re.compile(r"^\d{6,}$")
OKRU_VIDEO_PATH_RE = re.compile(r"/video/(\d{6,})")

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
OKRU_NON_MOVIE_RE = re.compile(
    r"(?:\bfilmhirado\b|\bhirado\b|\bmagyar\s+filmhirado\b|\bmuseor\b|\bhirek\b)",
    re.I,
)
OKRU_EXTRA_NOISE_RE = re.compile(
    r"(?:[\[\(]?\s*(?:ok\.ru|odnoklassniki)\s*[\]\)]?|(?:\.{1,3}|[_-])?(?:360p|480p|720p|1080p)?\s*\.(?:mp4|mkv|avi|webm)$)",
    re.I,
)


@dataclass
class OkRuCandidate:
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
    tags: List[str] = field(default_factory=list)
    description: str = ""
    is_full_movie: bool = True
    filter_reason: str = ""
    source_origin: str = "okru_related"
    match_kind: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": "okru",
            "provider_id": self.video_id,
            "video_id": self.video_id,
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
            "tags": self.tags,
            "is_full_movie": self.is_full_movie,
            "filter_reason": self.filter_reason,
            "source_origin": self.source_origin,
            "match_kind": self.match_kind,
        }


def is_okru_url(url: str) -> bool:
    val = (url or "").strip().lower()
    if not val:
        return False
    return bool(OKRU_URL_RE.search(val)) or ("ok.ru/video" in val) or ("odnoklassniki.ru/video" in val)


def extract_okru_id(url_or_id: str) -> Optional[str]:
    val = (url_or_id or "").strip()
    if not val:
        return None
    if OKRU_RAW_ID_RE.match(val):
        return val
    m = OKRU_URL_RE.search(val)
    if m:
        return m.group(1)
    m_path = OKRU_VIDEO_PATH_RE.search(val)
    if m_path:
        return m_path.group(1)
    return None


def build_okru_watch_url(video_id: str) -> str:
    return f"{OKRU_BASE}/video/{video_id}"


def build_okru_embed_url(video_id: str) -> str:
    return f"{OKRU_EMBED_BASE}/{video_id}"


def clean_okru_title(raw_title: str) -> Dict[str, Any]:
    pre = html_lib.unescape(raw_title or "").strip()
    pre = OKRU_EXTRA_NOISE_RE.sub(" ", pre)
    pre = re.sub(r"\.\.+\s*$", "", pre)
    pre = re.sub(r"(\d{4})([(\[])", r"\1 \2", pre)
    return clean_upload_title(pre)


def detect_okru_language_and_subtitles(
    raw_title: str,
    tags: Optional[List[str]] = None,
    description: str = "",
) -> Tuple[str, str, str, bool]:
    """
    Detect Hungarian dub/subtitle metadata and decide whether the OK.ru upload
    is relevant for the Hungarian catalog.
    Returns (language, subtitles, match_kind, is_hungarian_relevant).
    """
    title_str = raw_title or ""
    desc_str = description or ""
    tag_list = list(tags or [])
    folded_title = _fold_text(title_str)
    folded_blob = _fold_text(" ".join([title_str, desc_str] + tag_list))

    # Reject Cyrillic-heavy titles lacking explicit Hungarian markers
    if CYRILLIC_RE.search(title_str) and not re.search(r"magyar|hunsub|hundub|felirat|szinkron", folded_blob):
        return "idegen", "ismeretlen", "", False

    lang, sub, match_kind = detect_indavideo_language_and_subtitles(
        raw_title=title_str,
        tags=tag_list,
        description=desc_str,
    )
    if match_kind in ("magyar_hang", "magyar_felirat") or lang == "magyar" or sub == "magyar":
        return lang, sub, match_kind, True

    has_hu_accents = bool(re.search(r"[áéíóöőúüűÁÉÍÓÖŐÚÜŰ]", title_str))
    has_foreign_cue = bool(
        re.search(
            r"\b(?:russian|русск|turkce|dublaj|hindi|telugu|tamil|english|deutsch|francais|espanol)\b",
            folded_blob,
        )
    )
    has_hu_tag = bool(re.search(r"\b(?:magyar|hungarian|retro|vigjatek|filmdrama|mesefilm)\b", folded_blob))
    if has_hu_accents and not has_foreign_cue:
        # Classic Hungarian films on OK.ru frequently omit "magyarul" when title itself is accented Hungarian
        if lang == "ismeretlen":
            lang = "magyar"
        return lang, sub, "magyar_hang", True
    if has_hu_tag and not has_foreign_cue:
        if lang == "ismeretlen":
            lang = "magyar"
        return lang, sub, "magyar_hang", True

    return lang, sub, "", False


def is_okru_movie_candidate(
    raw_title: str,
    duration_seconds: Optional[int],
    min_duration_seconds: int = 3000,
    exclude_episodes: bool = True,
) -> Tuple[bool, str]:
    folded = _fold_text(raw_title or "")
    if OKRU_NON_MOVIE_RE.search(folded):
        return False, "newsreel_non_movie"
    return is_indavideo_movie_candidate(
        raw_title=raw_title,
        duration_seconds=duration_seconds,
        min_duration_seconds=min_duration_seconds,
        exclude_episodes=exclude_episodes,
    )


class OkRuClient:
    """Rate-limited, robots.txt-compliant OK.ru video parser and BFS related-video crawler."""

    def __init__(
        self,
        request_delay: float = 1.5,
        timeout: int = 15,
        user_agent: str = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
    ) -> None:
        self.request_delay = max(0.05, float(request_delay))
        self.timeout = timeout
        self._last_req_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8",
            }
        )
        self._robot_parser: Optional[urllib.robotparser.RobotFileParser] = None

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_req_ts
        if elapsed < self.request_delay and self._last_req_ts > 0:
            time.sleep(self.request_delay - elapsed)
        self._last_req_ts = time.time()

    def _load_robots(self) -> urllib.robotparser.RobotFileParser:
        if self._robot_parser is not None:
            return self._robot_parser
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(f"{OKRU_BASE}/robots.txt")
        try:
            self._throttle()
            resp = self.session.get(f"{OKRU_BASE}/robots.txt", timeout=self.timeout)
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
        except Exception as exc:
            LOGGER.warning("Could not fetch OK.ru robots.txt (%s); using default allow rules.", exc)
            rp.parse(["User-agent: *", "Disallow: /dk*", "Disallow: /cdk/*"])
        self._robot_parser = rp
        return rp

    def can_fetch(self, url: str) -> bool:
        rp = self._load_robots()
        return rp.can_fetch("*", url)

    def _get(self, url: str, retries: int = 3) -> requests.Response:
        if not self.can_fetch(url):
            raise PermissionError(f"Blocked by OK.ru robots.txt: {url}")
        backoff = 2.0
        last_exc: Optional[Exception] = None
        for attempt in range(retries):
            self._throttle()
            try:
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                if resp.status_code in (429, 500, 502, 503, 504):
                    LOGGER.warning("OK.ru HTTP %s on %s (attempt %s)", resp.status_code, url, attempt + 1)
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                resp.raise_for_status()
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                time.sleep(backoff)
                backoff *= 2
        raise RuntimeError(f"OK.ru request failed for {url}: {last_exc}")

    @staticmethod
    def _is_gated_or_deleted(html_text: str, final_url: str = "") -> Optional[str]:
        low_url = (final_url or "").lower()
        if "vkidautologin" in low_url or "/dk?st.cmd=anonym" in low_url:
            return "login_required"
        low = (html_text or "")[:12000].lower()
        if "g-recaptcha" in low or "antibot" in low or "captcha" in low and "ok.ru/video" not in low:
            return "captcha_gated"
        if any(
            marker in low
            for marker in (
                "video has been deleted",
                "video is blocked",
                "видео удалено",
                "видео заблокировано",
                "ролик недоступен",
                "copyright infringement",
            )
        ):
            return "video_deleted_page"
        return None

    @staticmethod
    def extract_related_ids(html_text: str, exclude_id: str = "") -> List[str]:
        found: List[str] = []
        seen: Set[str] = set()
        for m in OKRU_VIDEO_PATH_RE.finditer(html_text or ""):
            vid = m.group(1)
            if vid == exclude_id or vid in seen:
                continue
            seen.add(vid)
            found.append(vid)
        return found

    def parse_video_page(
        self,
        html_text: str,
        video_id: str,
        final_url: str = "",
        source_origin: str = "okru_related",
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Optional[OkRuCandidate], List[str]]:
        """Parse an OK.ru video watch page into an OkRuCandidate + discovered related video IDs."""
        ov = overrides or {}
        related_ids = self.extract_related_ids(html_text, exclude_id=video_id)
        gate_reason = self._is_gated_or_deleted(html_text, final_url=final_url)
        if gate_reason:
            LOGGER.debug("Skipping OK.ru video %s (%s)", video_id, gate_reason)
            return None, related_ids

        soup = BeautifulSoup(html_text or "", "html.parser")

        def meta_val(*keys: str) -> str:
            for k in keys:
                tag = (
                    soup.find("meta", attrs={"property": k})
                    or soup.find("meta", attrs={"name": k})
                    or soup.find("meta", attrs={"itemprop": k})
                )
                if tag and tag.get("content"):
                    return html_lib.unescape(str(tag["content"])).strip()
            return ""

        raw_title = (ov.get("title") or meta_val("og:title", "title")).strip()
        if not raw_title and soup.title and soup.title.string:
            raw_title = html_lib.unescape(soup.title.string).strip()
        if not raw_title or raw_title.lower().startswith("ok social network"):
            return None, related_ids

        description = (ov.get("description") or meta_val("og:description", "description")).strip()
        thumb = (ov.get("thumbnail_url") or meta_val("og:image:secure_url", "og:image")).strip()
        if thumb.startswith("//"):
            thumb = "https:" + thumb

        tags: List[str] = []
        for t in soup.find_all("meta", attrs={"property": "video:tag"}):
            val = html_lib.unescape(str(t.get("content") or "")).strip()
            if val:
                for piece in val.split(","):
                    p = piece.strip()
                    if p and p not in tags:
                        tags.append(p)

        dur_raw = ov.get("duration") or meta_val("video:duration", "og:video:duration", "duration")
        duration_seconds: Optional[int] = None
        if isinstance(dur_raw, int):
            duration_seconds = dur_raw
        elif dur_raw:
            s_dur = str(dur_raw).strip()
            if s_dur.isdigit():
                duration_seconds = int(s_dur)
            else:
                duration_seconds = parse_duration_to_seconds(s_dur)

        lang, sub, match_kind, is_hu = detect_okru_language_and_subtitles(
            raw_title=raw_title,
            tags=tags,
            description=description,
        )
        if ov.get("language"):
            lang = str(ov["language"])
            is_hu = True
        if ov.get("subtitles"):
            sub = str(ov["subtitles"])

        cleaned = clean_okru_title(raw_title)
        quality = ov.get("quality") or detect_quality(f"{raw_title} {description}")

        min_dur = int(ov.get("min_duration_seconds") or 3000)
        is_movie, reason = is_okru_movie_candidate(
            raw_title=raw_title,
            duration_seconds=duration_seconds,
            min_duration_seconds=min_dur,
            exclude_episodes=True,
        )
        if not is_hu:
            is_movie = False
            reason = reason or "non_hungarian_okru"

        cand = OkRuCandidate(
            video_id=video_id,
            watch_url=build_okru_watch_url(video_id),
            embed_url=build_okru_embed_url(video_id),
            raw_title=raw_title,
            cleaned_title=cleaned["cleaned_title"],
            hungarian_title_guess=cleaned["hungarian_title_guess"],
            original_title_guess=cleaned["original_title_guess"],
            year_guess=ov.get("year") or cleaned["year_guess"],
            duration_seconds=duration_seconds,
            language=lang,
            subtitles=sub,
            quality=quality,
            thumbnail_url=thumb,
            tags=tags[:16],
            description=description[:500],
            is_full_movie=is_movie,
            filter_reason=reason,
            source_origin=source_origin,
            match_kind=match_kind,
        )
        return cand, related_ids

    def build_candidate(
        self,
        url_or_id: str,
        source_origin: str = "curated_okru",
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[OkRuCandidate]:
        vid = extract_okru_id(url_or_id)
        if not vid:
            return None
        watch_url = build_okru_watch_url(vid)
        try:
            resp = self._get(watch_url)
            cand, _ = self.parse_video_page(
                resp.text,
                vid,
                final_url=resp.url,
                source_origin=source_origin,
                overrides=overrides,
            )
            return cand
        except Exception as exc:
            LOGGER.warning("Failed to fetch OK.ru video %s: %s", vid, exc)
            return None

    def discover_movie_candidates(
        self,
        limit: int = 10,
        max_visits: int = 40,
        min_duration_seconds: int = 3000,
        skip_ids: Optional[Set[str]] = None,
        cursor_state: Optional[Dict[str, Any]] = None,
        seed_videos: Optional[Tuple[str, ...]] = None,
        channel_seeds: Optional[Tuple[str, ...]] = None,
    ) -> Tuple[List[OkRuCandidate], Dict[str, Any]]:
        """
        Perform bounded BFS ('ajánló-bejárás') starting from curated Hungarian seed
        videos & public mobile channels, persisting queue/visited state cleanly.
        """
        skip = set(skip_ids or set())
        state = dict(cursor_state or {})
        visited_list = [str(x) for x in state.get("visited_ids", []) if x]
        visited: Set[str] = set(visited_list)
        raw_queue = [str(x) for x in state.get("queue", []) if x and str(x) not in visited]
        queue: Deque[str] = deque(raw_queue)
        queued_set: Set[str] = set(raw_queue)

        # Replenish queue from public channel seeds + default Hungarian seeds when empty
        if len(queue) < max(5, limit):
            for ch_url in (channel_seeds or DEFAULT_OKRU_CHANNEL_SEEDS):
                try:
                    resp = self._get(ch_url)
                    for rel_id in self.extract_related_ids(resp.text):
                        if rel_id not in visited and rel_id not in queued_set:
                            queue.append(rel_id)
                            queued_set.add(rel_id)
                except Exception as exc:
                    LOGGER.debug("OK.ru channel seed skipped (%s): %s", ch_url, exc)

            for sv in (seed_videos or DEFAULT_OKRU_SEED_VIDEOS):
                if sv not in visited and sv not in queued_set:
                    queue.append(sv)
                    queued_set.add(sv)

            # Rotate old visited seeds only if queue is still empty
            if not queue:
                for sv in (seed_videos or DEFAULT_OKRU_SEED_VIDEOS):
                    visited.discard(sv)
                    queue.append(sv)
                    queued_set.add(sv)

        results: List[OkRuCandidate] = []
        visits = 0
        consecutive_errors = 0

        while queue and len(results) < limit and visits < max_visits:
            vid = queue.popleft()
            queued_set.discard(vid)
            if vid in visited:
                continue
            visited.add(vid)
            visited_list.append(vid)
            visits += 1

            watch_url = build_okru_watch_url(vid)
            try:
                resp = self._get(watch_url)
                consecutive_errors = 0
            except Exception as exc:
                LOGGER.warning("OK.ru crawl error on %s: %s", vid, exc)
                consecutive_errors += 1
                if consecutive_errors >= 4:
                    break
                continue

            cand, related_ids = self.parse_video_page(
                resp.text,
                vid,
                final_url=resp.url,
                source_origin="okru_related",
                overrides={"min_duration_seconds": min_duration_seconds},
            )
            if cand is not None and cand.is_full_movie and vid not in skip:
                results.append(cand)
                skip.add(vid)
                # Follow related links preferentially from verified Hungarian full-movie pages
                for rel in related_ids:
                    if rel not in visited and rel not in queued_set and len(queue) < 400:
                        queue.append(rel)
                        queued_set.add(rel)
            elif cand is None and related_ids:
                # Seed/directory pages without full metadata can still contribute initial links
                for rel in related_ids[:8]:
                    if rel not in visited and rel not in queued_set and len(queue) < 400:
                        queue.append(rel)
                        queued_set.add(rel)

        new_state = {
            "visited_ids": visited_list[-1500:],
            "queue": list(queue)[:400],
        }
        return results, new_state


def _cli() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    p = argparse.ArgumentParser(description="OK.ru magyar nyelvű filmindexelő teszt")
    p.add_argument("--limit", type=int, default=5, help="Max új magyar filmek száma")
    p.add_argument("--min-minutes", type=int, default=50, help="Minimális filmhossz percben")
    args = p.parse_args()

    client = OkRuClient()
    cands, _ = client.discover_movie_candidates(
        limit=args.limit,
        max_visits=max(20, args.limit * 5),
        min_duration_seconds=args.min_minutes * 60,
    )
    print(json.dumps([c.to_dict() for c in cands], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
