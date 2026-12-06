"""CSOROFLIX Live: Virtual thematic TV channel & deterministic EPG schedule generator."""

from __future__ import annotations

import hashlib
import json
import os
import random
from datetime import datetime, timezone
from typing import Any, Dict, List

from crypto_vault import seal_movie_card

CHRISTMAS_KEYWORDS = (
    "karacsony",
    "karácsony",
    "christmas",
    "xmas",
    "santa",
    "mikulas",
    "mikulás",
    "telapo",
    "télapó",
    "teli",
    "téli",
    "holiday",
    "snow",
    "hopihe",
    "hópihe",
)

CHANNEL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "id": "action",
        "number": 1,
        "name": "CSOROFLIX ACTION",
        "description": "Akciófilmek megállás nélkül",
        "is_kids_safe": False,
        "categories": ("akcio",),
    },
    {
        "id": "horror",
        "number": 2,
        "name": "CSOROFLIX HORROR",
        "description": "Horrorfilmek sötétedés után",
        "is_kids_safe": False,
        "categories": ("horror", "zombifilmek"),
    },
    {
        "id": "scifi",
        "number": 3,
        "name": "CSOROFLIX SCI-FI",
        "description": "Tudományos-fantasztikus filmek és űrutazás",
        "is_kids_safe": False,
        "categories": ("scifi", "posztapokaliptikus"),
    },
    {
        "id": "retro",
        "number": 4,
        "name": "CSOROFLIX RETRO",
        "description": "Régi klasszikusok és retro mozi",
        "is_kids_safe": False,
        "categories": ("retro-mozi", "klasszikus-filmek"),
    },
    {
        "id": "magyar",
        "number": 5,
        "name": "CSOROFLIX MAGYAR",
        "description": "Magyar filmek és magyar hangos kedvencek",
        "is_kids_safe": False,
        "categories": ("magyar-filmek",),
    },
    {
        "id": "comedy",
        "number": 6,
        "name": "CSOROFLIX COMEDY",
        "description": "Vígjátékok és könnyed kikapcsolódás",
        "is_kids_safe": True,
        "categories": ("vigjatek",),
    },
    {
        "id": "kids",
        "number": 7,
        "name": "CSOROFLIX KIDS",
        "description": "Gyerekfilmek, mesék és családi animációk",
        "is_kids_safe": True,
        "categories": ("csaladi", "animacio"),
    },
    {
        "id": "night",
        "number": 8,
        "name": "CSOROFLIX NIGHT",
        "description": "Éjszakai thriller, krimi és feszült filmválogatás",
        "is_kids_safe": False,
        "categories": ("thriller", "bunugyi", "misztikus", "horror"),
    },
    {
        "id": "christmas",
        "number": 9,
        "name": "CSOROFLIX CHRISTMAS",
        "description": "Karácsonyi, téli és ünnepi hangulatú filmek",
        "is_kids_safe": True,
        "categories": ("csaladi", "animacio"),
    },
    {
        "id": "random",
        "number": 10,
        "name": "CSOROFLIX RANDOM",
        "description": "Teljesen véletlenszerű filmválogatás a kínálatból",
        "is_kids_safe": False,
        "categories": (),
    },
]


def _movie_matches_channel(movie: Dict[str, Any], ch: Dict[str, Any]) -> bool:
    cid = ch["id"]
    cats = set(movie.get("categories") or [])
    if cid == "random":
        return True
    if cid == "kids":
        adult = {"horror", "thriller", "bunugyi", "haborus", "zombifilmek", "posztapokaliptikus"}
        return bool(cats & {"csaladi", "animacio"}) and not bool(cats & adult)
    if cid == "retro":
        yr = movie.get("year") or 2020
        return bool(cats & {"retro-mozi", "klasszikus-filmek"}) or (isinstance(yr, int) and yr <= 1995)
    if cid == "magyar":
        langs = set(movie.get("available_languages") or [])
        return "magyar-filmek" in cats or "magyar" in langs
    if cid == "christmas":
        blob = " ".join(
            [
                str(movie.get("hungarian_title") or ""),
                str(movie.get("original_title") or ""),
                str(movie.get("overview") or ""),
                " ".join(str(k) for k in (movie.get("keywords") or [])),
            ]
        ).lower()
        return any(kw in blob for kw in CHRISTMAS_KEYWORDS)
    return bool(cats & set(ch["categories"]))


def _safe_runtime_sec(movie: Dict[str, Any]) -> int:
    rt = movie.get("runtime")
    try:
        mins = int(rt) if rt is not None else 0
    except Exception:
        mins = 0
    if 45 <= mins <= 240:
        return mins * 60
    return 5400


def generate_live_tv_schedule(
    active_movies: List[Dict[str, Any]],
    catalog_version: str = "",
    slots_per_channel: int = 16,
) -> Dict[str, Any]:
    """Generate shared deterministic UTC EPG loops for all 10 virtual CSOROFLIX TV channels."""
    now_utc = datetime.now(timezone.utc)
    midnight_utc = datetime(now_utc.year, now_utc.month, now_utc.day, 0, 0, 0, tzinfo=timezone.utc)
    epoch_anchor = int(midnight_utc.timestamp())

    usable = [m for m in active_movies if m.get("availability_status", "available") != "unavailable"]
    channels_out: List[Dict[str, Any]] = []

    for ch in CHANNEL_DEFINITIONS:
        matches = [m for m in usable if _movie_matches_channel(m, ch)]
        if ch["id"] == "christmas" and len(matches) < 6:
            # Top up holiday channel cleanly with family/animation classics
            extra = [m for m in usable if _movie_matches_channel(m, {"id": "kids"}) and m not in matches]
            matches.extend(extra[: max(0, 12 - len(matches))])
        if not matches:
            matches = list(usable)

        # Deterministic per-day + per-channel ordering so all devices agree on the exact EPG timeline
        seed_input = f"{catalog_version}|{midnight_utc.strftime('%Y-%m-%d')}|{ch['id']}"
        seed_int = int(hashlib.sha256(seed_input.encode("utf-8")).hexdigest()[:16], 16)
        rng = random.Random(seed_int)
        pool = list(matches)
        rng.shuffle(pool)
        # Prioritize TV-compatible / verified sources near top when rotating
        chosen = pool[: min(slots_per_channel, len(pool))]

        slots: List[Dict[str, Any]] = []
        cursor = 0
        for movie in chosen:
            dur_sec = _safe_runtime_sec(movie)
            sources = [s for s in movie.get("sources", []) if s.get("status", "available") != "unavailable"]
            direct = any(s.get("stream_type") == "video" for s in sources)
            sealed = seal_movie_card(
                {
                    "poster_url": movie.get("poster_url", ""),
                    "backdrop_url": movie.get("backdrop_url", ""),
                }
            )
            slot: Dict[str, Any] = {
                "movie_id": movie["id"],
                "title": movie.get("hungarian_title") or movie.get("title") or movie.get("original_title") or "",
                "year": movie.get("year"),
                "rating": movie.get("rating", 0.0),
                "certification": movie.get("certification", "KN"),
                "categories": movie.get("categories", []),
                "duration_sec": dur_sec,
                "offset_start": cursor,
                "offset_end": cursor + dur_sec,
                "doctor_status": movie.get("doctor_status", "tv_compatible" if direct else "verified"),
                "direct_playable": direct,
                "exact_sync_supported": direct or any(s.get("provider") == "youtube" for s in sources),
            }
            if sealed.get("enc_links"):
                slot["enc_links"] = sealed["enc_links"]
            slots.append(slot)
            cursor += dur_sec

        channels_out.append(
            {
                "id": ch["id"],
                "number": ch["number"],
                "name": ch["name"],
                "description": ch["description"],
                "is_kids_safe": bool(ch["is_kids_safe"]),
                "epoch_anchor_sec": epoch_anchor,
                "cycle_duration_sec": max(1, cursor),
                "program_count": len(slots),
                "programs": slots,
            }
        )

    return {
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "catalog_version": catalog_version,
        "epoch_anchor_sec": epoch_anchor,
        "sync_note": "A pontos másodpercalapú szinkronizáció a közvetlen MP4/HLS, YouTube és API-képes forrásoknál automatikus; egyéb beágyazásoknál a csatorna az aktuális élő filmet indítja el.",
        "channels": channels_out,
    }


def write_live_tv_file(staging_dir: str, active_movies: List[Dict[str, Any]], catalog_version: str) -> str:
    payload = generate_live_tv_schedule(active_movies, catalog_version=catalog_version)
    out_path = os.path.join(staging_dir, "live_tv.json")
    os.makedirs(staging_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    return out_path
