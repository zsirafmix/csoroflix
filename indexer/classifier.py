"""Genre, keyword, and special-collection classification for CSOROFLIX."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

# Ordered catalog categories displayed on TV (genre + special collections)
CATEGORY_DEFINITIONS: List[Dict[str, str]] = [
    {"slug": "kozvetlen-lejatszas", "name": "TV-n közvetlenül lejátszható (MP4 / Internet Archive)"},
    {"slug": "horror", "name": "Horror"},
    {"slug": "scifi", "name": "Sci-fi"},
    {"slug": "akcio", "name": "Akció"},
    {"slug": "thriller", "name": "Thriller"},
    {"slug": "vigjatek", "name": "Vígjáték"},
    {"slug": "fantasy", "name": "Fantasy"},
    {"slug": "kaland", "name": "Kaland"},
    {"slug": "drama", "name": "Dráma"},
    {"slug": "bunugyi", "name": "Bűnügyi"},
    {"slug": "misztikus", "name": "Misztikus"},
    {"slug": "haborus", "name": "Háborús"},
    {"slug": "western", "name": "Western"},
    {"slug": "romantikus", "name": "Romantikus"},
    {"slug": "dokumentumfilm", "name": "Dokumentumfilm"},
    {"slug": "animacio", "name": "Animáció"},
    {"slug": "csaladi", "name": "Családi filmek"},
    {"slug": "magyar-filmek", "name": "Magyar filmek"},
    {"slug": "retro-mozi", "name": "Retro mozi"},
    {"slug": "klasszikus-filmek", "name": "Klasszikus filmek"},
    {"slug": "katasztrofafilmek", "name": "Katasztrófafilmek"},
    {"slug": "zombifilmek", "name": "Zombifilmek"},
    {"slug": "posztapokaliptikus", "name": "Posztapokaliptikus filmek"},
]

GENRE_ALIASES: Dict[str, str] = {
    "horror": "horror",
    "sci-fi": "scifi",
    "scifi": "scifi",
    "science fiction": "scifi",
    "tudományos-fantasztikus": "scifi",
    "akció": "akcio",
    "akcio": "akcio",
    "akciófilm": "akcio",
    "action": "akcio",
    "thriller": "thriller",
    "pszichothriller": "thriller",
    "vígjáték": "vigjatek",
    "vigjatek": "vigjatek",
    "comedy": "vigjatek",
    "fantasy": "fantasy",
    "kaland": "kaland",
    "kalandfilm": "kaland",
    "adventure": "kaland",
    "dráma": "drama",
    "drama": "drama",
    "történelmi film": "drama",
    "életrajzi film": "drama",
    "bűnügyi": "bunugyi",
    "bunugyi": "bunugyi",
    "krimi": "bunugyi",
    "crime": "bunugyi",
    "noir": "bunugyi",
    "misztikus": "misztikus",
    "mystery": "misztikus",
    "háborús": "haborus",
    "háborús film": "haborus",
    "haborus": "haborus",
    "war": "haborus",
    "western": "western",
    "romantikus": "romantikus",
    "romantikus film": "romantikus",
    "romance": "romantikus",
    "dokumentum": "dokumentumfilm",
    "dokumentumfilm": "dokumentumfilm",
    "documentary": "dokumentumfilm",
    "animációs": "animacio",
    "animációs film": "animacio",
    "animáció": "animacio",
    "rajzfilm": "animacio",
    "animation": "animacio",
    "családi": "csaladi",
    "családi film": "csaladi",
    "family": "csaladi",
    "katasztrófafilm": "katasztrofafilmek",
    "katasztrófa": "katasztrofafilmek",
    "zombifilmek": "zombifilmek",
    "zombi": "zombifilmek",
    "posztapokaliptikus": "posztapokaliptikus",
    "disztópia": "posztapokaliptikus",
}

KEYWORD_MAP: Dict[str, Tuple[str, ...]] = {
    "katasztrofafilmek": (
        "disaster",
        "natural disaster",
        "earthquake",
        "meteor",
        "asteroid",
        "tsunami",
        "volcano",
        "pandemic",
        "katasztrófa",
    ),
    "zombifilmek": (
        "zombie",
        "zombies",
        "undead",
        "living dead",
        "zombie apocalypse",
        "zombi",
    ),
    "posztapokaliptikus": (
        "post-apocalyptic",
        "post apocalyptic",
        "apocalypse",
        "dystopia",
        "nuclear war",
        "wasteland",
        "posztapokaliptikus",
    ),
    "klasszikus-filmek": ("classic", "cult classic", "film noir", "silent film"),
}


def classify_movie(movie: Dict[str, Any], confidence: float = 1.0) -> Dict[str, Any]:
    """Assign normalized category slugs and evaluate identification uncertainty."""
    slugs: List[str] = []

    def add_slug(slug: str) -> None:
        if slug not in slugs:
            slugs.append(slug)

    for g in movie.get("genres", []):
        mapped = GENRE_ALIASES.get(g.strip().lower())
        if mapped:
            add_slug(mapped)

    keywords_lower = [k.strip().lower() for k in movie.get("keywords", []) if k]
    text_blob = " ".join(
        [
            movie.get("hungarian_title", ""),
            movie.get("original_title", ""),
            movie.get("overview", ""),
            " ".join(keywords_lower),
        ]
    ).lower()

    for slug, triggers in KEYWORD_MAP.items():
        if any(t in keywords_lower or t in text_blob for t in triggers):
            add_slug(slug)

    origin_countries = [c.upper() for c in movie.get("origin_countries", [])]
    if "HU" in origin_countries or (movie.get("original_language") or "").lower() == "hu":
        add_slug("magyar-filmek")

    year = movie.get("year")
    if isinstance(year, int):
        if 1970 <= year <= 1995:
            add_slug("retro-mozi")
        if year < 1978:
            add_slug("klasszikus-filmek")

    if not slugs:
        add_slug("drama")

    uncertain = False
    reasons: List[str] = []
    if not movie.get("tmdb_id"):
        uncertain = True
        reasons.append("Nincs TMDB-azonosító")
    elif confidence < 0.72:
        uncertain = True
        reasons.append(f"Alacsony TMDB-egyezési pontszám ({confidence:.2f})")
    if not movie.get("poster_url"):
        reasons.append("Hiányzó plakátkép")

    return {
        "categories": slugs,
        "uncertain": uncertain,
        "uncertain_reason": "; ".join(reasons),
        "match_confidence": confidence,
    }
