import json
import os
import re
import subprocess
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(ROOT_DIR, "database")
WEBOS_DIR = os.path.join(ROOT_DIR, "webos-app")


class TestDatabaseIntegrityAndSecurity(unittest.TestCase):
    def test_required_database_files_exist_and_valid(self):
        required = [
            "catalog.json",
            "status.json",
            "featured.json",
            "latest.json",
            "popular.json",
            "genres.json",
            "live_tv.json",
            "doctor_report.json",
            "admin_report.json",
            os.path.join("search", "index.json"),
            os.path.join("genres", "all", "page-001.json"),
        ]
        for rel in required:
            full = os.path.join(DB_DIR, rel)
            self.assertTrue(os.path.exists(full), f"Hiányzó adatbázis fájl: {rel}")
            with open(full, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertIsInstance(data, dict)

    def test_pagination_limit_never_exceeds_30(self):
        genres_dir = os.path.join(DB_DIR, "genres")
        for root, _, files in os.walk(genres_dir):
            for fname in files:
                if fname.startswith("page-") and fname.endswith(".json"):
                    with open(os.path.join(root, fname), "r", encoding="utf-8") as fh:
                        page = json.load(fh)
                    self.assertLessEqual(len(page.get("items", [])), 30)

    def test_no_secrets_in_public_files(self):
        secret_patterns = [
            re.compile(r"ghp_[A-Za-z0-9]{20,}"),
            re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
            re.compile(r"TMDB_API_KEY\s*=\s*['\"][A-Za-z0-9]{16,}['\"]"),
        ]
        for folder in (WEBOS_DIR, DB_DIR, os.path.join(ROOT_DIR, "admin")):
            for root, _, files in os.walk(folder):
                for fname in files:
                    if not fname.endswith((".js", ".html", ".json", ".css")):
                        continue
                    with open(os.path.join(root, fname), "r", encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    for pat in secret_patterns:
                        self.assertIsNone(pat.search(content), f"Gyanús titok/kulcs a nyilvános fájlban: {fname}")

    def test_movie_payloads_and_bundle_are_encrypted(self):
        movies_dir = os.path.join(DB_DIR, "movies")
        checked = 0
        for fname in sorted(os.listdir(movies_dir))[:30]:
            if not fname.endswith(".json"):
                continue
            with open(os.path.join(movies_dir, fname), "r", encoding="utf-8") as fh:
                doc = json.load(fh)
            self.assertIn("enc_payload", doc, f"Titkosítatlan filmadatlap: {fname}")
            self.assertNotIn("sources", doc)
            checked += 1
        self.assertGreater(checked, 0)

        bundle_path = os.path.join(WEBOS_DIR, "js", "demo-bundle.js")
        with open(bundle_path, "r", encoding="utf-8") as fh:
            b_txt = fh.read()
        self.assertNotIn("videa.hu/player", b_txt)
        self.assertIn("enc_payload", b_txt)

    def test_sidebar_menu_donate_fb_admin_and_responsive(self):
        with open(os.path.join(WEBOS_DIR, "index.html"), "r", encoding="utf-8") as fh:
            html_txt = fh.read()
        for removed in ('data-nav="watchlater"', 'data-nav="status"', 'data-nav="addmovie"'):
            self.assertNotIn(removed, html_txt, f"Törlendő menüpont még jelen van: {removed}")
        home_pos = html_txt.index('data-nav="home"')
        don_pos = html_txt.index('data-nav="donate"')
        disc_pos = html_txt.index('data-nav="discord"')
        self.assertLess(home_pos, don_pos)
        self.assertLess(don_pos, disc_pos)
        self.assertIn("nav-item-donate", html_txt)
        self.assertIn("nav-item-discord", html_txt)
        self.assertNotIn('data-nav="fbgroup"', html_txt)

        with open(os.path.join(WEBOS_DIR, "js", "search.js"), "r", encoding="utf-8") as fh:
            search_txt = fh.read()
        self.assertIn("19019", search_txt)
        self.assertNotIn("190000", search_txt)
        with open(os.path.join(WEBOS_DIR, "js", "app.js"), "r", encoding="utf-8") as fh:
            app_txt = fh.read()
        self.assertIn("https://discord.com/invite/Y4k8C3bYBf", app_txt)
        self.assertNotIn("1837812180817321", app_txt)
        self.assertIn("renderAdminView", app_txt)
        self.assertIn("ip_analysis", app_txt)
        self.assertNotIn("190000", app_txt)
        self.assertIn("káromkodás áll", app_txt)
        with open(os.path.join(WEBOS_DIR, "api", "stats.php"), "r", encoding="utf-8") as fh:
            stats_txt = fh.read()
        self.assertIn("ip_analysis", stats_txt)
        self.assertIn("lookupGeoIp", stats_txt)
        self.assertIn("parseUserAgentDetails", stats_txt)
        self.assertIn("recent_movies", stats_txt)
        self.assertNotIn("190000", stats_txt)
        with open(os.path.join(ROOT_DIR, "scripts", "build-android.sh"), "r", encoding="utf-8") as fh:
            build_and_txt = fh.read()
        self.assertNotIn("190000", build_and_txt)
        self.assertNotIn("19019", build_and_txt)

    def test_tv_projector_aspect_ratio_overscan_and_installer_cleanup(self):
        with open(os.path.join(WEBOS_DIR, "css", "style.css"), "r", encoding="utf-8") as fh:
            css_txt = fh.read()
        self.assertIn("body.tv-mode:not(.android-app) .app-shell", css_txt)
        self.assertIn("padding: 2.5vh 2.5vw;", css_txt)
        self.assertIn("object-fit: contain;", css_txt)
        self.assertIn("grid-template-columns: repeat(4, minmax(0, 1fr));", css_txt)

        android_dir = os.path.join(ROOT_DIR, "android-app", "app", "src", "main")
        with open(os.path.join(android_dir, "java", "hu", "csoroflix", "android", "MainActivity.kt"), "r", encoding="utf-8") as fh:
            act_txt = fh.read()
        self.assertIn("isPlayerOverlayActive", act_txt)
        self.assertIn("setVideoScaleMode", act_txt)
        with open(os.path.join(android_dir, "java", "hu", "csoroflix", "android", "AdBlocker.kt"), "r", encoding="utf-8") as fh:
            adb_txt = fh.read()
        self.assertIn('"ok.ru"', adb_txt)
        self.assertIn('"okcdn.ru"', adb_txt)
        with open(os.path.join(android_dir, "AndroidManifest.xml"), "r", encoding="utf-8") as fh:
            mf_txt = fh.read()
        self.assertIn("<supports-screens", mf_txt)
        self.assertIn('android:resizeableActivity="true"', mf_txt)

        for rel_layout in (
            "res/layout/activity_main.xml",
            "res/layout/activity_native_video.xml",
            "res/layout-television/activity_main.xml",
            "res/layout-television/activity_native_video.xml",
            "res/layout-xlarge/activity_main.xml",
        ):
            p = os.path.join(android_dir, rel_layout)
            self.assertTrue(os.path.exists(p), f"Hiányzó layout: {rel_layout}")
            with open(p, "r", encoding="utf-8") as fh:
                xml_txt = fh.read()
            self.assertIn("ConstraintLayout", xml_txt)
            self.assertIn("layout_constraintGuide_percent", xml_txt)
            self.assertIn("AspectRatioFrameLayout", xml_txt)

        with open(os.path.join(android_dir, "java", "hu", "csoroflix", "android", "UpdateManager.kt"), "r", encoding="utf-8") as fh:
            um_txt = fh.read()
        self.assertIn("cleanupStaleInstallers", um_txt)
        self.assertIn("deleteAll = true", um_txt)

        with open(os.path.join(WEBOS_DIR, "js", "player.js"), "r", encoding="utf-8") as fh:
            ply_txt = fh.read()
        self.assertIn("launchExternalAndReturnToMenu", ply_txt)
        self.assertIn("setPlayerOverlayState", ply_txt)
        self.assertIn("setVideoScaleMode", ply_txt)
        self.assertIn("closePlayer:", ply_txt)
        self.assertIn("togglePlayPause:", ply_txt)
        self.assertIn("ok.ru", ply_txt)
        self.assertNotIn("Nem támogatott TV böngészőmotor", ply_txt)

        with open(os.path.join(WEBOS_DIR, "js", "search.js"), "r", encoding="utf-8") as fh:
            srch_txt = fh.read()
        self.assertIn("btnSearchSubmit", srch_txt)
        self.assertIn("vk-actions-grid", srch_txt)

        with open(os.path.join(WEBOS_DIR, "js", "app.js"), "r", encoding="utf-8") as fh:
            app_txt = fh.read()
        self.assertIn("returnToMainMenuFromPlayer", app_txt)
        self.assertIn("resetDimTimer: resetDimTimer", app_txt)
        self.assertIn("CsoroflixAndroidPlayerKey", app_txt)
        self.assertIn("genres-btn-grid", app_txt)
        self.assertIn("genre-hub-count", app_txt)

        with open(os.path.join(WEBOS_DIR, "css", "style.css"), "r", encoding="utf-8") as fh:
            css2 = fh.read()
        self.assertIn("body.tv-mode .poster-title {\n  font-size: calc((10.5px + 0.42vw) * var(--ui-scale));", css2)
        self.assertIn("body.mobile-mode .tv-btn {", css2)
        self.assertIn(".player-zoom-2", css2)

    def test_webos_appinfo_and_es5_js_syntax(self):
        for app_dir in (WEBOS_DIR, os.path.join(ROOT_DIR, "player-compat-test")):
            appinfo = os.path.join(app_dir, "appinfo.json")
            self.assertTrue(os.path.exists(appinfo))
            with open(appinfo, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            self.assertIn("id", meta)
            self.assertEqual(meta.get("resolution"), "1920x1080")

        # Verify JS syntax via node --check if available
        if subprocess.run(["which", "node"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            for ext_name in ("edge-extension", "chrome-extension"):
                ext_dir = os.path.join(ROOT_DIR, ext_name)
                manifest_path = os.path.join(ext_dir, "manifest.json")
                self.assertTrue(os.path.exists(manifest_path))
                with open(manifest_path, "r", encoding="utf-8") as fh:
                    ext_manifest = json.load(fh)
                self.assertEqual(ext_manifest.get("manifest_version"), 3)
                self.assertLessEqual(len(ext_manifest.get("name", "")), 75)
                self.assertLessEqual(len(ext_manifest.get("description", "")), 132)
                with open(os.path.join(ext_dir, "rules.json"), "r", encoding="utf-8") as fh:
                    ext_rules = json.load(fh)
                self.assertTrue(isinstance(ext_rules, list) and len(ext_rules) > 0)

            for img_path in (
                os.path.join(WEBOS_DIR, "assets", "donate-qr.png"),
                os.path.join(ROOT_DIR, "chrome-extension", "assets", "donate-qr.png"),
                os.path.join(ROOT_DIR, "edge-extension", "assets", "donate-qr.png"),
            ):
                self.assertTrue(os.path.exists(img_path), f"Hiányzó támogatási QR kód: {img_path}")

            for js_dir in (
                os.path.join(WEBOS_DIR, "js"),
                os.path.join(ROOT_DIR, "admin"),
                os.path.join(ROOT_DIR, "edge-extension"),
                os.path.join(ROOT_DIR, "chrome-extension"),
            ):
                for fname in os.listdir(js_dir):
                    if fname.endswith(".js"):
                        res = subprocess.run(["node", "--check", os.path.join(js_dir, fname)], capture_output=True, text=True)
                        self.assertEqual(res.returncode, 0, f"JS szintaxishiba ({fname}): {res.stderr}")

            # Verify PWA manifest, service worker, and Web Relay PHP
            pwa_manifest_path = os.path.join(WEBOS_DIR, "manifest.webmanifest")
            self.assertTrue(os.path.exists(pwa_manifest_path))
            with open(pwa_manifest_path, "r", encoding="utf-8") as fh:
                pwa = json.load(fh)
            self.assertEqual(pwa.get("display"), "standalone")
            for icon in pwa.get("icons", []):
                self.assertTrue(os.path.exists(os.path.join(WEBOS_DIR, icon["src"])))
            sw_res = subprocess.run(["node", "--check", os.path.join(WEBOS_DIR, "sw.js")], capture_output=True, text=True)
            self.assertEqual(sw_res.returncode, 0, sw_res.stderr)
            relay_php = os.path.join(WEBOS_DIR, "api", "remote-relay.php")
            self.assertTrue(os.path.exists(relay_php))


if __name__ == "__main__":
    unittest.main()
