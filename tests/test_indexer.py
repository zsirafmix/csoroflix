import os
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "indexer"))

from catalog_generator import generate_catalog
from classifier import classify_movie
from deduplicator import deduplicate_movies, make_movie_id
from search_generator import fold_accents, generate_search_index
from videa import (
    clean_upload_title,
    detect_language_and_subtitles,
    detect_quality,
    extract_vcode,
    is_full_movie_candidate,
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

    def test_language_and_quality_detection(self):
        lang, sub = detect_language_and_subtitles("Valami film magyar szinkronnal 1080p", [])
        self.assertEqual(lang, "magyar")
        self.assertEqual(sub, "nincs")
        self.assertEqual(detect_quality("Valami film 1080p"), "1080p")
        self.assertEqual(detect_quality("Ismeretlen minőségű feltöltés"), "ismeretlen")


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
