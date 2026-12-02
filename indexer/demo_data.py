"""Clearly labeled [MINTA] demo catalog builder covering all categories and features."""

from __future__ import annotations

import os
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont

from classifier import classify_movie
from validator import utc_now_iso

# Demo records clearly marked with demo=True and realistic Hungarian metadata.
# Uses a mix of verified public Videa sample IDs and clearly labeled sample sources.
DEMO_SPECS: List[Dict[str, Any]] = [
    {
        "id": "demo-egri-csillagok-1968",
        "tmdb_id": 108415,
        "hungarian_title": "Egri csillagok [MINTA]",
        "original_title": "Egri csillagok",
        "year": 1968,
        "genres": ["Történelmi", "Dráma", "Kaland", "Háborús"],
        "overview": "MINTAADAT – A 16. századi Magyarország egyik legismertebb történelmi eposza Bornemissza Gergely és az egri vár védőinek hősiességéről.",
        "runtime": 152,
        "rating": 8.1,
        "popularity": 88.5,
        "certification": "12",
        "director": "Várkonyi Zoltán",
        "cast": ["Sinkovits Imre", "Kovács István", "Venczel Vera", "Bárdy György"],
        "keywords": ["classic", "historical", "siege"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "o64aW2jFDuIpyjeh",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "720p",
        "palette": ("#2b1810", "#d97706"),
    },
    {
        "id": "demo-indulo-bakterhaz-1980",
        "tmdb_id": 91855,
        "hungarian_title": "Indul a bakterház [MINTA]",
        "original_title": "Indul a bakterház",
        "year": 1980,
        "genres": ["Vígjáték", "Családi"],
        "overview": "MINTAADAT – Regős Bendegúz vidám kalandjai a bakterházban, ahol a csínytevések és a humoros helyzetek egymást érik.",
        "runtime": 66,
        "rating": 8.6,
        "popularity": 95.0,
        "certification": "KN",
        "director": "Mihályfy Sándor",
        "cast": ["Olvasztó Imre", "Koltai Róbert", "Haumann Péter", "Molnár Piroska"],
        "keywords": ["classic", "hungarian comedy"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "o64aW2jFDuIpyjeh",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "1080p",
        "palette": ("#1b2416", "#eab308"),
    },
    {
        "id": "demo-macskafogo-1986",
        "tmdb_id": 51927,
        "hungarian_title": "Macskafogó [MINTA]",
        "original_title": "Macskafogó",
        "year": 1986,
        "genres": ["Animáció", "Vígjáték", "Akció", "Bűnügyi"],
        "overview": "MINTAADAT – Nick Grabowski titkosügynök küldetése Pokióban, hogy megszerezze a macskák elleni szuperfegyver tervrajzát.",
        "runtime": 96,
        "rating": 8.8,
        "popularity": 96.4,
        "certification": "KN",
        "director": "Ternovszky Béla",
        "cast": ["Sinkó László", "Benedek Miklós", "Bodrogi Gyula", "Kern András"],
        "keywords": ["classic", "animation", "spy"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "nLOQ0pM8dCeks7Hz",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "1080p",
        "palette": ("#1f172b", "#f59e0b"),
    },
    {
        "id": "demo-elo-holtak-ejszakaja-1968",
        "tmdb_id": 10331,
        "hungarian_title": "Az élőhalottak éjszakája [MINTA]",
        "original_title": "Night of the Living Dead",
        "year": 1968,
        "genres": ["Horror", "Thriller"],
        "overview": "MINTAADAT – Egy vidéki farmházban rekedt túlélőknek az éjszaka folyamán feltámadt holtak seregével kell szembenézniük.",
        "runtime": 96,
        "rating": 7.8,
        "popularity": 76.2,
        "certification": "16",
        "director": "George A. Romero",
        "cast": ["Duane Jones", "Judith O'Dea", "Karl Hardman"],
        "keywords": ["zombie", "classic", "survival"],
        "origin_countries": ["US"],
        "original_language": "en",
        "vcode": "rfQXuCEaLyXSH2uJ",
        "language": "feliratos",
        "subtitles": "magyar",
        "quality": "720p",
        "palette": ("#121318", "#ef4444"),
    },
    {
        "id": "demo-metropolis-1927",
        "tmdb_id": 19,
        "hungarian_title": "Metropolis [MINTA]",
        "original_title": "Metropolis",
        "year": 1927,
        "genres": ["Sci-fi", "Dráma"],
        "overview": "MINTAADAT – A futurisztikus nagyváros felső és alsó világa közötti feszültség egy lázadás és egy gépember történetében csúcsosodik ki.",
        "runtime": 148,
        "rating": 8.2,
        "popularity": 71.0,
        "certification": "12",
        "director": "Fritz Lang",
        "cast": ["Brigitte Helm", "Alfred Abel", "Gustav Fröhlich"],
        "keywords": ["classic", "dystopia", "post-apocalyptic"],
        "origin_countries": ["DE"],
        "original_language": "de",
        "vcode": "mfiiHwFo9VgM6hX2",
        "language": "feliratos",
        "subtitles": "magyar",
        "quality": "1080p",
        "palette": ("#101926", "#f5b82e"),
    },
    {
        "id": "demo-csillagkozi-expedicio-1989",
        "tmdb_id": 900001,
        "hungarian_title": "Csillagközi Expedíció [MINTA]",
        "original_title": "Deep Orbit",
        "year": 1989,
        "genres": ["Sci-fi", "Kaland", "Misztikus"],
        "overview": "MINTAADAT – Egy kutatóűrhajó legénysége különös rádiójelet fog egy távoli holdról, amely megváltoztatja az emberiség jövőjét.",
        "runtime": 112,
        "rating": 7.4,
        "popularity": 64.0,
        "certification": "12",
        "director": "Kovács Gábor",
        "cast": ["Nagy Péter", "Szabó Eszter", "Tóth Dávid"],
        "keywords": ["space", "mystery"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "HXEDnVCYJYiQMRNP",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "720p",
        "palette": ("#0d1b2a", "#38bdf8"),
    },
    {
        "id": "demo-sivatagi-torveny-1973",
        "tmdb_id": 900002,
        "hungarian_title": "A sivatag törvénye [MINTA]",
        "original_title": "Desert Law",
        "year": 1973,
        "genres": ["Western", "Akció", "Dráma"],
        "overview": "MINTAADAT – Egy magányos lovas igazságot próbál szolgáltatni egy elszigetelt határvárosban a törvényen kívüli bandával szemben.",
        "runtime": 104,
        "rating": 7.5,
        "popularity": 58.0,
        "certification": "16",
        "director": "Sergio Rossi",
        "cast": ["Marco Bellini", "Elena Vance", "John Reed"],
        "keywords": ["classic", "frontier"],
        "origin_countries": ["IT"],
        "original_language": "it",
        "vcode": "o64aW2jFDuIpyjeh",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "480p",
        "palette": ("#2b1a0e", "#f97316"),
    },
    {
        "id": "demo-hamu-es-acel-2016",
        "tmdb_id": 900003,
        "hungarian_title": "Hamu és acél [MINTA]",
        "original_title": "Ash and Steel",
        "year": 2016,
        "genres": ["Akció", "Sci-fi", "Thriller"],
        "overview": "MINTAADAT – A nagy összeomlás utáni világban egy kitaszított futár egy utolsó víztartalék térképét próbálja biztonságba juttatni.",
        "runtime": 118,
        "rating": 7.7,
        "popularity": 81.2,
        "certification": "16",
        "director": "Varga Tamás",
        "cast": ["Fekete Ádám", "Molnár Anna", "Horváth Bence"],
        "keywords": ["post-apocalyptic", "wasteland", "survival"],
        "origin_countries": ["US"],
        "original_language": "en",
        "vcode": "nLOQ0pM8dCeks7Hz",
        "language": "magyar",
        "subtitles": "magyar",
        "quality": "1080p",
        "palette": ("#271710", "#fb923c"),
    },
    {
        "id": "demo-tuzvihar-2011",
        "tmdb_id": 900004,
        "hungarian_title": "Tűzvihar a völgyben [MINTA]",
        "original_title": "Firestorm Valley",
        "year": 2011,
        "genres": ["Akció", "Thriller", "Dráma"],
        "overview": "MINTAADAT – Rendkívüli földrengés és vulkáni tevékenység fenyegeti a hegyi várost; a mentőcsapatoknak óráik maradtak a menekítésre.",
        "runtime": 109,
        "rating": 7.1,
        "popularity": 69.5,
        "certification": "12",
        "director": "Mark Evans",
        "cast": ["Claire Adams", "Tom Harris", "Lucas Meyer"],
        "keywords": ["disaster", "earthquake", "volcano"],
        "origin_countries": ["US"],
        "original_language": "en",
        "vcode": "rfQXuCEaLyXSH2uJ",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "1080p",
        "palette": ("#2e1010", "#f59e0b"),
    },
    {
        "id": "demo-az-elveszett-varos-1992",
        "tmdb_id": 900005,
        "hungarian_title": "Az elveszett királyság [MINTA]",
        "original_title": "The Lost Kingdom",
        "year": 1992,
        "genres": ["Fantasy", "Kaland", "Családi"],
        "overview": "MINTAADAT – Két testvér egy régi padláson talált varázsmedál segítségével egy rejtett, sárkányok lakta birodalomba jut.",
        "runtime": 101,
        "rating": 7.6,
        "popularity": 72.1,
        "certification": "KN",
        "director": "Kiss Balázs",
        "cast": ["Török Réka", "Bán Máté", "Lukács Sándor"],
        "keywords": ["magic", "quest"],
        "origin_countries": ["GB"],
        "original_language": "en",
        "vcode": "mfiiHwFo9VgM6hX2",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "720p",
        "palette": ("#151d2e", "#a855f7"),
    },
    {
        "id": "demo-ejszakai-nyomozas-2004",
        "tmdb_id": 900006,
        "hungarian_title": "Éjszakai nyomozás [MINTA]",
        "original_title": "Midnight Inquiry",
        "year": 2004,
        "genres": ["Bűnügyi", "Misztikus", "Thriller"],
        "overview": "MINTAADAT – Egy visszavonult nyomozó egy húsz éve lezáratlan ügy aktáit nyitja meg újra, amikor hasonló nyomok bukkannak fel.",
        "runtime": 124,
        "rating": 8.0,
        "popularity": 78.9,
        "certification": "16",
        "director": "Szalai István",
        "cast": ["Cserhalmi György", "Básti Juli", "Gáspár Sándor"],
        "keywords": ["detective", "noir"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "HXEDnVCYJYiQMRNP",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "1080p",
        "palette": ("#111827", "#f5b82e"),
    },
    {
        "id": "demo-osz-a-dunan-2019",
        "tmdb_id": 900007,
        "hungarian_title": "Ősz a Dunán [MINTA]",
        "original_title": "Autumn on the Danube",
        "year": 2019,
        "genres": ["Romantikus", "Dráma"],
        "overview": "MINTAADAT – Két zenész véletlen találkozása egy budapesti koncert előtt váratlan érzelmi utazássá válik az őszi városban.",
        "runtime": 98,
        "rating": 7.3,
        "popularity": 61.0,
        "certification": "12",
        "director": "Farkas Júlia",
        "cast": ["Mészáros Blanka", "Vecsei H. Miklós"],
        "keywords": ["budapest", "music"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "o64aW2jFDuIpyjeh",
        "language": "magyar",
        "subtitles": "magyar",
        "quality": "1080p",
        "palette": ("#2b1920", "#fb7185"),
    },
    {
        "id": "demo-vadon-szava-2020",
        "tmdb_id": 900008,
        "hungarian_title": "A Kárpátok vadonja [MINTA]",
        "original_title": "Carpathian Wilderness",
        "year": 2020,
        "genres": ["Dokumentumfilm"],
        "overview": "MINTAADAT – Lenyűgöző természetfilm a Kárpát-medence rejtett völgyeiről, folyóiról és az évszakok váltakozásáról.",
        "runtime": 84,
        "rating": 8.4,
        "popularity": 70.5,
        "certification": "KN",
        "director": "Tóth Zsolt",
        "cast": ["Narrátor: Kautzky Armand"],
        "keywords": ["nature", "wildlife"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "nLOQ0pM8dCeks7Hz",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "4K",
        "palette": ("#0f2419", "#34d399"),
    },
    {
        "id": "demo-utolso-hadosztaly-1977",
        "tmdb_id": 900009,
        "hungarian_title": "Az utolsó őrs [MINTA]",
        "original_title": "The Last Outpost",
        "year": 1977,
        "genres": ["Háborús", "Dráma"],
        "overview": "MINTAADAT – Egy elvágott helyőrség katonái próbálnak kitartani a téli hegyekben, miközben a felmentő sereg késlekedik.",
        "runtime": 131,
        "rating": 7.9,
        "popularity": 65.4,
        "certification": "16",
        "director": "Péter László",
        "cast": ["Bessenyei Ferenc", "Latinovits Zoltán"],
        "keywords": ["war", "classic"],
        "origin_countries": ["HU"],
        "original_language": "hu",
        "vcode": "rfQXuCEaLyXSH2uJ",
        "language": "magyar",
        "subtitles": "nincs",
        "quality": "720p",
        "palette": ("#1c2019", "#ca8a04"),
    },
    {
        "id": "demo-karanten-7-2021",
        "tmdb_id": 900010,
        "hungarian_title": "Karantén 7 [MINTA]",
        "original_title": "Quarantine Sector 7",
        "year": 2021,
        "genres": ["Horror", "Akció", "Thriller"],
        "overview": "MINTAADAT – Egy elszigetelt kutatóbázison elszabadult kórokozó miatt a túlélőknek zombihordákon át kell kijutniuk.",
        "runtime": 99,
        "rating": 6.9,
        "popularity": 67.3,
        "certification": "18",
        "director": "Dávid Károly",
        "cast": ["Liam Carter", "Nora White", "Samira Patel"],
        "keywords": ["zombie", "post-apocalyptic", "outbreak"],
        "origin_countries": ["CA"],
        "original_language": "en",
        "vcode": "mfiiHwFo9VgM6hX2",
        "language": "feliratos",
        "subtitles": "magyar",
        "quality": "1080p",
        "palette": ("#1a0f12", "#dc2626"),
    },
]


def _render_demo_poster(out_path: str, title: str, year: Any, palette: tuple[str, str], genres: List[str]) -> None:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    w, h = 342, 513
    bg_hex, accent_hex = palette
    img = Image.new("RGB", (w, h), bg_hex)
    draw = ImageDraw.Draw(img)

    # Geometric cinema backdrop stripe
    draw.rectangle([0, 0, w, 14], fill=accent_hex)
    draw.rectangle([0, h - 14, w, h], fill=accent_hex)
    draw.rounded_rectangle([18, 32, w - 18, h - 32], radius=16, outline=accent_hex, width=3)

    # Minimalist CSOROFLIX emblem at top-right
    draw.ellipse([w - 72, 48, w - 34, 86], fill=accent_hex)
    draw.text((w - 60, 56), "CF", fill="#0a0b0e")

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_meta = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except Exception:
        font_title = font_meta = font_small = ImageFont.load_default()

    # Demo badge
    draw.rounded_rectangle([32, 50, 186, 84], radius=8, fill=accent_hex)
    draw.text((44, 57), "MINTA FILM", font=font_small, fill="#0a0b0e")

    # Word wrap title
    clean_title = title.replace("[MINTA]", "").strip()
    words = clean_title.split()
    lines: List[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if len(cand) <= 16:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)

    y_pos = 185
    for line in lines[:4]:
        draw.text((34, y_pos), line, font=font_title, fill="#ffffff")
        y_pos += 38

    draw.text((34, h - 115), f"Év: {year}", font=font_meta, fill=accent_hex)
    draw.text((34, h - 80), " • ".join(genres[:2]), font=font_small, fill="#d1d5db")
    img.save(out_path, "JPEG", quality=86, optimize=True)


def build_demo_movies(poster_dirs: List[str]) -> List[Dict[str, Any]]:
    """Build full movie dictionaries and render local JPEG demo posters."""
    now = utc_now_iso()
    movies: List[Dict[str, Any]] = []
    for idx, spec in enumerate(DEMO_SPECS):
        poster_filename = f"{spec['id']}.jpg"
        for pdir in poster_dirs:
            _render_demo_poster(
                os.path.join(pdir, poster_filename),
                spec["hungarian_title"],
                spec["year"],
                spec["palette"],
                spec["genres"],
            )
        poster_rel = f"assets/demo-posters/{poster_filename}"
        cls = classify_movie(
            {
                "tmdb_id": spec["tmdb_id"],
                "hungarian_title": spec["hungarian_title"],
                "original_title": spec["original_title"],
                "overview": spec["overview"],
                "genres": spec["genres"],
                "keywords": spec["keywords"],
                "origin_countries": spec["origin_countries"],
                "original_language": spec["original_language"],
                "year": spec["year"],
                "poster_url": poster_rel,
            },
            confidence=1.0,
        )
        vcode = f"CFdemo{idx + 1:02d}VideaTest"
        playable_test_vcode = spec["vcode"]
        movie = {
            "id": spec["id"],
            "tmdb_id": spec["tmdb_id"],
            "hungarian_title": spec["hungarian_title"],
            "original_title": spec["original_title"],
            "year": spec["year"],
            "genres": spec["genres"],
            "categories": cls["categories"],
            "overview": spec["overview"],
            "runtime": spec["runtime"],
            "rating": spec["rating"],
            "popularity": spec["popularity"],
            "certification": spec["certification"],
            "director": spec["director"],
            "cast": spec["cast"],
            "keywords": spec["keywords"],
            "tmdb_recommendations": [],
            "poster_url": poster_rel,
            "poster_large_url": poster_rel,
            "backdrop_url": poster_rel,
            "sources": [
                {
                    "vcode": vcode,
                    "test_embed_vcode": playable_test_vcode,
                    "label": f"Videa mintaforrás ({spec['quality']}, {spec['language']})",
                    "watch_url": f"https://videa.hu/player?v={playable_test_vcode}",
                    "embed_url": f"https://videa.hu/player?v={playable_test_vcode}",
                    "language": spec["language"],
                    "subtitles": spec["subtitles"],
                    "quality": spec["quality"],
                    "status": "available",
                    "consecutive_failures": 0,
                    "last_checked": now,
                    "last_error": "",
                }
            ],
            "available_languages": [spec["language"]],
            "subtitles": [spec["subtitles"]],
            "qualities": [spec["quality"]],
            "best_quality": spec["quality"],
            "added_at": f"2026-11-{max(10, 28 - idx):02d}T10:00:00Z",
            "last_checked": now,
            "availability_status": "available",
            "uncertain": False,
            "uncertain_reason": "",
            "match_confidence": 1.0,
            "demo": True,
        }
        movies.append(movie)
    return movies
