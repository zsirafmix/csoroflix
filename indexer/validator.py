"""Incremental Videa video source availability validator."""

from __future__ import annotations

import html as html_lib
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

from okru import extract_okru_id, is_okru_url
from youtube_source import extract_youtube_id, is_youtube_url

LOGGER = logging.getLogger("csoroflix.validator")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_age_days(iso_str: str) -> float:
    if not iso_str:
        return 9999.0
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        return max(0.0, delta.total_seconds() / 86400.0)
    except Exception:
        return 9999.0


class SourceValidator:
    """Checks Videa player availability incrementally without hammering upstream."""

    def __init__(self, timeout: int = 12, recheck_days: float = 3.0, failure_threshold: int = 3) -> None:
        self.timeout = timeout
        self.recheck_days = recheck_days
        self.failure_threshold = failure_threshold
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "CsoroflixValidator/1.0"})

    def check_source(self, source: Dict[str, Any]) -> Tuple[bool, str]:
        """Verify that a Videa embed URL or direct MP4/HLS stream URL is reachable."""
        stream_type = source.get("stream_type", "iframe")
        embed_url = source.get("embed_url") or f"https://videa.hu/player?v={source.get('vcode', '')}"
        try:
            if stream_type == "video":
                resp = self.session.head(embed_url, timeout=self.timeout, allow_redirects=True)
                if resp.status_code in (200, 206):
                    return True, "ok"
                if resp.status_code == 405:
                    resp = self.session.get(embed_url, headers={"Range": "bytes=0-63"}, timeout=self.timeout, allow_redirects=True)
                    if resp.status_code in (200, 206):
                        return True, "ok"
                return False, f"http_{resp.status_code}"

            if source.get("provider") == "youtube" or is_youtube_url(embed_url):
                yt_id = source.get("provider_id") or extract_youtube_id(embed_url) or extract_youtube_id(source.get("watch_url", ""))
                if not yt_id:
                    return False, "invalid_youtube_id"
                oe_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={yt_id}&format=json"
                resp = self.session.get(oe_url, timeout=self.timeout)
                if resp.status_code == 200:
                    return True, "ok"
                if resp.status_code in (401, 403):
                    return False, "private_video"
                return False, f"youtube_oembed_{resp.status_code}"

            if source.get("provider") == "okru" or is_okru_url(embed_url):
                ok_id = source.get("provider_id") or extract_okru_id(embed_url) or extract_okru_id(source.get("watch_url", ""))
                if not ok_id:
                    return False, "invalid_okru_id"
                check_url = f"https://ok.ru/videoembed/{ok_id}"
                resp = self.session.get(check_url, timeout=self.timeout, allow_redirects=True)
                if resp.status_code == 200:
                    hdrs = getattr(resp, "headers", None) or {}
                    xfo = (hdrs.get("X-Frame-Options") or hdrs.get("x-frame-options") or "").strip().lower()
                    if xfo in ("deny", "sameorigin"):
                        return False, "embed_blocked"
                    low_url = (getattr(resp, "url", "") or "").lower()
                    if "vkidautologin" in low_url:
                        return False, "private_video"
                    body_txt = resp.text or ""
                    unescaped_low = html_lib.unescape(body_txt).lower()
                    low = body_txt[:12000].lower()
                    if any(
                        m in low
                        for m in (
                            "video has been deleted",
                            "video is blocked",
                            "видео удалено",
                            "видео заблокировано",
                            "copyright infringement",
                        )
                    ):
                        return False, "video_deleted_page"
                    if "data-options" not in body_txt or (
                        '"videos"' not in unescaped_low
                        and '"hlsmanifesturl"' not in unescaped_low
                        and '"flashvars"' not in unescaped_low
                    ):
                        return False, "video_deleted_page"
                    return True, "ok"
                if resp.status_code in (401, 403):
                    return False, "private_video"
                return False, f"http_{resp.status_code}"

            resp = self.session.get(embed_url, timeout=self.timeout, allow_redirects=True)
            if resp.status_code == 200:
                hdrs = getattr(resp, "headers", None) or {}
                xfo = (hdrs.get("X-Frame-Options") or hdrs.get("x-frame-options") or "").strip().lower()
                if xfo == "deny":
                    return False, "embed_blocked"
                body_lower = resp.text[:4000].lower()
                if (
                    "a videó privát" in body_lower
                    or "privát videó" in body_lower
                    or "bejelentkezés szükséges" in body_lower
                    or "private video" in body_lower
                ):
                    return False, "private_video"
                if (
                    "a videó nem található" in body_lower
                    or "a keresett videó nem található" in body_lower
                    or "törölve lett" in body_lower
                    or "nincs ilyen video" in body_lower
                    or "nincs ilyen videó" in body_lower
                    or "video_box/no.jpg" in body_lower
                ):
                    return False, "video_deleted_page"
                full_lower = (getattr(resp, "text", "") or "").lower()
                if len(full_lower) > 4000 and (
                    "a videó nem található" in full_lower
                    or "a keresett videó nem található" in full_lower
                    or "törölve lett" in full_lower
                ):
                    return False, "video_deleted_page"

                # Videa / VideaKid /player?v=... returns HTTP 200 even for deleted videos
                # (the player learns "Törölt videó! (1000)" only dynamically from /player/xml).
                # Their public watch_url (/videok/...) reliably reveals deleted pages in HTML.
                provider = str(source.get("provider") or "").lower()
                watch_url = str(source.get("watch_url") or "").strip()
                if (
                    (provider in ("videa", "videakid") or "videa.hu" in embed_url.lower() or "videakid.hu" in embed_url.lower())
                    and "/videok/" in watch_url
                ):
                    w_resp = self.session.get(watch_url, timeout=self.timeout, allow_redirects=True)
                    if w_resp.status_code == 429:
                        return True, "rate_limited_skip"
                    if w_resp.status_code in (401, 403):
                        return False, "private_video"
                    if w_resp.status_code in (404, 410) or w_resp.status_code != 200:
                        return False, f"http_{w_resp.status_code}"
                    w_lower = (getattr(w_resp, "text", "") or "").lower()
                    if (
                        "a keresett videó nem található" in w_lower
                        or "a videó nem található" in w_lower
                        or "törölve lett" in w_lower
                        or "nincs ilyen video" in w_lower
                        or "nincs ilyen videó" in w_lower
                        or ("<title>videó feltöltés" in w_lower and 'property="og:title"' not in w_lower)
                    ):
                        return False, "video_deleted_page"
                    if "a videó privát" in w_lower or "privát videó" in w_lower:
                        return False, "private_video"
                return True, "ok"
            if resp.status_code == 429:
                return True, "rate_limited_skip"
            if resp.status_code in (401, 403):
                return False, "private_video"
            if resp.status_code in (404, 410):
                return False, f"http_{resp.status_code}"
            return False, f"http_{resp.status_code}"
        except requests.RequestException as exc:
            return False, f"network_error:{type(exc).__name__}"

    def validate_incremental(
        self,
        movies: List[Dict[str, Any]],
        max_checks: int = 60,
        force_all: bool = False,
    ) -> Dict[str, int]:
        """Incrementally validate stale sources; preserve working state on transient errors."""
        checked = 0
        ok_count = 0
        degraded_count = 0
        unavailable_count = 0
        skipped_fresh = 0

        # Prioritize oldest checked sources first
        work_items: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
        for movie in movies:
            for src in movie.get("sources", []):
                age = parse_iso_age_days(src.get("last_checked", ""))
                if force_all or age >= self.recheck_days:
                    work_items.append((age, movie, src))
                else:
                    skipped_fresh += 1

        work_items.sort(key=lambda item: item[0], reverse=True)
        net_err_streak: Dict[str, int] = {}
        unreachable_hosts: set[str] = set()
        for idx, (_, movie, src) in enumerate(work_items[:max_checks]):
            host_key = str(src.get("provider") or "videa").lower()
            if host_key in unreachable_hosts:
                continue
            if idx > 0:
                time.sleep(0.08)
            is_ok, detail = self.check_source(src)
            checked += 1
            if detail == "rate_limited_skip":
                time.sleep(1.5)
                continue
            if detail.startswith("network_error:"):
                streak = net_err_streak.get(host_key, 0) + 1
                net_err_streak[host_key] = streak
                if streak >= 3:
                    unreachable_hosts.add(host_key)
                    LOGGER.warning(
                        "Provider %s appears unreachable (%s x%s); skipping remaining checks without degrading catalog.",
                        host_key,
                        detail,
                        streak,
                    )
                    continue
            else:
                net_err_streak[host_key] = 0
            src["last_checked"] = utc_now_iso()
            if is_ok:
                src["consecutive_failures"] = 0
                src["status"] = "available"
                src["last_error"] = ""
                ok_count += 1
            else:
                fails = int(src.get("consecutive_failures", 0)) + 1
                immediate_dead = detail in ("video_deleted_page", "http_404", "http_410", "private_video")
                if immediate_dead:
                    fails = max(fails, self.failure_threshold)
                src["consecutive_failures"] = fails
                src["last_error"] = detail
                if fails >= self.failure_threshold:
                    src["status"] = "unavailable"
                    unavailable_count += 1
                else:
                    src["status"] = "degraded"
                    degraded_count += 1
            movie["last_checked"] = src["last_checked"]

        for movie in movies:
            statuses = [s.get("status", "available") for s in movie.get("sources", [])]
            if any(st == "available" for st in statuses):
                movie["availability_status"] = "available"
            elif any(st == "degraded" for st in statuses):
                movie["availability_status"] = "degraded"
            else:
                movie["availability_status"] = "unavailable"

        return {
            "checked": checked,
            "ok": ok_count,
            "degraded": degraded_count,
            "unavailable": unavailable_count,
            "skipped_fresh": skipped_fresh,
        }
