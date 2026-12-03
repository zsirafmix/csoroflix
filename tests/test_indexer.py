import os
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "indexer"))

from archive import extract_archive_identifier, height_to_quality, pick_best_mp4_file
from catalog_generator import generate_catalog
from classifier import classify_movie
from deduplicator import deduplicate_movies, make_movie_id
from search_generator import fold_accents, generate_search_index
from videa import (
    VideaClient,
    clean_upload_title,
    detect_language_and_subtitles,
    detect_quality,
    extract_vcode,
    is_full_movie_candidate,
    is_likely_series_episode,
)


class TestVideaHelpers(unittest.TestCase):
    def test_extract_vcode_variants(self):
        self.assertEqual(extract_vcode("o64aW2jFDuIpyjeh"), "o64aW2jFDuIpyjeh")
        self.assertEqual(
            extract_vcode("https://videa.hu/videok/veol/valami-film-o64aW2jFDuIpyjeh"),
            "o64aW2jFDuIpyjeh",
        )
        self.assertEqual(
            extract_vcode("https://videa.hu/player?v=o64aW2jFDuIpyjeh&autoplay=1"),
            "o64aW2jFDuIpyjeh",
        )
        self.assertIsNone(extract_vcode("https://example.com/nem-videa"))

    def test_clean_upload_title_and_year(self):
        res = clean_upload_title("Egri csillagok (1968) [Teljes Film Magyarul] 1080p HD")
        self.assertEqual(res["year_guess"], 1968)
        self.assertEqual(res["hungarian_title_guess"], "Egri csillagok")

        dual = clean_upload_title("A Mátrix / The Matrix (1999) HunDub")
        self.assertEqual(dual["year_guess"], 1999)
        self.assertEqual(dual["hungarian_title_guess"], "A Mátrix")
        self.assertEqual(dual["original_title_guess"], "The Matrix")

    def test_trailer_and_short_filtering(self):
        ok_trailer, reason = is_full_movie_candidate("Dűne - hivatalos előzetes (HD)", 150)
        self.assertFalse(ok_trailer)
        self.assertIn("trailer", reason)

        ok_short, _ = is_full_movie_candidate("Vicces macskás videó", 300)
        self.assertFalse(ok_short)

        ok_movie, _ = is_full_movie_candidate("Indul a bakterház (1980) teljes film", 3960)
        self.assertTrue(ok_movie)

    def test_archive_mp4_selection_and_id(self):
        self.assertEqual(
            extract_archive_identifier("https://archive.org/details/house_on_haunted_hill_ipod"),
            "house_on_haunted_hill_ipod",
        )
        best = pick_best_mp4_file(
            [
                {"name": "trailer.mp4", "length": "120", "height": "720", "size": "5000000", "format": "MPEG4"},
                {"name": "movie_512kb.mp4", "length": "4400", "height": "240", "size": "300000000", "format": "512Kb MPEG4"},
                {"name": "movie.mp4", "length": "4400", "height": "720", "size": "850000000", "format": "MPEG4"},
            ]
        )
        self.assertIsNotNone(best)
        self.assertEqual(best["name"], "movie.mp4")
        self.assertEqual(height_to_quality(best["height"]), "720p")

    def test_language_and_quality_detection(self):
        lang, sub = detect_language_and_subtitles("Valami film magyar szinkronnal 1080p", [])
        self.assertEqual(lang, "magyar")
        self.assertEqual(sub, "nincs")
        self.assertEqual(detect_quality("Valami film 1080p"), "1080p")
        self.assertEqual(detect_quality("Ismeretlen minőségű feltöltés"), "ismeretlen")

    def test_category_card_parsing_and_episode_filter(self):
        self.assertTrue(is_likely_series_episode("Alarm für Cobra 11 S50E05"))
        self.assertTrue(is_likely_series_episode("Valami sorozat - 58. rész"))
        self.assertFalse(is_likely_series_episode("Bulworth - Nyomd a sódert! 1998"))

        sample_html = """
        <div class="videa-video-list-item videa-list-item video" data-item-id="AbCdEfGh12345678">
          <div class="image-container" data-image="https://videa.hu/static/thumb1.jpg">
            <a href="https://videa.hu/videok/film-animacio/bulworth-AbCdEfGh12345678"></a>
            <div class="length">01:48:09</div>
          </div>
          <div class="info-box">
            <h2 class="title"><a href="https://videa.hu/videok/film-animacio/bulworth-AbCdEfGh12345678" title="Bulworth - Nyomd a sódert! 1998">Bulworth - Nyomd a sódert! 1998</a></h2>
            <div class="uploader"><a href="/tagok/cult-1">Cult Movies</a></div>
          </div>
        </div>
        <div class="videa-video-list-item videa-list-item video" data-item-id="ZzYyXxWw12345678">
          <div class="image-container" data-image="https://videa.hu/static/thumb2.jpg">
            <a href="https://videa.hu/videok/film-animacio/ep-ZzYyXxWw12345678"></a>
            <div class="length">01:28:00</div>
          </div>
          <div class="info-box">
            <h2 class="title"><a href="https://videa.hu/videok/film-animacio/ep-ZzYyXxWw12345678" title="Cobra 11 S50E05">Cobra 11 S50E05</a></h2>
            <div class="uploader"><a href="/tagok/tv-2">Kobra</a></div>
          </div>
        </div>
        """
        cards = VideaClient.parse_category_cards(sample_html)
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0]["vcode"], "AbCdEfGh12345678")
        self.assertEqual(cards[0]["duration"], 6489)
        self.assertEqual(cards[0]["channel_name"], "Cult Movies")
        ok1, _ = is_full_movie_candidate(cards[0]["title"], cards[0]["duration"], exclude_episodes=True)
        ok2, reason2 = is_full_movie_candidate(cards[1]["title"], cards[1]["duration"], exclude_episodes=True)
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertEqual(reason2, "series_episode")

    def test_okru_hungarian_filter(self):
        from okru_core import is_hungarian_movie_text

        ok_hu, _ = is_hungarian_movie_text("Protokoll (1984) - Teljes film", "Magyar szinkronnal")
        ok_ru, reason_ru = is_hungarian_movie_text("Лучший фильм 2024", "описание")
        ok_tr, reason_tr = is_hungarian_movie_text("Dune hivatalos előzetes trailer", "")
        self.assertTrue(ok_hu)
        self.assertFalse(ok_ru)
        self.assertEqual(reason_ru, "cyrillic_title_or_desc")
        self.assertFalse(ok_tr)
        self.assertEqual(reason_tr, "trailer_or_clip")


class TestClassificationDeduplicationAndCatalog(unittest.TestCase):
    def test_classifier_assigns_special_categories(self):
        cls = classify_movie(
            {
                "tmdb_id": 123,
                "hungarian_title": "Zombiapokalipszis 1985",
                "original_title": "Zombie Apocalypse",
                "overview": "Posztapokaliptikus túlélőhorror",
                "genres": ["Horror", "Sci-fi"],
                "keywords": ["zombie", "post-apocalyptic"],
                "origin_countries": ["HU"],
                "original_language": "hu",
                "year": 1985,
                "poster_url": "https://example.com/p.jpg",
            },
            confidence=0.92,
        )
        for expected in ("horror", "scifi", "magyar-filmek", "retro-mozi", "zombifilmek", "posztapokaliptikus"):
            self.assertIn(expected, cls["categories"])
        self.assertFalse(cls["uncertain"])

    def test_deduplication_merges_versions(self):
        mid = make_movie_id(555, "Teszt Film", 2001, "AAAAAAAAAAAAAAAA")
        r1 = {
            "id": mid,
            "tmdb_id": 555,
            "hungarian_title": "Teszt Film",
            "year": 2001,
            "sources": [{"vcode": "AAAAAAAAAAAAAAAA", "language": "magyar", "subtitles": "nincs", "quality": "720p", "status": "available"}],
            "available_languages": ["magyar"],
            "subtitles": ["nincs"],
        }
        r2 = {
            "id": mid,
            "tmdb_id": 555,
            "hungarian_title": "Teszt Film",
            "year": 2001,
            "sources": [{"vcode": "BBBBBBBBBBBBBBBB", "language": "feliratos", "subtitles": "magyar", "quality": "1080p", "status": "available"}],
            "available_languages": ["feliratos"],
            "subtitles": ["magyar"],
        }
        deduped, _ = deduplicate_movies([r1, r2])
        self.assertEqual(len(deduped), 1)
        self.assertEqual(len(deduped[0]["sources"]), 2)
        self.assertEqual(deduped[0]["best_quality"], "1080p")

    def test_accent_folding_and_paginated_catalog(self):
        self.assertEqual(fold_accents("Halálos iramban: Őrjárat"), "halalos iramban: orjarat")
        with tempfile.TemporaryDirectory() as tmp:
            movies = []
            for i in range(30):
                movies.append(
                    {
                        "id": f"m-{i}",
                        "tmdb_id": 1000 + i,
                        "hungarian_title": f"Halálos teszt {i}",
                        "original_title": f"Deadly Test {i}",
                        "year": 2000 + (i % 20),
                        "genres": ["Akció"],
                        "categories": ["akcio"],
                        "overview": "Teszt",
                        "runtime": 95,
                        "rating": 7.5,
                        "popularity": 50.0,
                        "certification": "16",
                        "director": "Teszt Rendező",
                        "cast": ["Teszt Színész"],
                        "keywords": [],
                        "tmdb_recommendations": [],
                        "poster_url": "",
                        "poster_large_url": "",
                        "backdrop_url": "",
                        "sources": [{"vcode": f"VCodeTest00000{i:02d}", "language": "magyar", "subtitles": "nincs", "quality": "1080p", "status": "available"}],
                        "available_languages": ["magyar"],
                        "subtitles": ["nincs"],
                        "best_quality": "1080p",
                        "added_at": "2026-12-01T00:00:00Z",
                        "last_checked": "2026-12-01T00:00:00Z",
                        "availability_status": "available",
                    }
                )
            res = generate_catalog(movies, tmp, [], [], [], {}, page_size=24)
            manifest = generate_search_index(res["active_movies"], res["staging_dir"], res["catalog_version"], chunk_size=15)
            self.assertEqual(manifest["total_items"], 30)
            self.assertEqual(len(manifest["chunks"]), 2)
            self.assertTrue(os.path.exists(os.path.join(res["staging_dir"], "genres", "akcio", "page-002.json")))


if __name__ == "__main__":
    unittest.main()
