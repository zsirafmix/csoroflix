import os
import sys
import tempfile
import unittest

import requests

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "indexer"))

from archive import extract_archive_identifier, height_to_quality, pick_best_mp4_file
from catalog_generator import generate_catalog
from classifier import classify_movie
from crypto_vault import decrypt_json, decrypt_text, encrypt_json, encrypt_text, seal_movie_card, seal_movie_detail
from deduplicator import deduplicate_movies, make_movie_id
from doctor import CatalogDoctor, compute_source_doctor_status, is_tv_compatible_source, verify_staging_database
from live_channels import CHANNEL_DEFINITIONS, generate_live_tv_schedule, write_live_tv_file
from youtube_source import (
    YouTubeDiscoveryClient,
    clean_youtube_title,
    extract_youtube_id,
    is_youtube_url,
)
from validator import SourceValidator
from indavideo import (
    IndavideoClient,
    clean_indavideo_title,
    detect_indavideo_language_and_subtitles,
    extract_indavideo_id,
    is_indavideo_movie_candidate,
    is_indavideo_url,
)
from okru import (
    OkRuClient,
    clean_okru_title,
    detect_okru_language_and_subtitles,
    extract_okru_id,
    is_okru_movie_candidate,
    is_okru_url,
)
from search_generator import fold_accents, generate_search_index
from validator import SourceValidator
from videa import (
    VIDEAKID_BASE,
    VideaClient,
    clean_upload_title,
    detect_language_and_subtitles,
    detect_quality,
    extract_vcode,
    is_full_movie_candidate,
    is_likely_series_episode,
    is_videakid_url,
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


class TestIndavideoIndexer(unittest.TestCase):
    def test_indavideo_id_and_url_detection(self):
        self.assertTrue(is_indavideo_url("https://indavideo.hu/video/Herkules_a_vilag_ura"))
        self.assertTrue(is_indavideo_url("https://embed.indavideo.hu/player/video/b3e728771e"))
        self.assertFalse(is_indavideo_url("https://videa.hu/videok/film-o64aW2jFDuIpyjeh"))
        self.assertEqual(extract_indavideo_id("https://indavideo.hu/video/Herkules_a_vilag_ura"), "Herkules_a_vilag_ura")
        self.assertEqual(extract_indavideo_id("https://embed.indavideo.hu/player/video/B3E728771E?autostart=1"), "b3e728771e")

    def test_indavideo_hungarian_audio_and_subtitle_detection(self):
        lang_dub, sub_dub, kind_dub = detect_indavideo_language_and_subtitles(
            "Your Name - Teljes film magyar SZINKRONNAL",
            tags=["teljes film", "magyar szinkron"],
        )
        self.assertEqual(lang_dub, "magyar")
        self.assertEqual(kind_dub, "magyar_hang")

        lang_sub, sub_sub, kind_sub = detect_indavideo_language_and_subtitles(
            "Bakemono no Ko (Film) [Magyar Feliratos]",
            tags=["anime", "magyar feliratos", "japan"],
            description="Online filmek magyarul is az oldalon",
        )
        self.assertEqual(lang_sub, "eredeti")
        self.assertEqual(sub_sub, "magyar")
        self.assertEqual(kind_sub, "magyar_felirat")

        _, _, kind_none = detect_indavideo_language_and_subtitles("Random Foreign Video (2025)", tags=["action"])
        self.assertEqual(kind_none, "")

        cleaned = clean_indavideo_title("Arcmás Faces in the Crowd amerikai-francia thriller 2011( 18)")
        self.assertEqual(cleaned["year_guess"], 2011)

    def test_indavideo_movie_filtering_and_card_parsing(self):
        ok_film, _ = is_indavideo_movie_candidate("Herkules, a világ ura (1983)", 5977, min_duration_seconds=3000)
        self.assertTrue(ok_film)

        ok_ep, _ = is_indavideo_movie_candidate("Fiúk A Klubból [2/04.] - A Pride hete", 3200, min_duration_seconds=3000)
        self.assertFalse(ok_ep)

        ok_ep2, _ = is_indavideo_movie_candidate("Egy éjszaka meséje 58resz", 3500, min_duration_seconds=3000)
        self.assertFalse(ok_ep2)

        ok_short, _ = is_indavideo_movie_candidate("Holdfény (2016) magyar feliratos előzetes", 116, min_duration_seconds=3000)
        self.assertFalse(ok_short)

        sample_html = """
        <div class="items">
          <div class="item TYPE_8">
            <div class="item_inner">
              <a class="image thumb_1" href="https://indavideo.hu/video/Bakemono_no_Ko_Film_Magyar_Feliratos"
                 imageoriginal="//pics.indavideo.hu/videos/002/527/978/3-1.jpg"></a>
              <div class="duration">1:59:06</div>
              <a class="title" href="https://indavideo.hu/video/Bakemono_no_Ko_Film_Magyar_Feliratos">
                Bakemono no Ko (Film) [Magyar Feliratos]
              </a>
            </div>
          </div>
        </div>
        """
        cards = IndavideoClient.parse_listing_cards(sample_html, source_tag="magyar_feliratos")
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["duration"], 7146)
        self.assertEqual(cards[0]["thumbnail_url"], "https://pics.indavideo.hu/videos/002/527/978/3-1.jpg")
        self.assertEqual(cards[0]["source_tag"], "magyar_feliratos")

    def test_indavideo_deleted_embed_validation_and_id_prefix(self):
        mid = make_movie_id(None, "Herkules a világ ura", 1983, "53e7271dcd", prefix="indavideo")
        self.assertEqual(mid, "indavideo-herkules-a-vilag-ura-1983")

        class FakeResp:
            def __init__(self, code, text):
                self.status_code = code
                self.text = text

        val = SourceValidator()
        val.session.get = lambda *a, **kw: FakeResp(200, "<script>_gaq.push(['_trackEvent', 'Player', 'Nincs ilyen video']);</script>")
        ok_dead, reason = val.check_source({"provider": "indavideo", "embed_url": "https://embed.indavideo.hu/player/video/0000000000"})
        self.assertFalse(ok_dead)
        self.assertEqual(reason, "video_deleted_page")

        val.session.get = lambda *a, **kw: FakeResp(200, "<html><title>indavideó - Bakemono</title><body>player</body></html>")
        ok_live, reason_live = val.check_source({"provider": "indavideo", "embed_url": "https://embed.indavideo.hu/player/video/b3e728771e"})
        self.assertTrue(ok_live)
        self.assertEqual(reason_live, "ok")


class TestCryptoVault(unittest.TestCase):
    def test_encrypt_decrypt_and_tamper_detection(self):
        payload = {"watch_url": "https://videa.hu/player?v=o64aW2jFDuIpyjeh", "title": "Árvíztűrő tükörfúrógép"}
        token = encrypt_json(payload)
        self.assertTrue(token.startswith("CSRX1:"))
        self.assertNotIn("videa.hu", token)
        self.assertEqual(decrypt_json(token), payload)

        # Tampering ciphertext/HMAC must fail verification
        parts = token.split(":")
        tampered = ":".join([parts[0], parts[1], parts[2], "AAAA" + parts[3][4:]])
        with self.assertRaises(ValueError):
            decrypt_text(tampered)

    def test_movie_sealing_removes_plaintext_links(self):
        movie = {
            "id": "demo-1",
            "hungarian_title": "Teszt",
            "poster_url": "https://image.tmdb.org/t/p/w342/abc.jpg",
            "backdrop_url": "https://image.tmdb.org/t/p/w780/xyz.jpg",
            "sources": [{"embed_url": "https://videa.hu/player?v=1234567890abcdef", "watch_url": "https://videa.hu/player?v=1234567890abcdef"}],
            "overview": "Leírás",
            "director": "Rendező",
            "cast": ["Színész"],
            "similar_movies": [{"id": "s1", "title": "Hasonló", "poster_url": "https://image.tmdb.org/t/p/w342/sim.jpg"}],
        }
        sealed_detail = seal_movie_detail(movie)
        self.assertNotIn("sources", sealed_detail)
        self.assertNotIn("poster_url", sealed_detail)
        self.assertIn("enc_payload", sealed_detail)
        decrypted = decrypt_json(sealed_detail["enc_payload"])
        self.assertEqual(decrypted["sources"][0]["embed_url"], "https://videa.hu/player?v=1234567890abcdef")

        sealed_card = seal_movie_card({"id": "c1", "title": "Kártya", "poster_url": "https://example.com/p.jpg"})
        self.assertNotIn("poster_url", sealed_card)
        self.assertIn("enc_links", sealed_card)


class TestYouTubeAndVideoCentrum(unittest.TestCase):
    def test_youtube_url_and_id_extraction(self):
        self.assertTrue(is_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ"))
        self.assertTrue(is_youtube_url("https://youtu.be/dQw4w9WgXcQ"))
        self.assertTrue(is_youtube_url("https://videocentrum.hu/browse-teljes-filmek-videos-1-date.html"))
        self.assertFalse(is_youtube_url("https://videa.hu/videok/film"))

        self.assertEqual(extract_youtube_id("dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s"), "dQw4w9WgXcQ")
        self.assertEqual(extract_youtube_id("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(extract_youtube_id("https://www.youtube.com/embed/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(extract_youtube_id("https://img.youtube.com/vi/dQw4w9WgXcQ/1.jpg"), "dQw4w9WgXcQ")
        self.assertIsNone(extract_youtube_id("https://youtube.com/results?search_query=film"))

    def test_clean_youtube_title_strips_te_mozid_tags(self):
        info = clean_youtube_title("Árnyékosztag (2021) [Te Mozid] Teljes film magyarul")
        self.assertEqual(info["year_guess"], 2021)
        self.assertIn("Árnyékosztag", info["cleaned_title"])

    def test_parse_videocentrum_cards_extracts_youtube_ids(self):
        sample_html = """
        <ul>
          <li class="video">
            <div class="video_i">
              <a href="video-abc.html">
                <img src="https://img.youtube.com/vi/AbCdEf12345/1.jpg" alt="A vándorló kastély - Teljes Film magyarul" />
              </a>
              <span class="song_name">A vándorló kastély</span>
            </div>
          </li>
          <li class="video">
            <img src="https://img.youtube.com/vi/AbCdEf12345/1.jpg" alt="Duplikalt" />
          </li>
        </ul>
        """
        cards = YouTubeDiscoveryClient.parse_videocentrum_cards(sample_html)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["video_id"], "AbCdEf12345")
        self.assertEqual(cards[0]["thumbnail_url"], "https://i.ytimg.com/vi/AbCdEf12345/hqdefault.jpg")
        self.assertIn("A vándorló kastély", cards[0]["title"])

    def test_build_candidate_with_te_mozid_oembed_and_filtering(self):
        client = YouTubeDiscoveryClient(request_delay=0.05)

        def fake_oembed(vid):
            if vid == "ValidMovie1":
                return {
                    "title": "A sivatag harcosa (2019) Teljes film",
                    "author_name": "TE MOZID",
                    "thumbnail_url": "https://i.ytimg.com/vi/ValidMovie1/hqdefault.jpg",
                }
            return {
                "title": "Legjobb előzetes (trailer) 2024",
                "author_name": "Valaki",
                "thumbnail_url": "",
            }

        client.fetch_oembed = fake_oembed

        cand_ok = client.build_candidate("ValidMovie1", source_origin="youtube_channel:@TE_MOZID")
        self.assertIsNotNone(cand_ok)
        self.assertTrue(cand_ok.is_full_movie)
        self.assertEqual(cand_ok.language, "magyar")
        self.assertEqual(cand_ok.year_guess, 2019)
        self.assertEqual(cand_ok.embed_url, "https://www.youtube.com/embed/ValidMovie1")

        cand_trailer = client.build_candidate("TrailerId11")
        self.assertIsNotNone(cand_trailer)
        self.assertFalse(cand_trailer.is_full_movie)

    def test_validator_checks_youtube_oembed(self):
        validator = SourceValidator(timeout=5)

        class FakeResp:
            def __init__(self, code):
                self.status_code = code
                self.text = "{}"

        calls = []

        def fake_get(url, timeout=10, **kwargs):
            calls.append(url)
            return FakeResp(200 if "ValidMovie1" in url else 404)

        validator.session.get = fake_get
        ok, reason = validator.check_source(
            {
                "provider": "youtube",
                "provider_id": "ValidMovie1",
                "embed_url": "https://www.youtube.com/embed/ValidMovie1",
                "stream_type": "iframe",
            }
        )
        self.assertTrue(ok)
        self.assertEqual(reason, "ok")
        self.assertIn("youtube.com/oembed", calls[0])

        bad_ok, bad_reason = validator.check_source(
            {
                "provider": "youtube",
                "provider_id": "DeadVideo11",
                "embed_url": "https://www.youtube.com/embed/DeadVideo11",
                "stream_type": "iframe",
            }
        )
        self.assertFalse(bad_ok)
        self.assertEqual(bad_reason, "youtube_oembed_404")


class TestDoctorAndLiveChannels(unittest.TestCase):
    def test_validator_flags_embed_denied_and_private_video(self):
        class FakeHeaders(dict):
            def get(self, key, default=None):
                for k, v in self.items():
                    if k.lower() == key.lower():
                        return v
                return default

        class FakeResp:
            def __init__(self, code, text="", headers=None):
                self.status_code = code
                self.text = text
                self.headers = FakeHeaders(headers or {})

        val = SourceValidator(timeout=5)
        val.session.get = lambda *a, **kw: FakeResp(403, "Ez egy privát videó")
        ok_priv, r_priv = val.check_source({"provider": "videa", "embed_url": "https://videa.hu/player?v=abc12345"})
        self.assertFalse(ok_priv)
        self.assertEqual(r_priv, "private_video")

        val.session.get = lambda *a, **kw: FakeResp(200, "<html></html>", headers={"X-Frame-Options": "DENY"})
        ok_deny, r_deny = val.check_source({"provider": "videa", "embed_url": "https://videa.hu/player?v=abc12345"})
        self.assertFalse(ok_deny)
        self.assertEqual(r_deny, "embed_blocked")

    def test_validator_detects_videa_deleted_watch_page_despite_200_embed(self):
        class FakeResp:
            def __init__(self, code, text=""):
                self.status_code = code
                self.text = text
                self.headers = {}

        def fake_get(url, **kw):
            if "/player?" in url:
                return FakeResp(200, "<html><head><title>Avatar 1 - (2009)</title></head><body></body></html>")
            if "/videok/" in url:
                return FakeResp(
                    200,
                    "<html><head><title>Videó feltöltés | videa.hu</title></head>"
                    + (" " * 6000)
                    + "<h5>A keresett videó nem található a rendszerünkben.</h5></html>",
                )
            return FakeResp(404, "")

        val = SourceValidator(timeout=5, failure_threshold=3)
        val.session.get = fake_get
        movie = {
            "id": "tmdb-19995",
            "hungarian_title": "Avatar",
            "sources": [
                {
                    "vcode": "u90qmwa81vh3kBt5",
                    "provider": "videa",
                    "embed_url": "https://videa.hu/player?v=u90qmwa81vh3kBt5",
                    "watch_url": "https://videa.hu/videok/film-animacio/avatar-1-2009-u90qmwa81vh3kBt5",
                    "status": "available",
                    "last_checked": "2020-01-01T00:00:00Z",
                }
            ],
        }
        stats = val.validate_incremental([movie], max_checks=5, force_all=True)
        self.assertEqual(stats["unavailable"], 1)
        self.assertEqual(movie["sources"][0]["status"], "unavailable")
        self.assertEqual(movie["sources"][0]["last_error"], "video_deleted_page")
        self.assertEqual(movie["availability_status"], "unavailable")

    def test_doctor_10_checks_and_5_statuses(self):
        class FakeTmdb:
            def match_candidate(self, hu_title, orig_title, year, override_tmdb_id=None):
                return {
                    "hungarian_title": "Csillagok között",
                    "poster_url": "https://image.tmdb.org/t/p/w342/sample.jpg",
                    "poster_large_url": "https://image.tmdb.org/t/p/w500/sample.jpg",
                    "backdrop_url": "https://image.tmdb.org/t/p/w780/bg.jpg",
                    "overview": "Magyar nyelvű sci-fi leírás.",
                }, 0.9

        movies = [
            {
                "id": "mov-bad-title",
                "hungarian_title": "Csillagok.kozott.2014.1080p.WEBRip.mp4",
                "title": "Csillagok.kozott.2014.1080p.WEBRip.mp4",
                "original_title": "Interstellar",
                "year": 2014,
                "duration_seconds": 120,  # gyanús rövid játékidő
                "poster_url": "",
                "overview": "(Angol nyelvű TMDB adatlap) ...",
                "categories": ["scifi"],
                "sources": [
                    {
                        "vcode": "dead1",
                        "provider": "videa",
                        "embed_url": "https://videa.hu/player?v=dead1",
                        "status": "available",
                        "last_error": "http_404",
                        "last_checked": "2026-12-05T10:00:00Z",
                    },
                    {
                        "vcode": "priv1",
                        "provider": "videa",
                        "embed_url": "https://videa.hu/player?v=priv1",
                        "status": "available",
                        "last_error": "private_video",
                        "last_checked": "2026-12-05T10:00:00Z",
                    },
                    {
                        "vcode": "ok1",
                        "provider": "youtube",
                        "embed_url": "https://www.youtube.com/embed/ValidMovie1",
                        "stream_type": "iframe",
                        "status": "available",
                        "last_checked": "2026-12-05T10:00:00Z",
                    },
                ],
            }
        ]
        doc = CatalogDoctor(tmdb_client=FakeTmdb())
        healed, report = doc.diagnose_and_heal(movies)
        m = healed[0]
        self.assertGreaterEqual(report["checks"]["deleted_deactivated"], 1)
        self.assertGreaterEqual(report["checks"]["private_hidden"], 1)
        self.assertGreaterEqual(report["checks"]["bad_title_repaired"], 1)
        self.assertGreaterEqual(report["checks"]["missing_poster_repaired"], 1)
        self.assertGreaterEqual(report["checks"]["missing_hu_overview_repaired"], 1)
        self.assertGreaterEqual(report["checks"]["bad_runtime_flagged"], 1)
        self.assertIn("suspect_runtime", m.get("doctor_flags", []))
        self.assertEqual(m.get("doctor_status"), "tv_compatible")

        self.assertEqual(compute_source_doctor_status({"status": "unavailable"}), "unavailable")
        self.assertEqual(compute_source_doctor_status({"status": "degraded"}), "uncertain")
        self.assertEqual(compute_source_doctor_status({"status": "available"}), "pending")
        self.assertEqual(
            compute_source_doctor_status({"status": "available", "last_checked": "2026-12-05", "provider": "other", "embed_url": "https://example.com/e"}),
            "verified",
        )
        self.assertTrue(is_tv_compatible_source({"status": "available", "stream_type": "video", "embed_url": "https://archive.org/a.mp4"}))

    def test_verify_staging_database_rollback_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, reason = verify_staging_database(tmp, prev_total_movies=500)
            self.assertFalse(ok)
            self.assertIn("missing_required_file", reason)

    def test_live_channels_10_channels_and_deterministic_epg(self):
        self.assertEqual(len(CHANNEL_DEFINITIONS), 10)
        expected_ids = {"action", "horror", "scifi", "retro", "magyar", "comedy", "kids", "night", "christmas", "random"}
        self.assertEqual({c["id"] for c in CHANNEL_DEFINITIONS}, expected_ids)

        sample_movies = []
        for idx, slug in enumerate(["akcio", "horror", "scifi", "retro-mozi", "magyar-filmek", "vigjatek", "csaladi", "thriller"]):
            sample_movies.append(
                {
                    "id": f"m-{idx}",
                    "hungarian_title": f"Karácsonyi Teszt Film {idx}" if idx == 6 else f"Teszt Film {idx}",
                    "year": 1975 if slug == "retro-mozi" else 2020,
                    "duration_seconds": 5400,
                    "categories": [slug],
                    "poster_url": "https://image.tmdb.org/t/p/w342/p.jpg",
                    "backdrop_url": "",
                    "doctor_status": "tv_compatible",
                    "sources": [{"vcode": f"v{idx}", "provider": "youtube", "stream_type": "iframe", "status": "available"}],
                }
            )
        sched1 = generate_live_tv_schedule(sample_movies, catalog_version="v-test")
        sched2 = generate_live_tv_schedule(sample_movies, catalog_version="v-test")
        self.assertEqual(len(sched1["channels"]), 10)
        self.assertEqual(
            [(p["movie_id"], p["offset_start"], p["offset_end"]) for p in sched1["channels"][0]["programs"]],
            [(p["movie_id"], p["offset_start"], p["offset_end"]) for p in sched2["channels"][0]["programs"]],
        )
        first_prog = sched1["channels"][0]["programs"][0]
        self.assertIn("enc_links", first_prog)
        self.assertNotIn("poster_url", first_prog)

    def test_videakid_parsing_embed_and_tv_compatibility(self):
        url = "https://videakid.hu/videok/atlantisz-az-elveszett-birodalom-2001-gm97F4oXmGL87lgr"
        self.assertTrue(is_videakid_url(url))
        self.assertFalse(is_videakid_url("https://videa.hu/videok/valami-o64aW2jFDuIpyjeh"))
        self.assertEqual(extract_vcode(url), "gm97F4oXmGL87lgr")

        html = """
        <div class="videa-video-list-item" data-item-id="gm97F4oXmGL87lgr">
          <div class="image-container" data-image="//img.videa.hu/s/gm97F4oXmGL87lgr.jpg"></div>
          <span class="length">1:35:00</span>
          <h2 class="title"><a href="/videok/atlantisz-az-elveszett-birodalom-2001-gm97F4oXmGL87lgr">Atlantisz Az elveszett birodalom 2001</a></h2>
        </div>
        """
        cards = VideaClient.parse_category_cards(html, base_url=VIDEAKID_BASE)
        self.assertEqual(len(cards), 1)
        self.assertTrue(cards[0]["url"].startswith("https://videakid.hu/videok/"))
        self.assertEqual(cards[0]["vcode"], "gm97F4oXmGL87lgr")

        vk = VideaClient(base_url=VIDEAKID_BASE)
        cand = vk.build_candidate(
            cards[0]["url"],
            source_origin="videakid_category",
            overrides={"title": cards[0]["title"], "duration": cards[0]["duration"], "min_duration_seconds": 2700},
        )
        self.assertIsNotNone(cand)
        self.assertEqual(cand.provider, "videakid")
        self.assertEqual(cand.embed_url, "https://videakid.hu/player?v=gm97F4oXmGL87lgr")
        self.assertTrue(cand.is_full_movie)
        self.assertTrue(
            is_tv_compatible_source({"status": "available", "provider": "videakid", "embed_url": cand.embed_url})
        )

    def test_title_deobfuscation_and_noise_boundary_safety(self):
        cases = [
            ("D-ó0r-a, k-a1l-a2n-d3r-a f-e4l", "Dóra, kalandra fel"),
            ("!nváz!0", "invázio"),
            ("@ n a c o n d a", "anaconda"),
            ("A N@gyF@ł 2O16", "A NagyFal"),
            ("Hush (Csitt!) 2016 teljes film magyar felirat", "Hush (Csitt!)"),
            ("Hulla-jó szilveszter", "Hulla-jó szilveszter"),
            ("Külønvélemény (2øø2)", "Külonvélemény"),
            ("Fr€&ky", "Freaky"),
        ]
        for raw, expected_title in cases:
            cleaned = clean_upload_title(raw)
            self.assertEqual(cleaned["hungarian_title_guess"], expected_title, f"Failed for {raw!r}: {cleaned}")

        alt_html = """
        <div class="video-item">
          <a href="/videok/scooby-doo-es-a-virtualis-vadaszat-abc1234567890xyz">Scooby-Doo és a virtuális vadászat</a>
          <span class="length">1:12:00</span>
        </div>
        """
        alt_cards = VideaClient.parse_category_cards(alt_html, base_url=VIDEAKID_BASE)
        self.assertEqual(len(alt_cards), 1)
        self.assertEqual(alt_cards[0]["title"], "Scooby-Doo és a virtuális vadászat")
        self.assertEqual(alt_cards[0]["duration"], 4320)


class TestOkRuIndexer(unittest.TestCase):
    def test_okru_url_extraction_and_title_cleanup(self):
        self.assertTrue(is_okru_url("https://ok.ru/video/16117304920612"))
        self.assertTrue(is_okru_url("https://ok.ru/videoembed/13647301577463"))
        self.assertFalse(is_okru_url("https://videa.hu/videok/valami-abc123"))

        self.assertEqual(extract_okru_id("https://ok.ru/video/16117304920612"), "16117304920612")
        self.assertEqual(extract_okru_id("https://m.ok.ru/video/16095955061332?st.cmd=1"), "16095955061332")
        self.assertEqual(extract_okru_id("13647301577463"), "13647301577463")

        c1 = clean_okru_title("Budai Cukrászda 1935..mp4")
        self.assertEqual(c1["hungarian_title_guess"], "Budai Cukrászda")
        self.assertEqual(c1["year_guess"], 1935)

        c2 = clean_okru_title("A manderlay ház asszonya  Rebeca 1940  magyar szinkronnal_360p.mp4")
        self.assertEqual(c2["year_guess"], 1940)
        self.assertNotIn("360p", c2["hungarian_title_guess"].lower())

    def test_okru_hungarian_detection_and_newsreel_filtering(self):
        lang, sub, kind, is_hu = detect_okru_language_and_subtitles("Álmodik az Állatkert (1984)")
        self.assertTrue(is_hu)
        self.assertEqual(lang, "magyar")
        self.assertEqual(kind, "magyar_hang")

        lang_sub, sub_sub, kind_sub, is_hu_sub = detect_okru_language_and_subtitles(
            "Metropolis 1927 teljes film magyar felirattal"
        )
        self.assertTrue(is_hu_sub)
        self.assertEqual(sub_sub, "magyar")
        self.assertEqual(kind_sub, "magyar_felirat")

        # Non-Hungarian Cyrillic upload without Hungarian cue must be rejected
        _, _, _, is_hu_ru = detect_okru_language_and_subtitles("Фильм 2020 смотреть онлайн бесплатно")
        self.assertFalse(is_hu_ru)

        ok_movie, _ = is_okru_movie_candidate("Budai Cukrászda (1935)", 5028)
        self.assertTrue(ok_movie)
        ok_news, reason_news = is_okru_movie_candidate("Magyar Filmhíradó, 1976", 33)
        self.assertFalse(ok_news)
        self.assertEqual(reason_news, "newsreel_non_movie")

    def test_okru_page_parser_bfs_and_embed_validator(self):
        client = OkRuClient(request_delay=0.05)
        html_page = """
        <html>
          <head>
            <meta property="og:title" content="Budai Cukrászda (1935)" />
            <meta property="og:description" content="Régi magyar zenés vígjáték magyar hanggal." />
            <meta property="og:image:secure_url" content="https://iv.okcdn.ru/thumb.jpg" />
            <meta property="video:duration" content="5028" />
            <meta property="video:tag" content="magyarfilm,vigjatek" />
          </head>
          <body>
            <a href="/video/16095955061332">Kapcsolódó</a>
            <a href="/video/15849629551188">Ajánló 2</a>
          </body>
        </html>
        """
        cand, related = client.parse_video_page(html_page, "16117296859684")
        self.assertIsNotNone(cand)
        self.assertTrue(cand.is_full_movie)
        self.assertEqual(cand.embed_url, "https://ok.ru/videoembed/16117296859684")
        self.assertEqual(cand.hungarian_title_guess, "Budai Cukrászda")
        self.assertEqual(related, ["16095955061332", "15849629551188"])
        self.assertTrue(
            is_tv_compatible_source({"status": "available", "provider": "okru", "embed_url": cand.embed_url})
        )

        # Validator distinguishes active embed vs deleted/empty embed
        val = SourceValidator()
        class FakeResp:
            def __init__(self, status_code, text, headers=None, url="https://ok.ru/videoembed/16117296859684"):
                self.status_code = status_code
                self.text = text
                self.headers = headers or {}
                self.url = url

        orig_get = val.session.get
        try:
            val.session.get = lambda url, **kw: FakeResp(200, '<div data-options="{&quot;flashvars&quot;:{&quot;metadata&quot;:&quot;{\\&quot;videos\\&quot;:[]}&quot;}}"></div>')
            ok_live, code_live = val.check_source({"provider": "okru", "provider_id": "16117296859684", "embed_url": "https://ok.ru/videoembed/16117296859684"})
            self.assertTrue(ok_live)
            self.assertEqual(code_live, "ok")

            val.session.get = lambda url, **kw: FakeResp(200, "<html><body>See video on OK. Video Player</body></html>")
            ok_del, code_del = val.check_source({"provider": "okru", "provider_id": "99999999999999", "embed_url": "https://ok.ru/videoembed/99999999999999"})
            self.assertFalse(ok_del)
            self.assertEqual(code_del, "video_deleted_page")
        finally:
            val.session.get = orig_get

    def test_videa_network_unreachable_resilience_and_validator_circuit_breaker(self):
        client = VideaClient(openapi_key="dummy-key", request_delay=0.25)

        def fail_get(url, headers=None, retries=3):
            raise RuntimeError("videa request failed after 3 retries: Network is unreachable")

        client._get = fail_get
        self.assertEqual(client.search_openapi_tag("teljes film", page=1), [])
        self.assertTrue(client._network_unreachable)
        self.assertIsNone(client.fetch_openapi_video_data("abc12345"))
        self.assertIsNone(client.fetch_oembed("https://videa.hu/videok/test-abc12345"))

        val = SourceValidator()
        call_counter = {"n": 0}

        def fail_net(url, **kw):
            call_counter["n"] += 1
            raise requests.ConnectionError("Network is unreachable")

        movies = [
            {
                "id": f"m-{i}",
                "sources": [
                    {
                        "provider": "videa",
                        "vcode": f"v{i:07d}",
                        "embed_url": f"https://videa.hu/player?v=v{i:07d}",
                        "status": "available",
                        "consecutive_failures": 0,
                        "last_checked": f"2025-01-0{i + 1}T00:00:00Z",
                    }
                ],
            }
            for i in range(6)
        ]
        orig_get = val.session.get
        try:
            val.session.get = fail_net
            stats = val.validate_incremental(movies, max_checks=6, force_all=True)
            self.assertEqual(call_counter["n"], 3)
            self.assertEqual(stats["unavailable"], 0)
            self.assertEqual(movies[5]["sources"][0]["status"], "available")
            self.assertEqual(movies[5]["sources"][0]["consecutive_failures"], 0)
        finally:
            val.session.get = orig_get


if __name__ == "__main__":
    unittest.main()
